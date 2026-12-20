
"""Calendar tools for the Library Assistant Agent."""

from datetime import datetime, timezone


def create_reminder(
    member_id: str,
    event: str,
    due_date: str
) -> dict:
    """Simulate creating a library reminder."""

    if not member_id or not member_id.strip():
        return {
            "success": False,
            "error": "Member ID is required."
        }

    if not event or not event.strip():
        return {
            "success": False,
            "error": "Event description is required."
        }

    try:
        parsed_date = datetime.strptime(due_date, "%Y-%m-%d")
    except (ValueError, TypeError):
        return {
            "success": False,
            "error": "Invalid date. Use YYYY-MM-DD format."
        }

    return {
        "success": True,
        "member_id": member_id,
        "event": event,
        "due_date": parsed_date.strftime("%Y-%m-%d"),
        "status": "scheduled",
        "created_at": datetime.now(timezone.utc).isoformat()
    }
