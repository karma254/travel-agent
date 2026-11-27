import asyncio
from langchain_core.tools import tool
from langchain.agents import create_agent
from app.config import Settings
from app.agent import build_model

@tool
def add(a: int, b: int) -> int:
    """Add two integers. Use this tool for the addition test."""
    return a + b

async def main():
    cfg = Settings.load()
    if not cfg.model_key or not cfg.model_url:
        raise SystemExit('Configure QWEN_API_KEY and QWEN_BASE_URL first')
    agent = create_agent(build_model(cfg), [add], system_prompt='必须调用add工具完成用户的加法，并基于工具结果回答。')
    result = await agent.ainvoke({'messages':[{'role':'user','content':'请用工具计算17加25'}]}, config={'recursion_limit':8})
    calls = [c for m in result['messages'] for c in getattr(m, 'tool_calls', [])]
    print('Tool calls:', calls)
    print('Answer:', result['messages'][-1].content)
    if not any(c['name'] == 'add' for c in calls):
        raise SystemExit('FAILED: no structured add tool call')
    print('PASS: structured tool calling was observed. Check the result is 42.')

asyncio.run(main())
