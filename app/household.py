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
from . import ownership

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
    return {'id':actor,'username':username,'claimed_legacy':data.claim_legacy}

class Sessions:
    def __init__(self,store,enabled):
        self.store=store
        self.enabled=enabled
        self.failures=deque()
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
        return account['id']

    def login(self,request,data):
        if not self.enabled: raise HTTPException(403,'Household authentication is disabled in legacy mode.')
        now=time.monotonic()
        with self.lock:
            while self.failures and self.failures[0]<=now-60:self.failures.popleft()
            if len(self.failures)>=8: raise HTTPException(429,'Too many login attempts. Try again in one minute.')
            # Count attempts up front, including concurrent requests; successes clear below.
            self.failures.append(now)
        with self.store.connection() as conn:
            row=conn.execute('SELECT id,username,password_hash FROM household WHERE username=?',(data.username.lower(),)).fetchone()
        valid=verify_password(data.password,row['password_hash'] if row else self.dummy)
        if row is None or not valid: raise HTTPException(401,'Incorrect household username or password.')
        token=secrets.token_urlsafe(32)
        with self.store.connection() as conn:
            conn.execute('BEGIN IMMEDIATE')
            self._revoke(conn,request)
            conn.execute('DELETE FROM household_session WHERE expires_at<=?',(int(time.time()),))
            conn.execute('DELETE FROM household_session WHERE household_id=? AND token_hash IN (SELECT token_hash FROM household_session WHERE household_id=? ORDER BY expires_at DESC LIMIT -1 OFFSET 7)',(row['id'],row['id']))
            conn.execute('INSERT INTO household_session VALUES(?,?,?)',(digest(token),row['id'],int(time.time())+TTL))
        with self.lock:self.failures.clear()
        return token,{'id':row['id'],'username':row['username']}

    def _revoke(self,conn,request):
        token=request.cookies.get(COOKIE,'')
        if token and len(token)<=128:conn.execute('DELETE FROM household_session WHERE token_hash=?',(digest(token),))

    def router(self):
        api=APIRouter(prefix='/api/household')
        @api.get('/session')
        def session(request:Request):
            return {'enabled':self.enabled,'household':self.identify(request)}
        @api.post('/login')
        def login(data:Login,request:Request,response:Response):
            token,account=self.login(request,data)
            response.set_cookie(COOKIE,token,max_age=TTL,httponly=True,samesite='strict',secure=request.url.scheme=='https',path='/')
            return account
        @api.post('/logout')
        def logout(request:Request,response:Response):
            with self.store.connection() as conn:self._revoke(conn,request)
            response.delete_cookie(COOKIE,path='/',httponly=True,samesite='strict',secure=request.url.scheme=='https')
            return {'logged_out':True}
        return api
