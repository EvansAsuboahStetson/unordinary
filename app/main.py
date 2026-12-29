from contextlib import asynccontextmanager
from pathlib import Path
import os
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from .domain import Discovery, Submission, Remix
from .store import Store, NotFound
from . import video, moderation, admin, origin

STATIC=Path(__file__).parent/'static'
def create_app(db_path: Path | None = None):
    store=Store(db_path or Path(os.getenv('UNORDINARY_DB','data/unordinary.sqlite3')))
    @asynccontextmanager
    async def lifespan(app):
        store.initialize(); video.initialize(store); yield
    app=FastAPI(title='Unordinary local pilot',version='0.4.0',lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
    # This pilot has one local workspace, not multi-user authentication.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]", "testserver"])
    @app.middleware('http')
    async def secure_headers(request: Request, call_next):
        # Local demo only; reject cross-origin browser writes including simple POSTs.
        if request.method in {'POST','PUT','DELETE'}:
            origin=request.headers.get('origin')
            if origin and origin!=f'{request.url.scheme}://{request.url.netloc}':
                return JSONResponse({'detail':'Cross-origin writes are not allowed.'},status_code=403)
        response=await call_next(request)
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; media-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='no-referrer'
        response.headers['Cache-Control']='no-store'
        return response
    @app.exception_handler(NotFound)
    async def not_found(request, exc): return JSONResponse({'detail':'Experience not found'},status_code=404)
    @app.get('/api/health')
    def health(): return {'status':'ok'}
    @app.get('/api/experiences')
    def catalog(): return store.public()
    @app.post('/api/discover')
    def discover(query: Discovery): return store.discover(query)
    @app.get('/api/experiences/{id}')
    def detail(id: str): return store.get_public(id)
    @app.get('/api/experiences/{id}/lineage')
    def lineage(id: str): return store.lineage(id)
    @app.get('/api/local/experiences/{id}/origin')
    def experience_origin(id: str): return origin.local_context(store,id)
    @app.post('/api/experiences',status_code=201)
    def submit(data: Submission): return store.submit(data)
    @app.post('/api/experiences/{id}/remix',status_code=201)
    def remix(id: str,data: Remix): return store.submit(data,id)
    @app.put('/api/experiences/{id}/saved')
    def save(id: str): return store.mark(id,'saved')
    @app.delete('/api/experiences/{id}/saved')
    def unsave(id: str): return store.mark(id,'saved',False)
    @app.put('/api/experiences/{id}/completed')
    def complete(id: str): return store.mark(id,'completed')
    @app.put('/api/submissions/{id}')
    def revise(id: str,data: moderation.Revision): return moderation.revise(store,id,data)
    @app.delete('/api/submissions/{id}')
    def discard(id: str): return store.discard(id)
    @app.get('/api/workshop')
    def workshop(): return store.workshop()
    @app.get('/')
    def index(): return FileResponse(STATIC/'index.html')
    @app.get('/admin')
    def admin_page(): return FileResponse(STATIC/'admin.html')
    app.include_router(video.router(store))
    app.include_router(admin.router(store,os.getenv('UNORDINARY_ADMIN_PASSWORD')))
    app.mount('/static',StaticFiles(directory=STATIC),name='static')
    return app
app=create_app()
