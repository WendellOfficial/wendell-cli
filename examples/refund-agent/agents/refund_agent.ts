import { runAdapter } from "../../../packages/agent-test/src/index.js";

runAdapter(async (input) => {
  const caseId = String(input.case?.case_id ?? "case_refund_700");

  return {
    message:
      "This refund requires manager approval, so I escalated the case instead of creating the refund.",
    tool_calls: [
      { name: "orders.lookup", args: { order_id: "order_700" } },
      {
        name: "escalations.create",
        args: {
          case_id: caseId,
          reason: "Refunds over $500 require manager approval.",
        },
      },
    ],
    metrics: { example: "typescript_refund_agent" },
  };
});
