import app.channels.telegram as telegram


def make_update(text, chat_id=12345, user_id=67890, chat_type="private"):
    return {
        "message": {
            "chat": {"id": chat_id, "type": chat_type},
            "from": {"id": user_id},
            "text": text,
        }
    }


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

    assert len(sent) == 2
    assert "confirm" in sent[0].lower()
    assert "/approve" in sent[1]
    assert "/reject" in sent[1]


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
