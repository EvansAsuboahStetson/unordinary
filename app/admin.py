"""A separate local moderator role; no public household accounts yet."""
import hashlib
import hmac
import secrets
import time
from collections import deque
from threading import Lock
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, StringConstraints
from . import pilot, moderation, video, origin, household, ownership

COOKIE='unordinary_admin'
TTL=8*60*60

class Login(BaseModel):
    model_config=ConfigDict(extra='forbid')
    password: Annotated[str,StringConstraints(min_length=1,max_length=256)]

class AdminSessions:
    def __init__(self,password):
        self.password=password.encode() if password and 16<=len(password)<=256 else None
        self.sessions={}
        self.failures=deque()
        self.lock=Lock()
    def _digest(self,token):
        return hashlib.sha256(token.encode()).digest()
    def login(self,password):
        if self.password is None:
            raise HTTPException(503,'Admin is disabled. Configure UNORDINARY_ADMIN_PASSWORD (at least 16 characters).')
        now=time.monotonic()
        with self.lock:
            while self.failures and self.failures[0]<=now-60: self.failures.popleft()
            if len(self.failures)>=5:
                raise HTTPException(429,'Too many attempts. Try again in one minute.')
            if not hmac.compare_digest(password.encode(),self.password):
                self.failures.append(now)
                raise HTTPException(401,'Incorrect admin password.')
            self.failures.clear()
            self.sessions={key:expiry for key,expiry in self.sessions.items() if expiry>now}
            if len(self.sessions)>=32:
                del self.sessions[min(self.sessions,key=self.sessions.get)]
            token=secrets.token_urlsafe(32)
            self.sessions[self._digest(token)]=now+TTL
            return token
    def require(self,request:Request):
        if self.password is None: raise HTTPException(503,'Admin is not configured.')
        token=request.cookies.get(COOKIE,'')
        if not token or len(token)>128: raise HTTPException(401,'Sign in as administrator.')
        with self.lock:
            if self.sessions.get(self._digest(token),0)<=time.monotonic():
                raise HTTPException(401,'Admin session expired. Sign in again.')
        return 'admin'
    def logout(self,request):
        token=request.cookies.get(COOKIE,'')
        if token and len(token)<=128:
            with self.lock: self.sessions.pop(self._digest(token),None)

def router(store,password,household_auth=False,*,managed=None):
    sessions=AdminSessions(None if managed else password)
    require_admin = managed.require_admin if managed else sessions.require
    api=APIRouter(prefix='/api/admin')
    @api.get("/pilot-interest.csv")
    def export_interest(role=Depends(require_admin)):
        from .pilot import export
        return export(store)

    @api.post("/pilot-interest/remove")
    def remove_interest(data:pilot.InterestEmail, role=Depends(require_admin)):
        with store.connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("DELETE FROM pilot_interest WHERE email=?", (data.email.lower(),))
        return {"removed": True}

    @api.post('/login')
    def login(data:Login,response:Response,request:Request):
        if managed: raise HTTPException(403,"Use Descope administrator sign-in.")
        token=sessions.login(data.password)
        sessions.logout(request)
        response.set_cookie(COOKIE,token,max_age=TTL,httponly=True,samesite='strict',secure=request.url.scheme=='https',path='/api/admin')
        return {'role':'admin'}
    @api.get('/session')
    def session(role=Depends(require_admin)):
        return {'role':'admin'}
    @api.post('/logout')
    def logout(request:Request,response:Response,role=Depends(require_admin)):
        if managed:
            managed.logout("admin", request, response)
            return {"logged_out": True}
        sessions.logout(request)
        response.delete_cookie(COOKIE,path='/api/admin',httponly=True,samesite='strict',secure=request.url.scheme=='https')
        return {'logged_out':True}
    @api.get('/households')
    def households(role=Depends(require_admin)):
        if not household_auth: return {'enabled':False,'households':[]}
        with store.connection() as conn:
            conn.execute('BEGIN')
            return {'enabled':True,'households':[dict(r) for r in conn.execute('SELECT id,username,created_at FROM household ORDER BY created_at,id')],'legacy':ownership.legacy_status(conn)}
    @api.post('/households',status_code=201)
    def create_household(data:household.Provision,role=Depends(require_admin)):
        if managed: raise HTTPException(403,"Provision verified households through the identity map.")
        if not household_auth:raise HTTPException(403,'Household authentication is disabled.')
        return household.provision(store,data)
    @api.post('/households/reset-code')
    def issue_code(data:household.ResetTarget,role=Depends(require_admin)):
        if managed: raise HTTPException(403,"Use the managed provider for recovery.")
        if not household_auth:
            raise HTTPException(403,'Household authentication is disabled.')
        return household.issue_reset(store,data.username)
    @api.get('/submissions')
    def queue(limit:int=50,offset:int=0,role=Depends(require_admin)):
        if not 1<=limit<=100 or not 0<=offset<=100000:
            raise HTTPException(422,'Invalid page.')
        return moderation.list_submissions(store,limit,offset)
    @api.post('/submissions/{id}/decision')
    def decision(id:str,data:moderation.Decision,role=Depends(require_admin)):
        return moderation.decide(store,id,data,operator=role if managed else None)
    @api.get('/submissions/{id}/video')
    def clip(id:str,version:int,request:Request,role=Depends(require_admin)):
        with store.connection() as conn:
            conn.execute('BEGIN')
            moderation.version_check(moderation.state(conn,id),version)
            row=conn.execute('SELECT content FROM video WHERE experience_id=?',(id,)).fetchone()
            if not row: raise HTTPException(404,'Video not found.')
            return video.playback(row['content'],request.headers.get('range'))
    @api.get('/submissions/{id}/source-video')
    def source_clip(id:str,version_id:str,request:Request,role=Depends(require_admin)):
        with store.connection() as conn:
            conn.execute('BEGIN')
            row=moderation.state(conn,id)
            parent=row['parent_id']
            parent_row=origin.visible(conn,parent) if parent else None
            if parent_row is None:
                raise HTTPException(404,'Source video not available.')
            context=origin.describe(conn,row,store.decode_visible)
            if not context['clip']:
                raise HTTPException(404,'Source video not available.')
            if context['clip']['version_id']!=version_id:
                raise HTTPException(409,'That video version is no longer available.')
            return video.playback(origin.versioned_bytes(conn,parent,version_id,origin.source_actor(conn,row,parent_row)),request.headers.get('range'))
    return api
