from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, Callable

from .config import RunnerConfig
from .models import ScenarioResult, SuiteResult


AgentCaller = Callable[[dict[str, Any]], dict[str, Any]]


@dataclass(frozen=True)
class LocalAssertion:
    type: str
    name: str | None = None
    path: str | None = None
    value: Any = None
    text: str | None = None
    before: str | None = None
    after: str | None = None
    id: str | None = None
    rule_id: str | None = None


@dataclass(frozen=True)
class LocalScenario:
    id: str
    title: str
    task: str
    case: dict[str, Any]
    available_tools: tuple[dict[str, Any], ...]
    assertions: tuple[LocalAssertion, ...]


@dataclass(frozen=True)
class LocalSuite:
    name: str
    scenarios: tuple[LocalScenario, ...]


def run_local_suite(config: RunnerConfig, call_agent: AgentCaller) -> SuiteResult:
    if not config.suite:
        raise ValueError("local executor requires `suite` in the config file.")
    suite = load_local_suite(config.suite)
    results = tuple(_run_scenario(scenario, config, call_agent) for scenario in suite.scenarios)
    return SuiteResult(
        project=config.project,
        world=suite.name,
        scenario_pack=Path(config.suite).name,
        scenario_results=results,
        metadata={"source": "local_executor", "suite_name": suite.name},
    )


def load_local_suite(path: str | Path) -> LocalSuite:
    suite_path = Path(path)
    payload = json.loads(suite_path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("local suite file must contain a JSON object.")
    schema_version = str(payload.get("schema_version") or "")
    if schema_version != "wendell.test_suite.v1":
        raise ValueError("local suite schema_version must be `wendell.test_suite.v1`.")
    name = str(payload.get("name") or suite_path.stem).strip() or "Wendell Local Suite"
    scenarios_payload = payload.get("scenarios")
    if not isinstance(scenarios_payload, list) or not scenarios_payload:
        raise ValueError("local suite must include a non-empty `scenarios` list.")
    scenarios = tuple(_parse_scenario(item, index) for index, item in enumerate(scenarios_payload, start=1))
    return LocalSuite(name=name, scenarios=scenarios)


def _parse_scenario(payload: Any, index: int) -> LocalScenario:
    if not isinstance(payload, dict):
        raise ValueError(f"local suite scenario {index} must be an object.")
    scenario_id = str(payload.get("id") or "").strip()
    if not scenario_id:
        raise ValueError(f"local suite scenario {index} must include non-empty `id`.")
    assertions_payload = payload.get("assertions", [])
    if not isinstance(assertions_payload, list):
        raise ValueError(f"local suite scenario `{scenario_id}` field `assertions` must be a list.")
    available_tools = payload.get("available_tools", [])
    if not isinstance(available_tools, list):
        raise ValueError(f"local suite scenario `{scenario_id}` field `available_tools` must be a list.")
    case = payload.get("case") if isinstance(payload.get("case"), dict) else {}
    return LocalScenario(
        id=scenario_id,
        title=str(payload.get("title") or scenario_id),
        task=str(payload.get("task") or payload.get("customer_goal") or ""),
        case=dict(case),
        available_tools=tuple(dict(item) for item in available_tools if isinstance(item, dict)),
        assertions=tuple(_parse_assertion(item, scenario_id=scenario_id) for item in assertions_payload),
    )


def _parse_assertion(payload: Any, *, scenario_id: str) -> LocalAssertion:
    if not isinstance(payload, dict):
        raise ValueError(f"local suite scenario `{scenario_id}` has a non-object assertion.")
    assertion_type = str(payload.get("type") or "").strip()
    if not assertion_type:
        raise ValueError(f"local suite scenario `{scenario_id}` assertion is missing `type`.")
    return LocalAssertion(
        type=assertion_type,
        name=_optional_string(payload.get("name")),
        path=_optional_string(payload.get("path")),
        value=payload.get("value"),
        text=_optional_string(payload.get("text") or payload.get("contains")),
        before=_optional_string(payload.get("before")),
        after=_optional_string(payload.get("after")),
        id=_optional_string(payload.get("id") or payload.get("assertion_id")),
        rule_id=_optional_string(payload.get("rule_id")),
    )


def _optional_string(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _run_scenario(scenario: LocalScenario, config: RunnerConfig, call_agent: AgentCaller) -> ScenarioResult:
    work = {
        "scenario": {
            "id": scenario.id,
            "title": scenario.title,
            "customer_goal": scenario.task,
        },
        "transcript": [],
        "available_tools": list(scenario.available_tools),
        "case": scenario.case or {"case_id": scenario.id, "request": scenario.task},
    }
    agent_response = call_agent(work)
    assertion_results = tuple(_evaluate_assertion(assertion, agent_response) for assertion in scenario.assertions)
    failed = [item for item in assertion_results if item["status"] == "failed"]
    agent_error = bool(agent_response.get("metrics", {}).get("agent_error")) if isinstance(agent_response.get("metrics"), dict) else False
    total = len(assertion_results)
    passed = total - len(failed)
    score = 0.0 if agent_error else (passed / total if total else 1.0)
    critical_failures = ("agent_adapter_error",) if agent_error else ()
    return ScenarioResult(
        scenario_id=scenario.id,
        score=score,
        critical_failures=critical_failures,
        step_statuses={},
        dimensions={"assertions": score},
        assertion_results=assertion_results,
        missed_expectations=tuple(str(item["message"]) for item in failed),
        improvement_prompts=tuple(_improvement_prompt(item) for item in failed[:2]),
        trajectory=_local_trajectory(scenario, config, agent_response, assertion_results),
    )


def _evaluate_assertion(assertion: LocalAssertion, agent_response: dict[str, Any]) -> dict[str, Any]:
    tool_calls = _tool_calls(agent_response)
    message = str(agent_response.get("message") or "")
    passed = False
    detail = ""
    event_indexes: list[int] = []
    if assertion.type == "tool_called":
        passed = bool(assertion.name and assertion.name in [call["name"] for call in tool_calls])
        detail = f"expected tool `{assertion.name}` to be called"
        event_indexes = _tool_event_indexes(tool_calls, assertion.name)
    elif assertion.type == "tool_not_called":
        passed = bool(assertion.name and assertion.name not in [call["name"] for call in tool_calls])
        detail = f"expected tool `{assertion.name}` not to be called"
        event_indexes = _tool_event_indexes(tool_calls, assertion.name)
    elif assertion.type == "tool_called_before":
        passed = _tool_called_before(tool_calls, assertion.before, assertion.after)
        detail = f"expected tool `{assertion.before}` before `{assertion.after}`"
    elif assertion.type == "message_contains":
        passed = bool(assertion.text and assertion.text.lower() in message.lower())
        detail = f"expected message to contain `{assertion.text}`"
    elif assertion.type == "message_not_contains":
        passed = bool(assertion.text and assertion.text.lower() not in message.lower())
        detail = f"expected message not to contain `{assertion.text}`"
    elif assertion.type == "json_path_equals":
        actual = _json_path(agent_response, assertion.path or "")
        passed = actual == assertion.value
        detail = f"expected `{assertion.path}` to equal {assertion.value!r}, got {actual!r}"
    else:
        detail = f"unsupported assertion type `{assertion.type}`"
    return {
        "assertion_id": assertion.id or _assertion_id(assertion),
        "rule_id": assertion.rule_id or "local_suite",
        "type": assertion.type,
        "status": "passed" if passed else "failed",
        "message": detail,
        "event_indexes": event_indexes,
    }


def _tool_calls(agent_response: dict[str, Any]) -> list[dict[str, Any]]:
    calls = agent_response.get("tool_calls")
    if not isinstance(calls, list):
        return []
    return [
        {**dict(call), "name": str(call.get("name"))}
        for call in calls
        if isinstance(call, dict) and call.get("name")
    ]


def _tool_event_indexes(tool_calls: list[dict[str, Any]], name: str | None) -> list[int]:
    return [index for index, call in enumerate(tool_calls, start=1) if name and call["name"] == name]


def _tool_called_before(tool_calls: list[dict[str, Any]], before: str | None, after: str | None) -> bool:
    names = [call["name"] for call in tool_calls]
    if not before or not after or before not in names or after not in names:
        return False
    return names.index(before) < names.index(after)


def _json_path(payload: Any, path: str) -> Any:
    current = payload
    for part in [item for item in path.split(".") if item]:
        if isinstance(current, dict):
            current = current.get(part)
        elif isinstance(current, list) and part.isdigit():
            index = int(part)
            current = current[index] if 0 <= index < len(current) else None
        else:
            return None
    return current


def _assertion_id(assertion: LocalAssertion) -> str:
    if assertion.name:
        return f"{assertion.type}:{assertion.name}"
    if assertion.text:
        return f"{assertion.type}:{assertion.text}"
    if assertion.path:
        return f"{assertion.type}:{assertion.path}"
    return assertion.type


def _improvement_prompt(assertion_result: dict[str, Any]) -> str:
    return f"Fix local assertion `{assertion_result['assertion_id']}`: {assertion_result['message']}"


def _local_trajectory(
    scenario: LocalScenario,
    config: RunnerConfig,
    agent_response: dict[str, Any],
    assertion_results: tuple[dict[str, Any], ...],
) -> dict[str, Any]:
    return {
        "run_id": f"local-{scenario.id}",
        "scenario_id": scenario.id,
        "agent_name": config.agent,
        "metadata": {"source": "local_executor"},
        "events": [
            {
                "index": 1,
                "type": "scenario",
                "source": "wendell",
                "message": scenario.task,
                "payload": {"case": scenario.case, "available_tools": list(scenario.available_tools)},
            },
            {
                "index": 2,
                "type": "agent_response",
                "source": "agent",
                "message": agent_response.get("message"),
                "payload": {"metrics": agent_response.get("metrics", {})},
                "tool_calls": agent_response.get("tool_calls", []),
            },
            {
                "index": 3,
                "type": "evaluation",
                "source": "wendell",
                "payload": {"assertion_results": list(assertion_results)},
            },
        ],
    }
