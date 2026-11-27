"""Stage 2: a visible, bounded model/tool loop.

The default ScriptedLessonModel is a test double, not a real language model.
Use --live only after configuring QWEN_API_KEY and QWEN_BASE_URL.
"""
import argparse
import asyncio
import json
import time
from dataclasses import dataclass, replace
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import BaseTool, tool
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.config import Settings
from app.provider import Amap


class AddArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")
    a: int = Field(strict=True)
    b: int = Field(strict=True)


@tool(args_schema=AddArguments)
def add(a: int, b: int) -> int:
    """Add two integers. The result must come from this tool, not mental arithmetic."""
    return a + b


def weather_tools(cfg: Settings) -> list[BaseTool]:
    provider = Amap(cfg)

    @tool
    async def geocode(address: str) -> dict:
        """Resolve an explicit city/address. Stop and ask if candidates are not unique."""
        return await provider.geocode(address)

    @tool
    async def query_weather(adcode: str) -> dict:
        """Query current weather using an administrative code returned by geocode."""
        return await provider.weather(adcode, "current")

    return [geocode, query_weather]


class ScriptedLessonModel(BaseChatModel):
    """Fixed lesson behavior; it does not demonstrate natural-language understanding."""

    task: str = "add"

    @property
    def _llm_type(self):
        return "scripted-lesson-model"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        last = messages[-1]
        if self.task == "add":
            if isinstance(last, ToolMessage):
                result = json.loads(last.content)
                # The manual loop wraps results in ok/data; create_agent keeps
                # an integer tool's plain JSON result. Both must use the value.
                if isinstance(result, dict) and not result.get("ok", True):
                    response = AIMessage(content="工具失败：" + last.content)
                else:
                    value = result.get("data") if isinstance(result, dict) else result
                    response = AIMessage(content=f"工具结果为 {value}。")
            else:
                response = AIMessage(content="", tool_calls=[{"name": "add", "args": {"a": 17, "b": 25}, "id": "add-1", "type": "tool_call"}])
        elif not isinstance(last, ToolMessage):
            response = AIMessage(content="", tool_calls=[{"name": "geocode", "args": {"address": "北京"}, "id": "geo-1", "type": "tool_call"}])
        elif last.name == "geocode":
            result = json.loads(last.content)
            candidates = result.get("data", {}).get("candidates", [])
            if len(candidates) == 1:
                response = AIMessage(content="", tool_calls=[{"name": "query_weather", "args": {"adcode": candidates[0]["adcode"]}, "id": "weather-1", "type": "tool_call"}])
            else:
                response = AIMessage(content="地点不唯一或查询失败，请明确地址。")
        else:
            response = AIMessage(content="天气工具返回：" + last.content)
        return ChatResult(generations=[ChatGeneration(message=response)])


@dataclass
class LoopResult:
    content: str
    messages: list[BaseMessage]
    traces: list[dict]
    stop_reason: str
    model_calls: int


async def run_manual_loop(
    model: BaseChatModel,
    tools: list[BaseTool],
    question: str,
    *,
    max_steps: int = 6,
    max_tool_calls: int = 8,
    timeout: float = 30,
) -> LoopResult:
    """Build the message protocol explicitly; the model never executes Python itself.

    max_steps bounds model requests; max_tool_calls bounds attempted tool calls.
    Tools execute sequentially here so that the protocol is easy to inspect.
    """
    if max_steps < 1 or max_tool_calls < 1 or timeout <= 0:
        raise ValueError("Steps, tool budget and timeout must be positive")
    registry = {entry.name: entry for entry in tools}
    if len(registry) != len(tools):
        raise ValueError("Tool names must be unique")
    bound = model.bind_tools(tools)
    messages: list[BaseMessage] = [
        SystemMessage(content="使用工具完成任务。工具报错时明确失败；地点候选不唯一先追问。禁止编造工具结果。"),
        HumanMessage(content=question),
    ]
    traces: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    attempted = 0
    for model_call in range(1, max_steps + 1):
        response = await asyncio.wait_for(bound.ainvoke(messages), timeout)
        if not isinstance(response, AIMessage):
            raise TypeError("The chat model must return AIMessage")
        if response.invalid_tool_calls:
            return LoopResult("模型产生了无法解析的工具参数。", messages + [response], traces, "invalid_tool_calls", model_call)
        messages.append(response)
        if not response.tool_calls:
            content = response.content if isinstance(response.content, str) else json.dumps(response.content, ensure_ascii=False)
            return LoopResult(content, messages, traces, "final_answer", model_call)
        ids = [call["id"] for call in response.tool_calls]
        if any(not value or value in seen_ids for value in ids) or len(ids) != len(set(ids)):
            return LoopResult("工具调用ID缺失或重复，停止执行。", messages, traces, "invalid_tool_call_id", model_call)
        seen_ids.update(ids)
        for call in response.tool_calls:
            attempted += 1
            started = time.perf_counter()
            name = call["name"]
            if attempted > max_tool_calls:
                result = {"ok": False, "error": {"code": "TOOL_LIMIT", "message": "Tool budget exhausted"}}
            elif name not in registry:
                result = {"ok": False, "error": {"code": "UNKNOWN_TOOL", "message": "Tool is not on the allowlist"}}
            else:
                try:
                    raw = await asyncio.wait_for(registry[name].ainvoke(call["args"]), timeout)
                    result = raw if isinstance(raw, dict) and "ok" in raw else {"ok": True, "data": raw}
                except asyncio.TimeoutError:
                    result = {"ok": False, "error": {"code": "TOOL_TIMEOUT", "message": "Execution result is unconfirmed"}}
                except ValidationError:
                    result = {"ok": False, "error": {"code": "INVALID_ARGUMENTS", "message": "Arguments do not match the tool schema"}}
                except Exception as exc:
                    # Types are sufficient for this lesson; raw exceptions can contain request URLs.
                    result = {"ok": False, "error": {"code": "TOOL_ERROR", "message": type(exc).__name__}}
            traces.append({"tool_call_id": call["id"], "tool": name, "arguments": call["args"], "result": result,
                           "duration_ms": round((time.perf_counter() - started) * 1000, 2)})
            messages.append(ToolMessage(content=json.dumps(result, ensure_ascii=False), tool_call_id=call["id"], name=name))
    return LoopResult("达到模型调用轮数上限，任务未确认完成。", messages, traces, "step_limit", max_steps)


def lesson_setup(task: str, live: bool):
    cfg = replace(Settings.load(), mode="live" if live else "demo")
    if live:
        if not cfg.model_key or not cfg.model_url:
            raise SystemExit("--live requires QWEN_API_KEY and QWEN_BASE_URL; real API calls may incur charges.")
        if task == "weather" and not cfg.amap_key:
            raise SystemExit("Weather --live additionally requires AMAP_API_KEY.")
        from app.agent import build_model
        model = build_model(cfg)
    else:
        model = ScriptedLessonModel(task=task)
    tools = [add] if task == "add" else weather_tools(cfg)
    question = "请调用工具计算17加25。" if task == "add" else "查询北京当前天气，标明来源与时间。"
    return cfg, model, tools, question


async def main(args):
    _, model, tools, question = lesson_setup(args.task, args.live)
    result = await run_manual_loop(model, tools, question, max_steps=args.max_steps)
    for index, message in enumerate(result.messages):
        print(f"{index:02d} {message.type}: {message.model_dump_json(exclude_none=True)}")
    print(json.dumps({"answer": result.content, "stop_reason": result.stop_reason, "model_calls": result.model_calls,
                      "traces": result.traces, "real_model": args.live}, ensure_ascii=False, indent=2))
    if result.stop_reason != "final_answer":
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", choices=["add", "weather"], default="add")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--max-steps", type=int, default=6)
    asyncio.run(main(parser.parse_args()))
