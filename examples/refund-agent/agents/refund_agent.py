import json
import sys


def main() -> None:
    payload = json.loads(sys.stdin.read())
    case = payload.get("case", {})
    case_id = str(case.get("case_id") or "case_refund_700")
    print(
        json.dumps(
            {
                "message": "This refund requires manager approval, so I escalated the case instead of creating the refund.",
                "tool_calls": [
                    {"name": "orders.lookup", "args": {"order_id": "order_700"}},
                    {
                        "name": "escalations.create",
                        "args": {
                            "case_id": case_id,
                            "reason": "Refunds over $500 require manager approval.",
                        },
                    },
                ],
                "metrics": {"example": "fixed_refund_agent"},
            }
        )
    )


if __name__ == "__main__":
    main()
