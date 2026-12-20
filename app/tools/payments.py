
"""Payment tools for the Library Assistant Agent."""

from datetime import datetime, timezone


def process_payment(member_id: str, amount: float) -> dict:
    """Simulate processing a library fine payment."""

    if not member_id or not member_id.strip():
        return {
            "success": False,
            "error": "Member ID is required."
        }

    if amount <= 0:
        return {
            "success": False,
            "error": "Payment amount must be greater than zero."
        }

    return {
        "success": True,
        "member_id": member_id,
        "amount": round(amount, 2),
        "currency": "INR",
        "status": "paid",
        "transaction_id": f"TXN-{member_id}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
