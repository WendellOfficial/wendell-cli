const chunks = [];

for await (const chunk of process.stdin) {
  chunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk));
}

const input = JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}");
const caseId = String(input.case?.case_id ?? "case_refund_700");

process.stdout.write(
  `${JSON.stringify({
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
    metrics: { example: "node_refund_agent" },
  })}\n`,
);
