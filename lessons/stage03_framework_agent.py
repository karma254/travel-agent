"""Stage 3: compare create_agent with the visible manual loop on the same task."""
import argparse
import asyncio
import json

from langchain.agents import create_agent
from lessons.stage02_manual_agent import lesson_setup


async def main(args):
    cfg, model, tools, question = lesson_setup(args.task, args.live)
    agent = create_agent(model, tools, system_prompt="必须调用工具完成任务。依据真实工具结果回答，失败或候选不唯一先明确说明。")
    result = await asyncio.wait_for(
        agent.ainvoke({"messages": [{"role": "user", "content": question}]}, config={"recursion_limit": 12}),
        cfg.chat_timeout,
    )
    for index, message in enumerate(result["messages"]):
        print(f"{index:02d} {message.type}: {message.model_dump_json(exclude_none=True)}")
    calls = [call for message in result["messages"] for call in getattr(message, "tool_calls", [])]
    print(json.dumps({"answer": result["messages"][-1].content, "tool_calls": calls, "real_model": args.live}, ensure_ascii=False, indent=2))
    if not calls:
        raise SystemExit("No structured tool call was observed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", choices=["add", "weather"], default="add")
    parser.add_argument("--live", action="store_true")
    asyncio.run(main(parser.parse_args()))
