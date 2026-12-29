"""Bound API request intake and redact validation details on credential endpoints."""
import asyncio
from fastapi import HTTPException
from fastapi.responses import JSONResponse

MAX_BODY=64*1024
BODY_TIMEOUT=10
MAX_INTAKES=16

class BoundedRequestBody:
    """Buffer small API mutations only; video upload routes stream with their own bound."""
    def __init__(self,app):
        self.app=app
        self.active=0

    async def __call__(self,scope,receive,send):
        path=scope.get('path','')
        method=scope.get('method','')
        upload=method=='PUT' and path.startswith('/api/local/videos/') and path.count('/')==4
        if scope['type']!='http' or not path.startswith('/api/') or method not in ('POST','PUT','DELETE','PATCH') or upload:
            return await self.app(scope,receive,send)
        async def reject(status,detail):
            await JSONResponse({'detail':detail},status_code=status,headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})(scope,receive,send)
        headers=dict(scope.get('headers',[]))
        try:
            length=int(headers.get(b'content-length',b'0'))
        except ValueError:
            return await reject(400,'Invalid content length.')
        if length<0:return await reject(400,'Invalid content length.')
        if length>MAX_BODY:return await reject(413,'Request body is too large.')
        if self.active>=MAX_INTAKES:return await reject(503,'Request intake is busy. Try again.')
        self.active+=1
        chunks=bytearray()
        try:
            try:
                async with asyncio.timeout(BODY_TIMEOUT):
                    while True:
                        message=await receive()
                        if message['type']=='http.disconnect':return
                        if message['type']!='http.request':return await reject(400,'Invalid request body.')
                        body=message.get('body',b'')
                        if len(chunks)+len(body)>MAX_BODY:return await reject(413,'Request body is too large.')
                        chunks.extend(body)
                        if not message.get('more_body',False):break
            except TimeoutError:
                return await reject(408,'Request intake timed out.')
            delivered=False
            async def replay():
                nonlocal delivered
                if not delivered:
                    delivered=True
                    return {'type':'http.request','body':bytes(chunks),'more_body':False}
                return await receive()
            await self.app(scope,replay,send)
        finally:self.active-=1

def validation_response(request,exc):
    # Never echo input, context, arbitrary field names, or custom validator strings.
    if request.url.path.startswith(('/api/household/login','/api/household/reset-password','/api/admin/login','/api/admin/households')):
        return JSONResponse({'detail':'Invalid account details. Check the required fields.'},status_code=422)
    return JSONResponse({'detail':'Invalid request. Check the required fields and allowed values.'},status_code=422)

def check_context(request,actor):
    expected=request.headers.get('x-household-context')
    browser=bool(request.headers.get('sec-fetch-site') or request.headers.get('origin'))
    # Native video elements cannot attach custom headers. Version-specific URLs
    # prevent a stale page from playing the next household's recording.
    native_media=(request.method=='GET' and request.headers.get('sec-fetch-dest')=='video'
                  and request.url.path.startswith('/api/local/videos/') and request.url.path.endswith('/content'))
    if expected is not None:
        if expected==actor:return
    elif native_media and request.query_params.get('version_id'):
        return
    elif not browser:
        return
    raise HTTPException(409,'Household context changed. Reopen Unordinary before continuing.',
                        headers={'X-Household-Context-Changed':'1'})
