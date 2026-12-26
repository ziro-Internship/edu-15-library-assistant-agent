
from fastapi.testclient import TestClient

import app.api as api
from app.graph import build_graph
from app.llm import OfflineLLM

client = TestClient(api.app)


def test_health():
    assert client.get("/health").json() == {"ok": True}


def test_chat_and_approve(monkeypatch):
    test_graph = build_graph(llm=OfflineLLM())
    monkeypatch.setattr(api, "graph", test_graph)

    r = client.post(
        "/chat",
        json={
            "thread_id": "api1",
            "message": "send Asha: meeting at 5",
        },
    )

    assert r.status_code == 200
    assert r.json()["pending_action"]["actions"][0]["name"] == "send_message"

    r = client.post(
        "/approve",
        json={
            "thread_id": "api1",
            "approve": True,
        },
    )

    assert r.status_code == 200
    assert "(demo) message to Asha" in r.json()["reply"]


def test_chat_rejects_empty_message():
    r = client.post(
        "/chat",
        json={"thread_id": "api-empty", "message": "   "},
    )

    assert r.status_code == 422


def test_chat_rejects_empty_thread_id():
    r = client.post(
        "/chat",
        json={"thread_id": "", "message": "hello"},
    )

    assert r.status_code == 422


def test_approve_without_pending_action_returns_error(monkeypatch):
    test_graph = build_graph(llm=OfflineLLM())
    monkeypatch.setattr(api, "graph", test_graph)

    r = client.post(
        "/approve",
        json={
            "thread_id": "api-no-pending",
            "approve": True,
        },
    )

    assert r.status_code == 409


def test_chat_rejects_new_message_while_action_is_pending(monkeypatch):
    test_graph = build_graph(llm=OfflineLLM())
    monkeypatch.setattr(api, "graph", test_graph)

    first_response = client.post(
        "/chat",
        json={
            "thread_id": "api-pending",
            "message": "send Asha: meeting at 5",
        },
    )

    assert first_response.status_code == 200
    assert first_response.json()["pending_action"] is not None

    second_response = client.post(
        "/chat",
        json={
            "thread_id": "api-pending",
            "message": "find Hyderabad",
        },
    )

    assert second_response.status_code == 409
    assert "approve or reject" in second_response.json()["detail"]


def test_reject_pending_action_without_executing(monkeypatch):
    test_graph = build_graph(llm=OfflineLLM())
    monkeypatch.setattr(api, "graph", test_graph)

    first_response = client.post(
        "/chat",
        json={
            "thread_id": "api-reject",
            "message": "send Asha: meeting at 5",
        },
    )

    assert first_response.status_code == 200
    assert first_response.json()["pending_action"] is not None

    rejection_response = client.post(
        "/approve",
        json={
            "thread_id": "api-reject",
            "approve": False,
        },
    )

    assert rejection_response.status_code == 200
    assert rejection_response.json()["pending_action"] is None
    assert "rejected" in rejection_response.json()["reply"].lower()

    state = test_graph.get_state(
        {"configurable": {"thread_id": "api-reject"}}
    )

    assert state.values["pending_action"] is None
    assert state.values["approved"] is False


def test_web_chat_page():
    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Library Assistant" in response.text
    assert 'id="chat-form"' in response.text

    # Approval buttons are created dynamically by JavaScript.
    assert 'approveButton.id = "approve"' in response.text
    assert 'rejectButton.id = "reject"' in response.text
    assert 'fetch("/approve"' in response.text
    assert "handleApproval(true)" in response.text
    assert "handleApproval(false)" in response.text


def test_chat_rejects_whitespace_thread_id():
    response = client.post(
        "/chat",
        json={
            "thread_id": "   ",
            "message": "hello",
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Thread ID cannot be empty."


def test_approve_rejects_whitespace_thread_id():
    response = client.post(
        "/approve",
        json={
            "thread_id": "   ",
            "approve": True,
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "Thread ID cannot be empty."


def test_chat_handles_unexpected_error(monkeypatch):
    def raise_error(*args, **kwargs):
        raise RuntimeError("Internal test error")

    monkeypatch.setattr(api, "chat_with_agent", raise_error)

    response = client.post(
        "/chat",
        json={
            "thread_id": "api-error",
            "message": "hello",
        },
    )

    assert response.status_code == 500
    assert "unexpected error" in response.json()["detail"].lower()
    assert "Internal test error" not in response.json()["detail"]


def test_approve_handles_unexpected_error(monkeypatch):
    def raise_error(*args, **kwargs):
        raise RuntimeError("Internal test error")

    monkeypatch.setattr(api, "approve_action", raise_error)

    response = client.post(
        "/approve",
        json={
            "thread_id": "api-approve-error",
            "approve": True,
        },
    )

    assert response.status_code == 500
    assert "could not be processed" in response.json()["detail"].lower()
    assert "Internal test error" not in response.json()["detail"]
