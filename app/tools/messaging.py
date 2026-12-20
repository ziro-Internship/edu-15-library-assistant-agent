
"""Messaging tools for the Library Assistant Agent."""

from datetime import datetime, timezone


def send_message(member_id: str, message: str) -> dict:
    """Simulate sending a notification to a library member."""

    if not member_id or not member_id.strip():
        return {
            "success": False,
            "error": "Member ID is required."
        }

    if not message or not message.strip():
        return {
            "success": False,
            "error": "Message cannot be empty."
        }

    return {
        "success": True,
        "member_id": member_id,
        "message": message,
        "status": "sent",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
