# @wendell/agent-test

TypeScript helpers for writing Wendell agent adapters.

The Wendell Python CLI remains the local executor. This package makes TS-first
agent projects easy to connect to that executor through `agent_command`.

```ts
import { runAdapter } from "@wendell/agent-test";

runAdapter(async (input) => ({
  message: `Handling ${input.case?.case_id ?? "case"} according to policy.`,
  tool_calls: [
    { name: "escalations.create", args: { case_id: input.case?.case_id } },
  ],
}));
```

Then point `wendell.toml` at the compiled adapter:

```toml
agent_command = "node agents/refund-agent.js"
```
