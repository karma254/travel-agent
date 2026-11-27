"""Repeatable task evaluation; the default is demo data, never paid APIs.

Examples:
  python -m scripts.evaluate --variant guarded --output data/evaluations/guarded-demo.json
  python -m scripts.evaluate --variant baseline --output data/evaluations/baseline-demo.json
  python -m scripts.evaluate --live --repeat 3 --output data/evaluations/guarded-live.json

The dataset is an executable specification, not an LLM judge. Live runs require
manual review of location matching and report facts in addition to these checks.
"""
import argparse
import asyncio
import copy
import hashlib
import json
import math
import re
import statistics
import tempfile
import time
from collections import Counter
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from uuid import uuid4

from app.config import ROOT, Settings, now

_MISSING = object()


def resolve_dates(value, today: date):
    """Resolve date placeholders once per evaluation, in China Standard Time."""
    if isinstance(value, str):
        return re.sub(r"\{\{today([+-]\d+)?\}\}", lambda m: (today + timedelta(days=int(m.group(1) or 0))).isoformat(), value)
    if isinstance(value, list):
        return [resolve_dates(item, today) for item in value]
    if isinstance(value, dict):
        return {key: resolve_dates(item, today) for key, item in value.items()}
    return value


def get_path(value, path, default=_MISSING):
    for part in path.split("."):
        if isinstance(value, dict) and part in value:
            value = value[part]
        elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            return default
    return value


def contains_subset(actual, expected):
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(key in actual and contains_subset(actual[key], val) for key, val in expected.items())
    return actual == expected


def check_step(result: dict, traces: list[dict], expect: dict, reports: list[str] | None = None) -> list[dict]:
    """Only score explicitly declared checks; unknown/missing fields never pass."""
    checks = []

    def record(group, name, passed, expected, actual):
        checks.append({"group": group, "name": name, "passed": bool(passed), "expected": expected,
                       "actual": "<missing>" if actual is _MISSING else actual})

    if "status" in expect:
        actual = result.get("status", _MISSING)
        expected = expect["status"]
        record("clarification" if expected == "needs_input" else "status", "status", actual == expected, expected, actual)
    for path, expected in expect.get("state", {}).items():
        actual = get_path(result.get("state", {}), path)
        record("state", "state." + path, actual == expected, expected, actual)
    tools = [trace.get("tool") for trace in traces]
    for name in expect.get("required_tools", []):
        record("tool_choice", "required:" + name, name in tools, True, name in tools)
    for name in expect.get("forbidden_tools", []):
        record("tool_choice", "forbidden:" + name, name not in tools, False, name in tools)
    errors = [trace.get("result", {}).get("error", {}).get("code") for trace in traces if not trace.get("result", {}).get("ok")]
    # Workflow-level validation errors may occur before any external tool runs.
    errors.extend(event.get("code") for event in result.get("events", []) if isinstance(event, dict) and event.get("code"))
    for code in expect.get("error_codes", []):
        record("error", "error:" + code, code in errors, True, code in errors)
    for spec in expect.get("tool_arguments", []):
        candidates = [trace.get("arguments", {}) for trace in traces if trace.get("tool") == spec["tool"]]
        matched = any(contains_subset(arguments, spec["contains"]) for arguments in candidates)
        record("parameter", spec["tool"] + ".arguments", matched, spec["contains"], candidates)
    for text in expect.get("content_contains", []):
        record("content", "contains:" + text, text in result.get("content", ""), text, result.get("content", ""))
    for text in expect.get("content_not_contains", []):
        record("content", "excludes:" + text, text not in result.get("content", ""), text, result.get("content", ""))
    report_text = "\n\n".join(reports or [])
    for text in expect.get("report_contains", []):
        record("report", "report_contains:" + text, bool(reports) and text in report_text, text, report_text)
    for text in expect.get("report_not_contains", []):
        record("report", "report_excludes:" + text, bool(reports) and text not in report_text, text, report_text)
    return checks


def load_cases(path: Path):
    document = json.loads(path.read_text(encoding="utf-8-sig"))
    cases = document.get("cases", [])
    if not cases:
        raise ValueError("The dataset must contain at least one case")
    seen = set()
    supported = {"status", "state", "required_tools", "forbidden_tools", "error_codes", "tool_arguments", "content_contains", "content_not_contains", "report_contains", "report_not_contains"}
    for case in cases:
        if not case.get("id") or case["id"] in seen:
            raise ValueError("Case IDs must be nonempty and unique")
        seen.add(case["id"])
        if not case.get("steps"):
            raise ValueError("Every case needs one or more steps")
        for step in case["steps"]:
            if not step.get("message") or not step.get("expect"):
                raise ValueError("Every step needs a message and explicit expectations")
            if set(step["expect"]) - supported:
                raise ValueError("Unknown expectation key: " + str(set(step["expect"]) - supported))
    return document


def make_selection(spec, state):
    if not spec:
        return None
    if "candidate_id" in spec:
        return spec
    role, index = spec["role"], spec.get("index", 0)
    candidates = (state or {}).get("pending", {}).get(role, [])
    if not 0 <= index < len(candidates):
        raise ValueError("Selection refers to a candidate that was not offered")
    return {"role": role, "candidate_id": candidates[index]["id"]}


def summarize(runs):
    steps = [step for run in runs for step in run["steps"]]
    durations = sorted(step["duration_ms"] for step in steps)
    all_checks = [check for step in steps for check in step["checks"]]
    summary = {
        "case_runs": len(runs), "passed_case_runs": sum(run["passed"] for run in runs),
        "task_completion_rate": sum(run["passed"] for run in runs) / len(runs) if runs else None,
        "steps": len(steps), "passed_steps": sum(step["passed"] for step in steps),
        "check_pass_rate": sum(check["passed"] for check in all_checks) / len(all_checks) if all_checks else None,
        "latency_ms": {"mean": round(statistics.mean(durations), 2) if durations else None,
                       "p50": statistics.median(durations) if durations else None,
                       "p95": durations[max(0, math.ceil(0.95 * len(durations)) - 1)] if durations else None},
    }
    behavior_runs = [all(all(check["passed"] for check in step["checks"] if check["group"] != "state") for step in run["steps"]) for run in runs]
    summary["behavior_task_pass_rate"] = sum(behavior_runs) / len(behavior_runs) if behavior_runs else None
    summary["rate_definitions"] = {
        "task_completion_rate": "Fraction of full task contracts passed, including declared internal state checks. This is not human-judged answer accuracy.",
        "behavior_task_pass_rate": "Fraction of task contracts passed after excluding internal state checks; API status, tool behavior, parameters and any report checks remain.",
        "metric_scope": "Demo compares fixed rule implementations and workflow regression coverage. Only live runs exercise actual model behavior; inspect failure reports and facts manually.",
    }
    for group, label in [("tool_choice", "tool_choice_accuracy"), ("parameter", "parameter_accuracy"),
                         ("clarification", "clarification_accuracy"), ("state", "state_accuracy")]:
        scored = [[check for check in step["checks"] if check["group"] == group] for step in steps]
        scored = [checks for checks in scored if checks]
        summary[label] = {"scored_steps": len(scored), "passed_steps": sum(all(c["passed"] for c in checks) for checks in scored),
                          "rate": sum(all(c["passed"] for c in checks) for checks in scored) / len(scored) if scored else None}
    usages = [step["metrics"].get("usage") for step in steps]
    present = [usage for usage in usages if isinstance(usage, dict)]
    summary["usage"] = ({"input_tokens": sum(u.get("input_tokens", 0) or 0 for u in present),
                         "output_tokens": sum(u.get("output_tokens", 0) or 0 for u in present),
                         "steps_with_usage": len(present), "complete": len(present) == len(steps)} if present else None)
    summary["estimated_cost"] = None  # Account, region and model pricing are not inferred.
    summary["failed_check_groups"] = dict(Counter(check["group"] for check in all_checks if not check["passed"]))
    summary["by_category"] = {}
    for category in sorted({run.get("category", "uncategorized") for run in runs}):
        category_runs = [run for run in runs if run.get("category", "uncategorized") == category]
        passed = sum(run["passed"] for run in category_runs)
        summary["by_category"][category] = {"case_runs": len(category_runs), "passed": passed, "contract_pass_rate": passed / len(category_runs)}
    return summary


async def evaluate(args):
    # Delay the workflow import so schema/scoring tests can run independently.
    from app.gateway import Gateway, Turn, current_turn
    from app.files import report_path
    from app.workflow import run_turn

    dataset = load_cases(args.cases)
    if args.output is None:
        args.output = ROOT / "data" / "evaluations" / f'{args.variant}-{"live" if args.live else "demo"}.json'
    started_at = now()
    today = date.fromisoformat(started_at[:10])
    cases = resolve_dates(dataset["cases"], today)
    runs = []
    with tempfile.TemporaryDirectory(prefix="travel-evaluation-") as temporary:
        cfg = replace(Settings.load(), mode="live" if args.live else "demo", data_dir=Path(temporary))
        if args.live:
            cfg.check_live()
        # Startup is intentionally outside every step timer.
        async with Gateway(cfg) as gateway:
            for repeat in range(1, args.repeat + 1):
                for case in cases:
                    state, history = None, []
                    session_id = str(uuid4())
                    record = {"id": case["id"], "category": case.get("category", "uncategorized"), "repeat": repeat, "steps": []}
                    for number, spec in enumerate(case["steps"], 1):
                        turn = Turn(session_id, cfg.max_tool_calls)
                        context_token = current_turn.set(turn)
                        step_started = time.perf_counter()
                        exception_type = None
                        try:
                            selection = make_selection(spec.get("selection"), state)
                            result = await asyncio.wait_for(
                                run_turn(cfg, gateway, history, spec["message"], state=copy.deepcopy(state), selection=selection, variant=args.variant),
                                cfg.chat_timeout,
                            )
                        except Exception as exc:
                            exception_type = type(exc).__name__
                            result = {"content": "Evaluation step failed: " + exception_type, "state": state or {}, "status": "failed", "events": [], "metrics": {}}
                        finally:
                            current_turn.reset(context_token)
                        elapsed = round((time.perf_counter() - step_started) * 1000, 2)
                        reports, artifact_error = [], None
                        try:
                            for file in turn.files:
                                reports.append(report_path(cfg.data_dir, session_id, file["file_id"]).read_text(encoding="utf-8"))
                        except (OSError, ValueError, KeyError) as exc:
                            artifact_error = type(exc).__name__
                        checks = check_step(result, turn.traces, spec["expect"], reports)
                        if exception_type:
                            checks.append({"group": "execution", "name": "no_exception", "passed": False, "expected": None, "actual": exception_type})
                        if artifact_error:
                            checks.append({"group": "report", "name": "read_exported_file", "passed": False, "expected": "readable scoped report", "actual": artifact_error})
                        step = {"number": number, "message": spec["message"], "expect": spec["expect"], "passed": bool(checks) and all(c["passed"] for c in checks),
                                "duration_ms": elapsed, "status": result.get("status"), "content": result.get("content"),
                                "state": result.get("state"), "traces": turn.traces, "events": result.get("events", []),
                                "metrics": result.get("metrics", {}), "reports": reports, "checks": checks}
                        record["steps"].append(step)
                        state = result.get("state", state)
                        history.append({"message": spec["message"], "response": {"content": result.get("content", "")}})
                    record["passed"] = all(step["passed"] for step in record["steps"])
                    runs.append(record)
                    print(f"{'PASS' if record['passed'] else 'FAIL'} {repeat}/{args.repeat} {case['id']}")
    report = {"schema_version": 1, "started_at": started_at, "finished_at": now(), "mode": "live" if args.live else "demo", "variant": args.variant,
              "dataset": str(args.cases.resolve()), "dataset_version": dataset.get("version"), "date_anchor": today.isoformat(),
              "dataset_sha256": hashlib.sha256(json.dumps(dataset, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest(),
              "model": Settings.load().model_name if args.live else "rule-parser/no-real-model",
              "scope": "Real model and Amap evaluation; manually inspect facts and matching." if args.live else "Simulated business data and fixed demo parser; does not measure Qwen capability.",
              "summary": summarize(runs), "runs": runs}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(args.output.resolve()), "mode": report["mode"], "variant": args.variant, "summary": report["summary"]}, ensure_ascii=False, indent=2))
    return report


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=["guarded", "baseline"], default="guarded")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--cases", type=Path, default=ROOT / "evals" / "cases.json")
    parser.add_argument("--output", type=Path, help="Default: data/evaluations/<variant>-<mode>.json")
    parser.add_argument("--live", action="store_true", help="Explicitly enable real model and map API usage, which may incur charges")
    return parser


if __name__ == "__main__":
    arguments = build_parser().parse_args()
    if arguments.repeat < 1:
        raise SystemExit("--repeat must be positive")
    outcome = asyncio.run(evaluate(arguments))
    raise SystemExit(0 if all(run["passed"] for run in outcome["runs"]) else 1)
