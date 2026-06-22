# Refund Agent Local Executor Example

This example demonstrates Wendell as a local regression test runner for an
agent that must follow a refund policy.

Run the failing agent:

```bash
wendell test --config examples/refund-agent/wendell.fail.toml
```

Run the fixed Python agent:

```bash
wendell test --config examples/refund-agent/wendell.toml
```

Run the Node/TypeScript-style adapter:

```bash
wendell test --config examples/refund-agent/wendell.node.toml
```

The failure is intentional: refunds over $500 require escalation, but the
broken agent calls `refunds.create` directly. The fixed agents call
`escalations.create` instead.
