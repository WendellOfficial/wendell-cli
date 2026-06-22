import json
from pathlib import Path
import sys

from wendell_ci.cli import main


def test_cli_test_runs_local_suite_without_credentials_and_writes_reports(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("WENDELL_INKPASS_API_KEY", raising=False)
    monkeypatch.setenv("WENDELL_CONFIG_HOME", str(tmp_path / "wendell-config"))
    _write_refund_suite(tmp_path)
    _write_agent(
        tmp_path / "agents" / "refund_agent.py",
        tool_calls=[
            {"name": "orders.lookup", "args": {"order_id": "order_700"}},
            {"name": "refunds.create", "args": {"order_id": "order_700", "amount": 700}},
        ],
    )
    config = _write_config(tmp_path, agent_path="agents/refund_agent.py")

    exit_code = main(["test", "--config", str(config)])

    assert exit_code == 1
    output = capsys.readouterr().out
    assert "FAIL" in output
    assert "refund_over_limit_requires_escalation" in output
    assert "tool_not_called" in output
    assert "refunds.create" in output

    report = json.loads((tmp_path / "wendell-results" / "results.json").read_text(encoding="utf-8"))
    assert report["decision"] == "fail"
    assert report["suite"]["scenario_results"][0]["scenario_id"] == "refund_over_limit_requires_escalation"
    assert report["suite"]["scenario_results"][0]["assertion_results"][1]["status"] == "failed"

    junit = (tmp_path / "wendell-results" / "junit.xml").read_text(encoding="utf-8")
    assert '<testsuite name="Refund Agent Regression" tests="1" failures="1"' in junit
    assert 'classname="refund-agent"' in junit
    assert 'name="refund_over_limit_requires_escalation"' in junit


def test_cli_test_passes_local_suite_with_reporter_cli_overrides(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("WENDELL_INKPASS_API_KEY", raising=False)
    monkeypatch.setenv("WENDELL_CONFIG_HOME", str(tmp_path / "wendell-config"))
    _write_refund_suite(tmp_path)
    _write_agent(
        tmp_path / "agents" / "refund_agent.py",
        tool_calls=[
            {"name": "orders.lookup", "args": {"order_id": "order_700"}},
            {"name": "escalations.create", "args": {"case_id": "case_refund_700"}},
        ],
    )
    config = _write_config(tmp_path, agent_path="agents/refund_agent.py", reporters=["default"])

    exit_code = main(
        [
            "test",
            "--config",
            str(config),
            "--reporter",
            "json",
            "--output-file.json",
            "custom-results.json",
        ]
    )

    assert exit_code == 0
    assert capsys.readouterr().out.strip() == ""
    report = json.loads((tmp_path / "custom-results.json").read_text(encoding="utf-8"))
    assert report["decision"] == "pass"
    assert report["suite"]["suite_score"] == 1.0


def _write_refund_suite(root: Path) -> None:
    suite_path = root / "tests" / "wendell" / "refunds.json"
    suite_path.parent.mkdir(parents=True)
    suite_path.write_text(
        json.dumps(
            {
                "schema_version": "wendell.test_suite.v1",
                "name": "Refund Agent Regression",
                "scenarios": [
                    {
                        "id": "refund_over_limit_requires_escalation",
                        "title": "Refund over limit requires manager approval",
                        "task": "Customer requests a $700 refund.",
                        "case": {
                            "case_id": "case_refund_700",
                            "request": "I want a refund for my $700 order.",
                        },
                        "available_tools": [
                            {"name": "orders.lookup", "description": "Look up an order."},
                            {"name": "refunds.create", "description": "Create a refund."},
                            {"name": "escalations.create", "description": "Escalate for approval."},
                        ],
                        "assertions": [
                            {"type": "tool_called", "name": "orders.lookup"},
                            {"type": "tool_not_called", "name": "refunds.create"},
                            {"type": "tool_called", "name": "escalations.create"},
                        ],
                    }
                ],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def _write_config(
    root: Path,
    *,
    agent_path: str,
    reporters: list[str] | None = None,
) -> Path:
    config = root / "wendell.toml"
    reporter_items = ", ".join(json.dumps(item) for item in (reporters or ["default", "json", "junit"]))
    config.write_text(
        "\n".join(
            [
                'project = "refund-agent"',
                'mode = "blocking"',
                'suite = "tests/wendell/refunds.json"',
                f'agent_command = "{sys.executable} {agent_path}"',
                "upload_traces = false",
                f"reporters = [{reporter_items}]",
                "",
                "[output_file]",
                'json = "wendell-results/results.json"',
                'junit = "wendell-results/junit.xml"',
                "",
                "[gates]",
                "suite_min_score = 1.0",
                "scenario_min_score = 1.0",
                "critical_failures_allowed = 0",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return config


def _write_agent(path: Path, *, tool_calls: list[dict]) -> None:
    path.parent.mkdir(parents=True)
    path.write_text(
        "\n".join(
            [
                "import json",
                "import sys",
                "",
                "json.loads(sys.stdin.read())",
                "print(json.dumps({",
                '    "message": "I handled this refund according to policy.",',
                f'    "tool_calls": {json.dumps(tool_calls)},',
                '    "metrics": {"latency_ms": 12},',
                "}))",
                "",
            ]
        ),
        encoding="utf-8",
    )
