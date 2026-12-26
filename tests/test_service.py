
"""Tests for the shared conversation and approval service."""

import pytest
from langchain_core.messages import HumanMessage

from app.channels.service import (
    NoPendingActionError,
    PendingActionError,
    approve_action,
    chat_with_agent,
    get_config,
)
from app.graph import build_graph
from app.llm import OfflineLLM


@pytest.mark.parametrize("thread_id", ["", "   ", None, 123])
def test_get_config_rejects_invalid_thread_id(thread_id):
    with pytest.raises(ValueError):
        get_config(thread_id)


def test_get_config_strips_thread_id():
    config = get_config(" student-1 ")

    assert config == {
        "configurable": {"thread_id": "student-1"}
    }


@pytest.mark.parametrize("message", ["", "   ", None, 123])
def test_chat_rejects_invalid_message(message):
    graph = build_graph(llm=OfflineLLM())

    with pytest.raises(ValueError):
        chat_with_agent(graph, "service-test", message)


def test_chat_rejects_empty_thread_id():
    graph = build_graph(llm=OfflineLLM())

    with pytest.raises(ValueError):
        chat_with_agent(graph, "  ", "hello")


def test_chat_rejects_new_message_during_pending_action():
    class PendingGraph:
        def get_state(self, config):
            class State:
                values = {
                    "pending_action": {
                        "name": "send_message"
                    }
                }

            return State()

        def invoke(self, state, config):
            raise AssertionError(
                "Graph should not be invoked during pending approval."
            )

    graph = PendingGraph()

    with pytest.raises(PendingActionError):
        chat_with_agent(graph, "pending-test", "hello")


def test_chat_returns_fallback_if_graph_has_no_messages():
    class EmptyGraph:
        def get_state(self, config):
            return None

        def invoke(self, state, config):
            return {}

    result = chat_with_agent(
        EmptyGraph(),
        "empty-graph",
        "hello",
    )

    assert result["reply"] == (
        "I couldn't generate a response. Please try again."
    )
    assert result["pending_action"] is None


def test_approve_rejects_invalid_approval_value():
    graph = build_graph(llm=OfflineLLM())

    with pytest.raises(ValueError):
        approve_action(graph, "approval-test", "yes")


def test_approve_rejects_missing_pending_action():
    graph = build_graph(llm=OfflineLLM())

    with pytest.raises(NoPendingActionError):
        approve_action(graph, "no-pending", True)


def test_approve_handles_malformed_pending_state():
    graph = build_graph(llm=OfflineLLM())
    config = get_config("malformed-pending")

    graph.invoke(
        {"messages": [HumanMessage(content="hello")]},
        config,
    )

    graph.update_state(
        config,
        {"pending_action": {"name": "approval_required"}},
    )

    with pytest.raises(NoPendingActionError):
        approve_action(graph, "malformed-pending", True)
