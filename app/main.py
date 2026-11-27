import asyncio
import hashlib
import secrets
import json
from contextlib import asynccontextmanager
from uuid import UUID
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field
from app.config import Settings, ROOT, now
from app.domain import Selection, TripState
from app.files import report_path
from app.gateway import Gateway, Turn, current_turn
from app.store import Store
from app.workflow import run_turn

COOKIE = 'travel_owner'

class ChatInput(BaseModel):
    message: str = Field(min_length=1, max_length=3000)
    request_id: UUID
    selection: Selection | None = None

def create_app(settings=None):
    cfg = settings or Settings.load()

    @asynccontextmanager
    async def lifespan(app):
        cfg.check_live()
        app.state.store = Store(cfg.data_dir)
        app.state.locks = {}
        app.state.capacity = asyncio.Semaphore(4)
        async with Gateway(cfg) as gateway:
            app.state.gateway = gateway
            yield

    app = FastAPI(title='智能出行助手', lifespan=lifespan)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1', 'localhost', 'testserver'])

    @app.middleware('http')
    async def local_origin(request: Request, call_next):
        origin = request.headers.get('origin')
        if request.method not in {'GET', 'HEAD', 'OPTIONS'} and origin:
            if origin.rstrip('/') != str(request.base_url).rstrip('/'):
                return Response('Cross-origin request rejected', status_code=403)
        response = await call_next(request)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Cache-Control'] = 'no-store'
        return response

    def owner(request):
        token = request.cookies.get(COOKIE, '')
        if len(token) < 32 or len(token) > 200:
            raise HTTPException(401, '请先创建会话；浏览器需要允许本站Cookie')
        return hashlib.sha256(token.encode()).hexdigest()

    def owned(request, sid):
        try:
            sid = str(UUID(sid))
        except ValueError:
            raise HTTPException(404, '会话不存在') from None
        if not request.app.state.store.owns(owner(request), sid):
            raise HTTPException(404, '会话不存在')
        return sid

    @app.get('/api/health')
    async def health():
        return {'status': 'ok', 'version': 2, 'mode': cfg.mode, 'engine': cfg.engine,
                'time': now(), 'tools': list(app.state.gateway.catalog)}

    @app.post('/api/sessions')
    async def new_session(request: Request, response: Response):
        token = request.cookies.get(COOKIE, '')
        if len(token) < 32 or len(token) > 200:
            token = secrets.token_urlsafe(32)
        digest = hashlib.sha256(token.encode()).hexdigest()
        try:
            sid = app.state.store.create(digest)
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from None
        response.set_cookie(COOKIE, token, httponly=True, samesite='strict', secure=cfg.cookie_secure,
                            max_age=30*24*3600, path='/')
        return {'session_id': sid}

    @app.get('/api/sessions')
    async def sessions(request: Request):
        if not request.cookies.get(COOKIE):
            return {'sessions': []}
        return {'sessions': app.state.store.sessions(owner(request))}

    @app.get('/api/sessions/{session_id}')
    async def session(request: Request, session_id: str):
        sid = owned(request, session_id)
        return {'session_id': sid, 'turns': app.state.store.history(sid),
                'state': TripState.model_validate(app.state.store.state(sid)).model_dump()}

    @app.post('/api/sessions/{session_id}/chat')
    async def chat(request: Request, session_id: str, payload: ChatInput):
        sid = owned(request, session_id)
        message = payload.message.strip()
        if not message:
            raise HTTPException(422, '消息不能为空')
        lock = app.state.locks.setdefault(sid, asyncio.Lock())
        queue_deadline = asyncio.get_running_loop().time() + cfg.queue_timeout
        try:
            await asyncio.wait_for(lock.acquire(), cfg.queue_timeout)
        except asyncio.TimeoutError:
            raise HTTPException(429, '会话正在处理其他请求，请稍后重试同一个request_id') from None
        try:
            rid = str(payload.request_id)
            # A selection is part of the request identity, even when the button text is identical.
            identity = message if payload.selection is None else message + '\n[selection]' + json.dumps(payload.selection.model_dump(), sort_keys=True)
            old = app.state.store.receipt(sid, rid)
            if old:
                if (app.state.store.request_key(sid, rid) or old[0]) != identity:
                    raise HTTPException(409, '同一个request_id不能对应不同消息')
                return old[1]
            history = app.state.store.history(sid)
            if len(history) >= 300:
                raise HTTPException(409, '本会话已达300轮，请新建会话')
            turn = Turn(sid, cfg.max_tool_calls)
            saved_state = TripState.model_validate(app.state.store.state(sid)).model_dump()
            try:
                remaining = max(0.001, queue_deadline - asyncio.get_running_loop().time())
                await asyncio.wait_for(app.state.capacity.acquire(), remaining)
            except asyncio.TimeoutError:
                raise HTTPException(429, '处理容量已满，请稍后重试同一个request_id') from None
            context_token = current_turn.set(turn)
            try:
                response = await asyncio.wait_for(run_turn(cfg, app.state.gateway, history, message,
                    state=saved_state, selection=payload.selection.model_dump() if payload.selection else None,
                    variant=cfg.engine), cfg.chat_timeout)
                result = {**response, 'request_id': rid, 'mode': cfg.mode, 'engine': cfg.engine,
                          'traces': turn.traces, 'files': turn.files, 'created': now()}
            except asyncio.TimeoutError:
                result = {'request_id': rid, 'content': '处理超时，已完成的工具记录见下方；请缩小任务后重试。',
                          'mode': cfg.mode, 'traces': turn.traces, 'files': turn.files, 'created': now(), 'status': 'failed',
                          'state': saved_state, 'events': [], 'metrics': {'usage': None}}
            except Exception as exc:
                # Print the exception class only: raw provider exceptions may include credentials.
                print('Chat failed:', type(exc).__name__)
                result = {'request_id': rid, 'content': '处理失败，请核对配置、模型工具调用支持和服务器日志。',
                          'mode': cfg.mode, 'traces': turn.traces, 'files': turn.files, 'created': now(), 'status': 'failed',
                          'state': saved_state, 'events': [], 'metrics': {'usage': None}}
            finally:
                current_turn.reset(context_token)
                app.state.capacity.release()
            app.state.store.add(sid, rid, message, result, state=result['state'], request_key=identity)
            return result
        finally:
            lock.release()

    @app.get('/api/sessions/{session_id}/files/{file_id}')
    async def download(request: Request, session_id: str, file_id: str):
        sid = owned(request, session_id)
        try:
            path = report_path(cfg.data_dir, sid, file_id)
        except ValueError:
            raise HTTPException(404, '文件不存在') from None
        if not path.is_file():
            raise HTTPException(404, '文件不存在')
        return FileResponse(path, media_type='text/markdown; charset=utf-8', filename='出行报告.md')

    app.mount('/', StaticFiles(directory=ROOT / 'static', html=True), name='static')
    return app

app = create_app()
