from contextlib import asynccontextmanager, suppress
import asyncio
import logging
import sqlite3
from pathlib import Path
import os

import psycopg
from fastapi import APIRouter, Depends, FastAPI, Request, Response, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from . import pilot, privacy, visitor_limits
from .domain import Discovery, Submission, Remix
from .store import Store, NotFound
from .managed_identity import configured_identity
from .environment import staging_hostname, video_uploads_enabled
from . import video, moderation, admin, origin, household, ownership, personalization, security, drafts, travel, homecoming

STATIC=Path(__file__).parent/'static'
IDENTITY_CSP = (
    "default-src 'none'; script-src 'self' https://descopecdn.com/npm/@descope/; "
    "connect-src 'self' https://api.descope.com https://static.descope.com https://static2.descope.com; "
    "style-src 'self' 'unsafe-inline'; img-src 'self' data: https://static.descope.com; "
    "font-src 'self' data: https://descopecdn.com; object-src 'none'; "
    "base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
)
def create_app(db_path: Path | None = None, *, household_auth: bool | None = None):
    external_host = staging_hostname()
    if external_host and (db_path is not None or household_auth is False):
        raise RuntimeError('Staging requires its configured database and household authentication.')
    uploads_enabled = video_uploads_enabled()
    store=Store(db_path or os.getenv('DATABASE_URL') or Path(os.getenv('UNORDINARY_DB','data/unordinary.sqlite3')))
    enabled=household_auth if household_auth is not None else os.getenv('UNORDINARY_HOUSEHOLD_AUTH','1')!='0'
    private_catalog = os.getenv("UNORDINARY_PRIVATE_CATALOG", "0")
    if private_catalog not in {"0", "1"}:
        raise RuntimeError("UNORDINARY_PRIVATE_CATALOG must be 0 or 1.")
    managed = configured_identity(store)
    if (managed or private_catalog == "1") and not enabled:
        raise RuntimeError("A private catalog requires household authentication.")
    sessions=managed or household.Sessions(store,enabled)
    catalog_routes = APIRouter(
        dependencies=[Depends(sessions.require)] if managed or private_catalog == "1" else []
    )
    @asynccontextmanager
    async def lifespan(app):
        store.initialize()
        with store.connection() as c:
            c.execute(privacy.SCHEMA)
        with store.connection() as conn:
            conn.execute(pilot.SCHEMA)
            pilot.purge_expired(conn)
            visitor_limits.initialize(conn, create_tables=not store.is_postgres)
        if external_host:
            managed.provision_roster_households()
        video.initialize(store)
        if not enabled:
            with store.connection() as conn:
                if conn.execute('SELECT 1 FROM household').fetchone():
                    raise RuntimeError('Cannot disable household authentication on a database containing household accounts.')
        async def expire_interest():
            while True:
                await asyncio.sleep(3600)
                try:
                    await asyncio.to_thread(purge_interest)
                except (sqlite3.DatabaseError, psycopg.Error):
                    logging.getLogger(__name__).warning("Pilot interest expiry will retry in one hour.")
        def purge_interest():
            with store.connection() as conn:
                pilot.purge_expired(conn)
        expiry_task = asyncio.create_task(expire_interest())
        try:
            yield
        finally:
            expiry_task.cancel()
            with suppress(asyncio.CancelledError):
                await expiry_task
    app=FastAPI(title='Unordinary local pilot',version='0.6.2',lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
    hosts = [external_host] if external_host else ["localhost", "127.0.0.1", "[::1]", "testserver"]
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts, www_redirect=False)
    @app.middleware('http')
    async def secure_headers(request: Request, call_next):
        if request.method in {'POST','PUT','DELETE','PATCH'}:
            origin=request.headers.get('origin')
            expected = f'https://{external_host}' if external_host else f'{request.url.scheme}://{request.url.netloc}'
            if (external_host or origin is not None) and origin != expected:
                return JSONResponse({'detail':'Cross-origin writes are not allowed.'},status_code=403)
        response=await call_next(request)
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; media-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        if managed and response.status_code == 200 and request.url.path in {'/identity/admin', '/identity/household'}:
            response.headers['Content-Security-Policy'] = IDENTITY_CSP
        if external_host:
            response.headers['Strict-Transport-Security']='max-age=31536000'
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='no-referrer'
        response.headers['Cache-Control']='no-store'
        return response
    app.add_middleware(security.BoundedRequestBody)
    @app.exception_handler(RequestValidationError)
    async def invalid_request(request,exc):return security.validation_response(request,exc)
    @app.exception_handler(NotFound)
    async def not_found(request, exc): return JSONResponse({'detail':'Experience not found'},status_code=404)
    @app.get('/api/identity/config')
    def identity_config(): return managed.config() if managed else {'provider':'local'}
    @app.get('/api/health')
    def health(request: Request, response: Response):
        if external_host:
            response.headers["X-Unordinary-Visitor-Network"] = "present" if visitor_limits.edge_address(request) else "missing"
            try:
                with store.connection() as conn:
                    if not conn.execute('SELECT 1 FROM visible_experience LIMIT 1').fetchone():
                        raise HTTPException(503, 'Catalog unavailable.')
            except psycopg.Error:
                raise HTTPException(503, 'Database unavailable.') from None
        return {'status':'ok'}

    @app.get('/api/household/discovery')
    def personalized(actor=Depends(sessions.require)):return personalization.read(store,actor)
    @app.put('/api/household/preferences')
    def preferences(data:personalization.Preferences,actor=Depends(sessions.require)):return personalization.save(store,actor,data)
    @app.delete('/api/household/preferences')
    def clear_preferences(actor=Depends(sessions.require)):return personalization.save(store,actor,None)
    @catalog_routes.get('/api/experiences')
    def catalog(): return store.public()
    @catalog_routes.post('/api/discover')
    def discover(query: Discovery): return store.discover(query)
    @app.get('/api/discovery/summary')
    def browse_summary(actor=Depends(sessions.require)): return store.browse_summary(actor)
    @catalog_routes.get('/api/experiences/{id}')
    def detail(id: str): return store.get_public(id)
    @catalog_routes.get('/api/experiences/{id}/lineage')
    def lineage(id: str): return store.lineage(id)
    @app.get('/api/local/experiences/{id}/origin')
    def experience_origin(id: str,actor=Depends(sessions.require)): return origin.local_context(store,id,actor)
    @app.post('/api/experiences',status_code=201)
    def submit(data: Submission,actor=Depends(sessions.require)): return store.submit(data,actor=actor)
    @app.post('/api/experiences/{id}/remix',status_code=201)
    def remix(id: str,data: Remix,actor=Depends(sessions.require)): return store.submit(data,id,actor)
    @app.put('/api/experiences/{id}/saved')
    def save(id: str,actor=Depends(sessions.require)): return store.mark(id,'saved',actor=actor)
    @app.delete('/api/experiences/{id}/saved')
    def unsave(id: str,actor=Depends(sessions.require)): return store.mark(id,'saved',False,actor)
    @app.put('/api/experiences/{id}/completed')
    def complete(id: str,actor=Depends(sessions.require)): return store.mark(id,'completed',actor=actor)
    @app.put('/api/submissions/{id}')
    def revise(id: str,data: moderation.Revision,actor=Depends(sessions.require)): return moderation.revise(store,id,data,actor)
    @app.delete('/api/submissions/{id}')
    def discard(id: str,actor=Depends(sessions.require)): return store.discard(id,actor)
    @app.get('/api/workshop')
    def workshop(actor=Depends(sessions.require)): return store.workshop(actor)
    @app.post('/api/experiences/{id}/plays',status_code=201)
    def record_play(id:str,data:ownership.Play,actor=Depends(sessions.require)):return ownership.record_play(store,actor,id,data)
    @app.get('/api/experiences/{id}/last-note')
    def last_note(id:str,actor=Depends(sessions.require)):
        return ownership.last_note(store,actor,id)
    @app.get('/api/plays')
    def journal(limit:int=50,offset:int=0,actor=Depends(sessions.require)):
        if not 1<=limit<=100 or not 0<=offset<=100000:raise HTTPException(422,'Invalid journal page.')
        return ownership.journal(store,actor,limit,offset)
    @app.get('/')
    def index(request:Request):
        if enabled and sessions.identify(request) is None:
            if managed:
                return FileResponse(STATIC/'home.html')
            return RedirectResponse('/account',status_code=303)
        return FileResponse(STATIC/'index.html')
    @app.get('/identity/{role}')
    def identity_page(role: str):
        if not managed or role not in {'admin', 'household'}:
            raise HTTPException(404, 'Sign-in page unavailable.')
        return FileResponse(STATIC/'identity.html')
    @app.get('/account')
    def account():return FileResponse(STATIC/'account.html')
    @app.get('/admin')
    def admin_page(): return FileResponse(STATIC/'admin.html')
    @app.get("/join")
    def join_page(): return FileResponse(STATIC/"join.html")
    app.include_router(privacy.router(store,sessions.require,managed=managed is not None))
    app.include_router(pilot.router(store))
    app.include_router(catalog_routes)
    app.include_router(sessions.router(uploads_enabled=uploads_enabled))
    app.include_router(travel.router(store,sessions.require))
    app.include_router(homecoming.router(store,sessions.require))
    app.include_router(drafts.router(store,sessions.require))
    app.include_router(video.router(store,sessions.require,uploads_enabled=uploads_enabled))
    app.include_router(admin.router(store,os.getenv('UNORDINARY_ADMIN_PASSWORD'),enabled,managed=managed))
    app.mount('/static',StaticFiles(directory=STATIC),name='static')
    return app
app=create_app()
