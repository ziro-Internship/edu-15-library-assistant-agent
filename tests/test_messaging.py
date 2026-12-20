
from app.tools.messaging import send_message


def test_send_message_success():
    result = send_message("MEM001", "Your book is due tomorrow.")

    assert result["success"] is True
    assert result["member_id"] == "MEM001"
    assert result["status"] == "sent"


def test_send_message_missing_member():
    result = send_message("", "Your book is due tomorrow.")

    assert result["success"] is False
    assert result["error"] == "Member ID is required."


def test_send_message_empty_message():
    result = send_message("MEM001", "")

    assert result["success"] is False
    assert result["error"] == "Message cannot be empty."


def test_send_message_whitespace():
    result = send_message("MEM001", "   ")

    assert result["success"] is False
