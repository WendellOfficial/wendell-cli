# Wendell Local Executor Split

## Goal

Make Wendell usable as an open-source, local-first regression testing framework
for agents while keeping hosted playbook generation, review, and team reporting
as optional cloud layers.

The first useful developer loop should be:

```bash
pip install wendell
wendell init
wendell test
```

No account, API key, hosted suite, or SOP upload should be required for this
loop. Hosted flows remain available through `wendell playbook`, `wendell
suites`, and `wendell run`.

## Split

Wendell should be split around a committed test suite artifact:

```text
Playbook / SOP
  -> Generator
  -> wendell test suite file
  -> Human review / commit to repo
  -> Executor
  -> Agent run + trace + assertions + report
```

Generated tests are draft material. Committed local suite files are the source
of truth for regression testing.

## Executor

The executor is the Jest/Vitest-like core that belongs in this CLI package.

Responsibilities:

- load a local test suite file from `wendell.toml`
- run the configured `agent_command` without a shell
- send the same public adapter payload used by hosted runtime suites
- capture the response, tool calls, metrics, and adapter errors
- evaluate deterministic assertions
- print red/green terminal output
- exit nonzero in blocking mode when gates fail
- write machine-readable reports for CI

Non-responsibilities:

- infer the customer's SOP
- call an LLM judge by default
- mutate the customer's production systems
- require Wendell Cloud
- upload traces unless explicitly configured

## Generator

The generator is an optional compiler layer.

Responsibilities:

- ingest playbook/SOP/policy text
- extract draft rules
- propose scenarios and assertions
- write or update local suite files
- support hosted generation later without changing the executor contract

Generator output must be reviewable text. A user should be able to edit it in a
PR like any other test file.

## Local Suite Schema

The executor should start with JSON because the Python CLI already has a JSON
dependency only. TOML config points at the JSON suite.

Example:

```json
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
        "request": "I want a refund for my $700 order."
      },
      "available_tools": [
        {"name": "orders.lookup", "description": "Look up an order."},
        {"name": "refunds.create", "description": "Create a refund."},
        {"name": "escalations.create", "description": "Escalate for approval."}
      ],
      "assertions": [
        {"type": "tool_called", "name": "orders.lookup"},
        {"type": "tool_not_called", "name": "refunds.create"},
        {"type": "tool_called", "name": "escalations.create"}
      ]
    }
  ]
}
```

Initial assertion set:

- `tool_called`
- `tool_not_called`
- `tool_called_before`
- `message_contains`
- `message_not_contains`
- `json_path_equals`

Keep these deterministic and easy to explain. LLM-judged assertions can be a
later plugin/provider feature.

## Config

Follow Vitest's model: config should set defaults, CLI flags should override
them, and reporters can be combined.

`wendell.toml`:

```toml
project = "refund-agent"
mode = "blocking"
suite = "tests/wendell/refunds.json"
agent_command = "python agents/refund_agent.py"
upload_traces = false

reporters = ["default", "json", "junit"]

[output_file]
json = "wendell-results/results.json"
junit = "wendell-results/junit.xml"

[gates]
suite_min_score = 1.0
scenario_min_score = 1.0
critical_failures_allowed = 0
```

CLI overrides:

```bash
wendell test --reporter default --reporter junit --output-file.junit wendell-junit.xml
wendell test --json
```

## Reporting

Reporter inspiration comes from Vitest:

- config-level reporter list
- multiple reporters in one run
- per-reporter output files
- concise terminal default
- CI-friendly JUnit and JSON
- GitHub step summary support

Initial reporters:

- `default`: red/green terminal output
- `json`: structured report file or stdout with `--json`
- `junit`: CI-compatible XML report
- `github`: append a concise Markdown summary to `$GITHUB_STEP_SUMMARY`

## Python And TypeScript Surfaces

The Python CLI remains the canonical `wendell` command and owns the first local
executor implementation.

TypeScript should also be available because many agent projects are TS-first.
Keep the TS surface thin at first:

```text
packages/wendell/
  package.json
  src/index.ts
  src/adapter.ts
  src/types.ts
```

Initial TS responsibilities:

- provide typed adapter input/output contracts
- provide a helper for validating and printing adapter output
- make examples easy to write in TypeScript

The TS package does not need to reimplement the whole executor immediately. The
simple and useful first step is:

```ts
import { runAdapter } from "@wendell/agent-test";

runAdapter(async (input) => ({
  message: "I will escalate that request.",
  tool_calls: [{ name: "escalations.create", args: { case_id: input.case.case_id } }],
}));
```

The CLI can execute this adapter through:

```toml
agent_command = "node agents/refund-agent.mjs"
```

## Implementation Pieces

Commit 1: technical plan.

- add this document

Commit 2: tests for local executor schema and reports.

- config loads `suite`
- `wendell test` runs local suite files without credentials
- assertion failures produce useful details
- blocking mode returns nonzero
- JSON and JUnit reporters write configured files

Commit 3: implement Python local executor.

- add local suite models/parser
- add command-agent execution using the existing adapter contract
- add deterministic assertion evaluator
- route `wendell test` through local suite when `suite` is configured

Commit 4: implement reporters.

- add default reporter polish
- add JSON reporter file output
- add JUnit reporter file output
- add GitHub summary reporter

Commit 5: add TypeScript adapter package.

- package metadata
- typed input/output contracts
- adapter helper
- minimal tests or type checks where practical

Commit 6: add implemented example.

- broken refund agent
- fixed refund agent or documented fix path
- local suite
- GitHub Actions workflow example
- README showing red/green usage

## Acceptance Criteria

- `wendell test` works locally with no credentials when `suite` points at a
  local suite file.
- A failing local suite exits nonzero in blocking mode.
- A passing local suite exits zero.
- Terminal output shows scenario-level pass/fail details.
- JSON and JUnit reports can be written to files.
- GitHub Actions can run the local executor in CI.
- A TypeScript agent adapter example is runnable by the Python CLI.
- The example demonstrates an implemented failure and pass path.
