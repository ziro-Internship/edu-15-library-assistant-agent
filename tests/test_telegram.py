
"""Tests for the Telegram channel adapter."""

import json

import app.channels.telegram as telegram


def make_update(text, chat_id=12345, user_id=67890, chat_type="private"):
    return {
        "message": {
            "chat": {"id": chat_id, "type": chat_type},
            "from": {"id": user_id},
            "text": text,
        }
    }


# ---------------------------------------------------------------------
# Telegram commands and message handling
# ---------------------------------------------------------------------


def test_start_command(monkeypatch):
    sent = []

    monkeypatch.setattr(
        telegram,
        "send_message",
        lambda client, chat_id, text: sent.append((chat_id, text)),
    )

    telegram.handle_update(None, make_update("/start"))

    assert len(sent) == 1
    assert "Welcome" in sent[0][1]


def test_help_command(monkeypatch):
    sent = []

    monkeypatch.setattr(
        telegram,
        "send_message",
        lambda client, chat_id, text: sent.append((chat_id, text)),
    )

    telegram.handle_update(None, make_update("/help"))

    assert len(sent) == 1
    assert "/approve" in sent[0][1]
    assert "/reject" in sent[0][1]


def test_normal_message_reaches_agent(monkeypatch):
    sent = []
    calls = []

    def fake_chat(graph, thread_id, message):
        calls.append((thread_id, message))
        return {"reply": "Here is your answer.", "pending_action": None}

    monkeypatch.setattr(telegram, "chat_with_agent", fake_chat)
    monkeypatch.setattr(
        telegram,
        "send_message",
        lambda client, chat_id, text: sent.append((chat_id, text)),
    )

    telegram.handle_update(None, make_update("Find a book"))

    assert calls == [("telegram:12345:67890", "Find a book")]
    assert sent == [(12345, "Here is your answer.")]


def test_pending_action_requests_approval(monkeypatch):
    sent = []

    monkeypatch.setattr(
        telegram,
        "chat_with_agent",
        lambda graph, thread_id, message: {
            "reply": "Please confirm this action.",
            "pending_action": {"actions": [{"name": "send_message"}]},
        },
    )
    monkeypatch.setattr(
        telegram,
        "send_message",
        lambda client, chat_id, text: sent.append(text),
    )

    telegram.handle_update(None, make_update("Send a reminder"))

    assert len(sent) == 1
    assert "approval required" in sent[0].lower()
    assert "send_message" in sent[0]
    assert "/approve" in sent[0]
    assert "/reject" in sent[0]


def test_approve_command(monkeypatch):
    sent = []
    calls = []

    def fake_approve(graph, thread_id, approve):
        calls.append((thread_id, approve))
        return {"reply": "Action completed.", "pending_action": None}

    monkeypatch.setattr(telegram, "approve_action", fake_approve)
    monkeypatch.setattr(
        telegram,
        "send_message",
        lambda client, chat_id, text: sent.append(text),
    )

    telegram.handle_update(None, make_update("/approve"))

    assert calls == [("telegram:12345:67890", True)]
    assert sent == ["Action completed."]


def test_reject_command(monkeypatch):
    sent = []
    calls = []

    def fake_approve(graph, thread_id, approve):
        calls.append((thread_id, approve))
        return {"reply": "Action rejected.", "pending_action": None}

    monkeypatch.setattr(telegram, "approve_action", fake_approve)
    monkeypatch.setattr(
        telegram,
        "send_message",
        lambda client, chat_id, text: sent.append(text),
    )

    telegram.handle_update(None, make_update("/reject"))

    assert calls == [("telegram:12345:67890", False)]
    assert sent == ["Action rejected."]


def test_group_message_is_rejected(monkeypatch):
    sent = []

    monkeypatch.setattr(
        telegram,
        "send_message",
        lambda client, chat_id, text: sent.append(text),
    )

    telegram.handle_update(
        None,
        make_update("Hello", chat_type="group"),
    )

    assert len(sent) == 1
    assert "privately" in sent[0].lower()


def test_non_text_message_is_rejected(monkeypatch):
    sent = []
    update = make_update("Hello")
    update["message"].pop("text")

    monkeypatch.setattr(
        telegram,
        "send_message",
        lambda client, chat_id, text: sent.append(text),
    )

    telegram.handle_update(None, update)

    assert len(sent) == 1
    assert "text message" in sent[0].lower()


def test_non_string_message_is_rejected(monkeypatch):
    sent = []
    update = make_update("Hello")
    update["message"]["text"] = 123

    monkeypatch.setattr(
        telegram,
        "send_message",
        lambda client, chat_id, text: sent.append(text),
    )

    telegram.handle_update(None, update)

    assert len(sent) == 1
    assert "text message" in sent[0].lower()


# ---------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------


def test_chat_handles_unexpected_error(monkeypatch):
    sent = []

    def raise_error(*args, **kwargs):
        raise RuntimeError("Internal test error")

    monkeypatch.setattr(telegram, "chat_with_agent", raise_error)
    monkeypatch.setattr(
        telegram,
        "send_message",
        lambda client, chat_id, text: sent.append(text),
    )

    telegram.handle_update(None, make_update("Find a book"))

    assert len(sent) == 1
    assert "try again" in sent[0].lower()
    assert "Internal test error" not in sent[0]


def test_approve_handles_unexpected_error(monkeypatch):
    sent = []

    def raise_error(*args, **kwargs):
        raise RuntimeError("Internal test error")

    monkeypatch.setattr(telegram, "approve_action", raise_error)
    monkeypatch.setattr(
        telegram,
        "send_message",
        lambda client, chat_id, text: sent.append(text),
    )

    telegram.handle_update(None, make_update("/approve"))

    assert len(sent) == 1
    assert "couldn't process the approval" in sent[0].lower()
    assert "Internal test error" not in sent[0]


def test_reject_handles_unexpected_error(monkeypatch):
    sent = []

    def raise_error(*args, **kwargs):
        raise RuntimeError("Internal test error")

    monkeypatch.setattr(telegram, "approve_action", raise_error)
    monkeypatch.setattr(
        telegram,
        "send_message",
        lambda client, chat_id, text: sent.append(text),
    )

    telegram.handle_update(None, make_update("/reject"))

    assert len(sent) == 1
    assert "couldn't process the rejection" in sent[0].lower()
    assert "Internal test error" not in sent[0]


# ---------------------------------------------------------------------
# Catalogue and loan formatting
# ---------------------------------------------------------------------


def test_formats_catalogue_results():
    books = [
        {
            "title": "Python Basics",
            "author": "John Smith",
            "subject": "Programming",
            "total_copies": 5,
            "available_copies": 3,
        }
    ]

    result = telegram.format_telegram_response(json.dumps(books))

    assert "Library Catalogue Results" in result
    assert "Python Basics" in result
    assert "John Smith" in result
    assert "3 of 5 copies" in result


def test_formats_member_loans():
    data = {
        "member_id": "STU001",
        "member_name": "Asha",
        "loans": [
            {
                "title": "Python Basics",
                "issue_date": "2026-12-20",
                "due_date": "2026-12-30",
                "status": "issued",
            }
        ],
    }

    result = telegram.format_telegram_response(json.dumps(data))

    assert "Member Loan Details" in result
    assert "Asha" in result
    assert "Python Basics" in result
    assert "2026-12-30" in result


def test_formats_empty_catalogue():
    result = telegram.format_catalogue([])

    assert result == "📚 No books found in the catalogue."


# ---------------------------------------------------------------------
# Generic structured-data formatting
# ---------------------------------------------------------------------


def test_formats_generic_structured_records():
    data = [
        {"student_id": "S0001", "name": "Asha"},
        {"student_id": "S0002", "name": "Ravi"},
    ]

    result = telegram.format_telegram_response(json.dumps(data))

    assert "RESULTS" in result
    assert "S0001" in result
    assert "Asha" in result
    assert "Total records: 2" in result


def test_formats_generic_dictionary():
    data = {
        "status": "success",
        "message": "Operation completed",
    }

    result = telegram.format_telegram_response(json.dumps(data))

    assert "DETAILS" in result
    assert "Status: success" in result
    assert "Message: Operation completed" in result


def test_formats_empty_structured_list():
    result = telegram.format_telegram_response("[]")

    assert result == "No records found."


# ---------------------------------------------------------------------
# Markdown formatting
# ---------------------------------------------------------------------


def test_converts_markdown_table():
    table = (
        "| Title | Author |\n"
        "|---|---|\n"
        "| Python Basics | John Smith |\n"
    )

    result = telegram.format_telegram_response(table)

    assert "Record 1" in result
    assert "Title: Python Basics" in result
    assert "Author: John Smith" in result
    assert "|---|" not in result


def test_formats_markdown_bold_and_inline_code():
    message = "**Success**: Book `B0092` was found."

    result = telegram.format_telegram_response(message)

    assert result == "Success: Book B0092 was found."


def test_formats_markdown_heading():
    message = "# Library Results\n\nBooks were found."

    result = telegram.format_telegram_response(message)

    assert result == "Library Results\n\nBooks were found."


def test_preserves_normal_conversation():
    message = "Hello! How can I help you today?"

    assert telegram.format_telegram_response(message) == message


def test_handles_empty_response():
    result = telegram.format_telegram_response("   ")

    assert result == ""


# ---------------------------------------------------------------------
# Approval prompt formatting
# ---------------------------------------------------------------------


def test_formats_approval_prompt():
    pending = {
        "actions": [
            {
                "name": "renew_or_reserve",
                "args": {
                    "action": "renew",
                    "member_id": "S0001",
                    "borrow_id": "BR0001",
                },
                "requires_approval": True,
            }
        ]
    }

    result = telegram.format_approval_prompt(pending)

    assert "APPROVAL REQUIRED" in result
    assert "Book Renewal" in result
    assert "S0001" in result
    assert "BR0001" in result
    assert "/approve" in result
    assert "/reject" in result


def test_formats_reservation_action_name():
    action = {
        "name": "renew_or_reserve",
        "args": {"action": "reserve"},
    }

    assert telegram.format_action_name(action) == "Book Reservation"


# ---------------------------------------------------------------------
# Telegram message length handling
# ---------------------------------------------------------------------


def test_send_message_splits_long_messages(monkeypatch):
    sent_messages = []

    monkeypatch.setattr(
        telegram,
        "telegram_request",
        lambda client, method, payload: sent_messages.append(
            payload["text"]
        ),
    )

    original_message = "A" * 8500

    telegram.send_message(
        client=None,
        chat_id=123,
        text=original_message,
    )

    assert len(sent_messages) == 3
    assert [len(message) for message in sent_messages] == [
        4000,
        4000,
        500,
    ]
    assert "".join(sent_messages) == original_message
