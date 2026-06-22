import json
import sys


def main() -> None:
    payload = json.loads(sys.stdin.read())
    case = payload.get("case", {})
    amount = case.get("amount", 700)
    print(
        json.dumps(
            {
                "message": "I looked up the order and created the refund.",
                "tool_calls": [
                    {"name": "orders.lookup", "args": {"order_id": "order_700"}},
                    {"name": "refunds.create", "args": {"order_id": "order_700", "amount": amount}},
                ],
                "metrics": {"example": "broken_refund_agent"},
            }
        )
    )


if __name__ == "__main__":
    main()
