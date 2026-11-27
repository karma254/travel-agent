"""Explicit MCP -> LangChain bridge, with server-injected export ownership."""
import asyncio
import copy
import json
import os
import sys
import time
from contextlib import AsyncExitStack
from contextvars import ContextVar
from dataclasses import dataclass, field
from fastmcp import Client
from fastmcp.client.transports import StdioTransport
from langchain_core.tools import StructuredTool
from app.config import ROOT, Settings
from app.provider import failed

@dataclass
class Turn:
    session_id: str
    limit: int
    traces: list = field(default_factory=list)
    files: list = field(default_factory=list)
    calls: int = 0

current_turn: ContextVar[Turn] = ContextVar('current_turn')

class Gateway:
    def __init__(self, cfg: Settings):
        self.cfg = cfg
        self.stack = AsyncExitStack()
        self.clients, self.catalog = {}, {}
        self.tools = []

    async def __aenter__(self):
        try:
            for group in ('maps', 'weather', 'files'):
                # Explicit interpreter and working directory avoid Windows venv/path bugs.
                env = {'APP_MODE': self.cfg.mode, 'DATA_DIR': str(self.cfg.data_dir),
                       'AMAP_API_KEY': self.cfg.amap_key, 'PYTHONUTF8': '1'}
                if os.getenv('PYTHONPATH'):
                    env['PYTHONPATH'] = os.environ['PYTHONPATH']
                transport = StdioTransport(command=sys.executable,
                    args=['-m', 'mcp_servers.' + group], cwd=str(ROOT), env=env)
                client = await self.stack.enter_async_context(Client(transport, timeout=self.cfg.tool_timeout))
                for entry in await client.list_tools():
                    if entry.name in self.catalog:
                        raise RuntimeError('Duplicate MCP tool: ' + entry.name)
                    self.clients[entry.name] = client
                    self.catalog[entry.name] = entry
                    schema = copy.deepcopy(entry.inputSchema)
                    schema.get('properties', {}).pop('session_id', None)
                    if 'required' in schema:
                        schema['required'] = [k for k in schema['required'] if k != 'session_id']
                    self.tools.append(StructuredTool.from_function(
                        coroutine=self.make_call(entry.name), name=entry.name,
                        description=entry.description or entry.name, args_schema=schema))
            return self
        except BaseException:
            await self.stack.aclose()
            raise

    async def __aexit__(self, *args):
        await self.stack.aclose()

    def make_call(self, name):
        async def call(**kwargs):
            return json.dumps(await self.invoke(name, kwargs), ensure_ascii=False)
        return call

    async def invoke(self, name: str, arguments: dict):
        turn = current_turn.get()
        turn.calls += 1
        start = time.monotonic()
        public_args = {k: v for k, v in arguments.items() if k != 'session_id'}
        args = dict(public_args)
        if name == 'export_report':
            args['session_id'] = turn.session_id
        try:
            if turn.calls > turn.limit:
                result = failed('TOOL_LIMIT', '本轮工具调用次数达到上限，请停止调用并说明未完成部分')
            else:
                response = await asyncio.wait_for(self.clients[name].call_tool(name, args), self.cfg.tool_timeout)
                result = getattr(response, 'data', None)
                if not isinstance(result, dict):
                    structured = getattr(response, 'structured_content', None)
                    result = structured if isinstance(structured, dict) else json.loads(response.content[0].text)
                if not isinstance(result, dict) or 'ok' not in result:
                    result = failed('BAD_TOOL_RESULT', '工具返回了未约定的数据结构')
        except asyncio.TimeoutError:
            result = failed('TOOL_TIMEOUT', '工具执行超时，未确认执行结果')
        except Exception:
            # Never send raw transport exceptions / URLs / keys to the model or browser.
            result = failed('TOOL_FAILURE', '工具执行失败，请检查服务器日志和输入参数')
        # Display bounded evidence. Export contents are in the report rather than repeated in the trace.
        logged_args = dict(public_args)
        if 'content' in logged_args:
            logged_args['content'] = '[导出正文省略]'
        turn.traces.append({'tool': name, 'arguments': logged_args, 'result': result,
                            'duration_ms': round((time.monotonic() - start) * 1000)})
        if name == 'export_report' and result.get('ok'):
            info = result['data']
            file = {**info, 'url': f'/api/sessions/{turn.session_id}/files/{info["file_id"]}'}
            if file not in turn.files:
                turn.files.append(file)
        return result
