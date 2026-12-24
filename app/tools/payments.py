
"""Payment tools for the Library Assistant Agent."""

import math
from datetime import datetime, timezone


def process_payment(member_id: str, amount: float) -> dict:
    """Simulate processing a library fine payment."""

    if not isinstance(member_id, str) or not member_id.strip():
        return {
            "success": False,
            "error": "Member ID is required.",
        }

    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        return {
            "success": False,
            "error": "Payment amount must be a finite number greater than zero.",
        }

    try:
        finite_amount = math.isfinite(amount)
    except OverflowError:
        finite_amount = False

    if not finite_amount or amount <= 0:
        return {
            "success": False,
            "error": "Payment amount must be a finite number greater than zero.",
        }

    rounded_amount = round(amount, 2)

    if rounded_amount <= 0:
        return {
            "success": False,
            "error": "Payment amount must be at least 0.01.",
        }

    member_id = member_id.strip()

    timestamp = datetime.now(timezone.utc)

    return {
        "success": True,
        "member_id": member_id,
        "amount": rounded_amount,
        "currency": "INR",
        "status": "paid",
        "transaction_id": (
            f"TXN-{member_id}-"
            f"{timestamp.strftime('%Y%m%d%H%M%S%f')}"
        ),
        "timestamp": timestamp.isoformat(),
    }