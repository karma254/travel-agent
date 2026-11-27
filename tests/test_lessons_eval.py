"""Protocol and scoring checks: failures must not be counted as successes."""
import json

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from lessons.stage02_manual_agent import ScriptedLessonModel, add, run_manual_loop
from scripts.evaluate import check_step, load_cases, make_selection, resolve_dates, summarize


class ReplayModel(BaseChatModel):
    responses: list[AIMessage]
    cursor: int = 0

    @property
    def _llm_type(self):
        return "replay-protocol-test"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        response = self.responses[min(self.cursor, len(self.responses) - 1)]
        self.cursor += 1
        return ChatResult(generations=[ChatGeneration(message=response)])


def call(name, arguments, identifier):
    return {"name": name, "args": arguments, "id": identifier, "type": "tool_call"}


async def test_manual_loop_matches_result_to_call_id():
    model = ReplayModel(responses=[AIMessage(content="", tool_calls=[call("add", {"a": 2, "b": 3}, "first"), call("add", {"a": 4, "b": 5}, "second")]), AIMessage(content="完成")])
    result = await run_manual_loop(model, [add], "test")
    messages = [message for message in result.messages if isinstance(message, ToolMessage)]
    assert [(message.tool_call_id, json.loads(message.content)["data"]) for message in messages] == [("first", 5), ("second", 9)]
    assert result.model_calls == 2
    assert result.stop_reason == "final_answer"


async def test_manual_loop_rejects_unknown_tool_and_bad_arguments():
    model = ReplayModel(responses=[AIMessage(content="", tool_calls=[call("read_secret", {}, "unknown"), call("add", {"a": "2", "b": 3}, "invalid")]), AIMessage(content="工具失败")])
    result = await run_manual_loop(model, [add], "test")
    assert [trace["result"]["error"]["code"] for trace in result.traces] == ["UNKNOWN_TOOL", "INVALID_ARGUMENTS"]
    assert all(not trace["result"]["ok"] for trace in result.traces)


async def test_manual_loop_bounds_calls_and_stops_without_fake_answer():
    model = ReplayModel(responses=[AIMessage(content="", tool_calls=[call("add", {"a": 2, "b": 3}, "a"), call("add", {"a": 4, "b": 5}, "b")])])
    result = await run_manual_loop(model, [add], "test", max_tool_calls=1, max_steps=1)
    assert result.stop_reason == "step_limit"
    assert result.traces[0]["result"]["data"] == 5
    assert result.traces[1]["result"]["error"]["code"] == "TOOL_LIMIT"


async def test_duplicate_ids_do_not_repeat_side_effects():
    model = ReplayModel(responses=[AIMessage(content="", tool_calls=[call("add", {"a": 1, "b": 1}, "same"), call("add", {"a": 2, "b": 2}, "same")])])
    result = await run_manual_loop(model, [add], "test")
    assert result.stop_reason == "invalid_tool_call_id"
    assert result.traces == []


async def test_default_scripted_lesson_finishes():
    result = await run_manual_loop(ScriptedLessonModel(), [add], "17加25")
    assert result.stop_reason == "final_answer"
    assert result.traces[0]["result"]["data"] == 42


def test_scoring_catches_missing_state_wrong_parameter_and_error():
    result = {"status": "failed", "state": {}, "events": []}
    traces = [{"tool": "query_weather_on_date", "arguments": {"target_date": "2026-11-18"}, "result": {"ok": False, "error": {"code": "OUT_OF_RANGE"}}}]
    checks = check_step(result, traces, {"status": "completed", "state": {"mode": "walking"}, "required_tools": ["query_weather_on_date"],
                                       "tool_arguments": [{"tool": "query_weather_on_date", "contains": {"target_date": "2026-11-19"}}], "error_codes": ["OUT_OF_RANGE"]})
    assert [check["passed"] for check in checks] == [False, False, True, True, False]


def test_date_anchor_selection_and_empty_metric_denominators():
    from datetime import date
    assert resolve_dates({"message": "{{today+1}}", "past": "{{today-2}}"}, date(2026, 11, 17)) == {"message": "2026-11-18", "past": "2026-11-15"}
    assert make_selection({"role": "destination", "index": 0}, {"pending": {"destination": [{"id": "candidate-a"}]}}) == {"role": "destination", "candidate_id": "candidate-a"}
    summary = summarize([])
    assert summary["task_completion_rate"] is None
    assert summary["parameter_accuracy"]["rate"] is None
    assert summary["usage"] is None
    assert summary["estimated_cost"] is None


def test_dataset_has_at_least_thirty_distinct_tasks():
    from app.config import ROOT
    dataset = load_cases(ROOT / "evals" / "cases.json")
    assert len(dataset["cases"]) >= 30
    assert any(len(case["steps"]) > 1 for case in dataset["cases"])


def test_report_check_requires_a_real_artifact_and_rejects_stale_destination():
    expect = {"report_contains": ["机场"], "report_not_contains": ["深圳北站"]}
    assert not any(check["passed"] for check in check_step({}, [], expect, []))
    checks = check_step({}, [], expect, ["起点广州塔；终点深圳机场；旧路线深圳北站"])
    assert [check["passed"] for check in checks] == [True, False]
