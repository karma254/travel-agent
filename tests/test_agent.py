from dataclasses import replace
from uuid import uuid4
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatResult, ChatGeneration
from app.config import Settings
from app.gateway import Gateway, Turn, current_turn
from app.agent import live_answer

class ScriptedModel(BaseChatModel):
    """A test double that emits actual tool_calls; never used by the application."""
    @property
    def _llm_type(self):
        return 'scripted-test-model'

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        last = messages[-1]
        if not isinstance(last, ToolMessage):
            message = AIMessage(content='', tool_calls=[{'name':'geocode','args':{'address':'北京'},'id':'g1','type':'tool_call'}])
        elif last.name == 'geocode':
            message = AIMessage(content='', tool_calls=[{'name':'query_weather','args':{'adcode':'110000','kind':'current'},'id':'w1','type':'tool_call'}])
        else:
            message = AIMessage(content='北京天气查询完成；这是测试模型配合模拟天气。')
        return ChatResult(generations=[ChatGeneration(message=message)])

async def test_real_agent_graph_with_scripted_model(tmp_path, monkeypatch):
    monkeypatch.setattr('app.agent.build_model', lambda cfg: ScriptedModel())
    cfg = replace(Settings.load(),mode='demo',data_dir=tmp_path)
    async with Gateway(cfg) as gateway:
        assert 'session_id' not in next(t for t in gateway.tools if t.name == 'export_report').args
        turn = Turn(str(uuid4()), 10)
        token = current_turn.set(turn)
        try:
            answer = await live_answer(cfg,gateway,[],'查询北京天气')
            assert '测试模型' in answer
            assert [t['tool'] for t in turn.traces] == ['geocode','query_weather']
            assert all(t['result']['ok'] for t in turn.traces)
            # A forged ownership parameter is ignored; application context wins.
            other = str(uuid4())
            exported = await gateway.invoke('export_report', {'session_id':other,'title':'测试','content':'正文'})
            assert exported['ok']
            fid = exported['data']['file_id']
            assert (tmp_path/'exports'/turn.session_id/(fid+'.md')).is_file()
            assert not (tmp_path/'exports'/other).exists()
            turn.limit = turn.calls
            denied = await gateway.invoke('geocode', {'address':'北京'})
            assert denied['error']['code'] == 'TOOL_LIMIT'
        finally:
            current_turn.reset(token)
