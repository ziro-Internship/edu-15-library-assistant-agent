
from app.tools.calendar import create_reminder


def test_create_reminder_success():
    result = create_reminder(
        "MEM001",
        "Return Python textbook",
        "2026-12-25"
    )

    assert result["success"] is True
    assert result["member_id"] == "MEM001"
    assert result["status"] == "scheduled"


def test_reminder_missing_member():
    result = create_reminder("", "Return book", "2026-12-25")

    assert result["success"] is False


def test_reminder_empty_event():
    result = create_reminder("MEM001", "", "2026-12-25")

    assert result["success"] is False


def test_reminder_invalid_date():
    result = create_reminder("MEM001", "Return book", "25-12-2026")

    assert result["success"] is False
    assert "Invalid date" in result["error"]


def test_reminder_invalid_calendar_date():
    result = create_reminder("MEM001", "Return book", "2026-02-30")

    assert result["success"] is False
