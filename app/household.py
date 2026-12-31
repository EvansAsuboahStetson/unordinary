"""Local adult household accounts. Public registration is deliberately disabled."""
import hashlib
import hmac
import re
import secrets
import time
import uuid
from collections import deque
from threading import BoundedSemaphore, Lock
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, StringConstraints
from . import ownership, security

COOKIE='unordinary_household'
TTL=8*60*60
Username=Annotated[str,StringConstraints(strip_whitespace=True,min_length=3,max_length=32,pattern=r'^[a-zA-Z0-9][a-zA-Z0-9_-]*$')]
Password=Annotated[str,StringConstraints(min_length=12,max_length=128)]
_scrypt_slots=BoundedSemaphore(2)

class Login(BaseModel):
    model_config=ConfigDict(extra='forbid')
    username: Username
    password: Password

class Provision(Login):
    claim_legacy: bool=False
    adult_confirmed: bool

def derive(password,salt):
    if not _scrypt_slots.acquire(blocking=False):
        raise HTTPException(503,'Authentication is busy. Try again.')
    try:
        return hashlib.scrypt(password.encode(),salt=salt,n=2**15,r=8,p=3,dklen=32,maxmem=64*1024*1024)
    finally:
        _scrypt_slots.release()

def hash_password(password):
    salt=secrets.token_bytes(16)
    return salt.hex()+':'+derive(password,salt).hex()

def verify_password(password,encoded):
    salt,expected=encoded.split(':')
    return hmac.compare_digest(derive(password,bytes.fromhex(salt)),bytes.fromhex(expected))

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

def provision(store,data):
    if not data.adult_confirmed:
        raise HTTPException(422,'Confirm the account is for an adult household manager.')
    username=data.username.lower()
    hashed=hash_password(data.password)
    actor=uuid.uuid4().hex
    with store.connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        if conn.execute('SELECT 1 FROM household WHERE username=?',(username,)).fetchone():
            raise HTTPException(409,'That household username is already taken.')
        conn.execute('INSERT INTO household(id,username,password_hash) VALUES(?,?,?)',(actor,username,hashed))
        if data.claim_legacy:
            ownership.claim_legacy(conn,actor)
        ownership.security_event(conn,actor,'provisioned')
    return {'id':actor,'username':username,'claimed_legacy':data.claim_legacy}

class ResetTarget(BaseModel):
    model_config = ConfigDict(extra='forbid')
    username: Username

class ResetPassword(Login):
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]

def reset_now():
    return int(time.time())

def issue_reset(store, username):
    code = secrets.token_urlsafe(32)
    with store.connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        account = conn.execute('SELECT id FROM household WHERE username=?', (username.lower(),)).fetchone()
        if not account:
            raise HTTPException(404, 'Household not found.')
        conn.execute('DELETE FROM household_reset WHERE expires_at<=?', (reset_now(),))
        conn.execute("""INSERT INTO household_reset VALUES(?,?,?)
            ON CONFLICT(household_id) DO UPDATE SET
            code_digest=excluded.code_digest,expires_at=excluded.expires_at""",
            (account['id'], digest(code), reset_now()+900))
        ownership.security_event(conn,account['id'],'reset_issued')
    return {'code':code, 'expires_in':900}

def reset_password(store, data):
    invalid = HTTPException(400,'The reset code is invalid or expired. Ask your administrator for a new code.')
    key = digest(data.code)
    with store.connection() as conn:
        account = conn.execute("""SELECT h.id FROM household h JOIN household_reset r
            ON h.id=r.household_id WHERE h.username=? AND r.code_digest=? AND r.expires_at>?""",
            (data.username.lower(), key, reset_now())).fetchone()
    if not account:
        raise invalid
    hashed = hash_password(data.password)
    with store.connection() as conn:
        conn.execute('BEGIN IMMEDIATE')
        used = conn.execute('DELETE FROM household_reset WHERE household_id=? AND code_digest=? AND expires_at>?',
                            (account['id'],key,reset_now()))
        if used.rowcount != 1:
            raise invalid
        conn.execute('UPDATE household SET password_hash=? WHERE id=?',(hashed,account['id']))
        conn.execute('DELETE FROM household_session WHERE household_id=?',(account['id'],))
        ownership.security_event(conn,account['id'],'password_reset')
    return {'reset':True}

class Sessions:
    def __init__(self,store,enabled):
        self.store=store
        self.enabled=enabled
        self.failures=deque()  # bounded global attempt window
        self.account_failures={}
        self.lock=Lock()
        self.dummy='00'*16+':'+'00'*32

    def identify(self,request):
        if not self.enabled: return None
        token=request.cookies.get(COOKIE,'')
        if not token or len(token)>128: return None
        with self.store.connection() as conn:
            row=conn.execute("""SELECT h.id,h.username FROM household h JOIN household_session s ON s.household_id=h.id
                WHERE s.token_hash=? AND s.expires_at>?""",(digest(token),int(time.time()))).fetchone()
            return dict(row) if row else None

    def require(self,request:Request):
        if not self.enabled: return None
        account=self.identify(request)
        if account is None: raise HTTPException(401,'Sign in to your household.')
        security.check_context(request,account['id'])
        return account['id']

    def login(self,request,data):
        if not self.enabled: raise HTTPException(403,'Household authentication is disabled in legacy mode.')
        now=time.monotonic()
        name=data.username.lower()
        with self.lock:
            while self.failures and self.failures[0]<=now-60:self.failures.popleft()
            for key,bucket in list(self.account_failures.items()):
                while bucket and bucket[0]<=now-60:bucket.popleft()
                if not bucket:del self.account_failures[key]
            if len(self.failures)>=80:raise HTTPException(429,'Authentication is busy. Try again in one minute.')
            bucket=self.account_failures.setdefault(name,deque())
            if len(bucket)>=8:raise HTTPException(429,'Too many login attempts. Try again in one minute.')
            self.failures.append(now)
            bucket.append(now)
        with self.store.connection() as conn:
            row=conn.execute('SELECT id,username,password_hash FROM household WHERE username=?',(data.username.lower(),)).fetchone()
        valid=verify_password(data.password,row['password_hash'] if row else self.dummy)
        if row is None or not valid: raise HTTPException(401,'Incorrect household username or password.')
        token=secrets.token_urlsafe(32)
        with self.store.connection() as conn:
            conn.execute('BEGIN IMMEDIATE')
            if not conn.execute('SELECT 1 FROM household WHERE id=? AND password_hash=?',
                                (row['id'],row['password_hash'])).fetchone():
                raise HTTPException(401,'Incorrect household username or password.')
            self._revoke(conn,request)
            conn.execute('DELETE FROM household_session WHERE expires_at<=?',(int(time.time()),))
            conn.execute('DELETE FROM household_session WHERE household_id=? AND token_hash IN (SELECT token_hash FROM household_session WHERE household_id=? ORDER BY expires_at DESC LIMIT -1 OFFSET 7)',(row['id'],row['id']))
            conn.execute('INSERT INTO household_session VALUES(?,?,?)',(digest(token),row['id'],int(time.time())+TTL))
        with self.lock:self.account_failures.pop(name,None)
        return token,{'id':row['id'],'username':row['username']}

    def _revoke(self,conn,request):
        token=request.cookies.get(COOKIE,'')
        if token and len(token)<=128:conn.execute('DELETE FROM household_session WHERE token_hash=?',(digest(token),))

    def router(self, *, uploads_enabled):
        api=APIRouter(prefix='/api/household')
        @api.get('/session')
        def session(request:Request):
            return {'enabled':self.enabled,'household':self.identify(request),'video_uploads_enabled':uploads_enabled}
        @api.post('/login')
        def login(data:Login,request:Request,response:Response):
            token,account=self.login(request,data)
            response.set_cookie(COOKIE,token,max_age=TTL,httponly=True,samesite='strict',secure=request.url.scheme=='https',path='/')
            return account
        @api.post('/reset-password')
        def reset(data:ResetPassword):
            if not self.enabled:
                raise HTTPException(403,'Household authentication is disabled.')
            return reset_password(self.store,data)
        @api.post('/logout')
        def logout(request:Request,response:Response):
            account=self.identify(request)
            if account is not None:security.check_context(request,account['id'])
            with self.store.connection() as conn:self._revoke(conn,request)
            response.delete_cookie(COOKIE,path='/',httponly=True,samesite='strict',secure=request.url.scheme=='https')
            return {'logged_out':True}
        return api
