
"""Tests for the agent graph and tool approval workflow."""

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    ToolMessage,
)

from app.graph import build_graph
from app.llm import OfflineLLM


def run(graph, thread, text):
    return graph.invoke(
        {"messages": [HumanMessage(content=text)]},
        {"configurable": {"thread_id": thread}},
    )


class PaymentApprovalLLM:
    """Fake LLM that requests a payment tool call for approval testing."""

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        if any(isinstance(message, ToolMessage) for message in messages):
            return AIMessage(content="Payment tool execution completed.")

        return AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "process_payment",
                    "args": {
                        "member_id": "MEM001",
                        "amount": 25.0,
                    },
                    "id": "payment-call-1",
                    "type": "tool_call",
                }
            ],
        )


class ReminderApprovalLLM:
    """Fake LLM that requests a reminder tool call for approval testing."""

    def bind_tools(self, tools):
        return self

    def invoke(self, messages):
        if any(isinstance(message, ToolMessage) for message in messages):
            return AIMessage(content="Reminder tool execution completed.")

        return AIMessage(
            content="",
            tool_calls=[
                {
                    "name": "create_reminder",
                    "args": {
                        "member_id": "STU001",
                        "event": "Return library books",
                        "due_date": "2026-12-30",
                    },
                    "id": "reminder-call-1",
                    "type": "tool_call",
                }
            ],
        )


def test_lookup_runs_end_to_end():
    out = run(build_graph(OfflineLLM()), "t1", "find Hyderabad")

    assert "Here is what I found" in out["messages"][-1].content
    assert not out.get("pending_action")


def test_risky_tool_waits_for_approval():
    graph = build_graph(OfflineLLM())

    out = run(graph, "t2", "send Ravi: your order is ready")

    assert out["pending_action"]["actions"][0]["name"] == "send_message"
    assert out["pending_action"]["actions"][0]["requires_approval"] is True
    assert out["approved"] is False


def test_approved_tool_executes_and_resets_approval():
    graph = build_graph(OfflineLLM())

    run(graph, "t3", "send Ravi: your order is ready")

    config = {"configurable": {"thread_id": "t3"}}

    graph.update_state(
        config,
        {"approved": True},
        as_node="agent",
    )

    out = graph.invoke(None, config)

    assert not out.get("pending_action")
    assert out["approved"] is False
    assert "(demo) message to Ravi" in out["messages"][-1].content


def test_plain_question_gets_an_answer():
    out = run(build_graph(OfflineLLM()), "t4", "hello")

    assert out["messages"][-1].content
    assert not out.get("pending_action")


def test_policy_question_uses_document_search():
    graph = build_graph(OfflineLLM())

    out = run(
        graph,
        "t5",
        "How many books can I borrow?",
    )

    assert "Here is what I found" in out["messages"][-1].content
    assert "3 books" in out["messages"][-1].content


def test_conversation_memory_persists_between_turns():
    graph = build_graph(OfflineLLM())
    config = {"configurable": {"thread_id": "memory-test"}}

    run(graph, "memory-test", "hello")

    run(
        graph,
        "memory-test",
        "How many books can I borrow?",
    )

    state = graph.get_state(config)
    messages = state.values["messages"]

    human_messages = [
        message
        for message in messages
        if isinstance(message, HumanMessage)
    ]

    assert len(human_messages) == 2
    assert human_messages[0].content == "hello"
    assert human_messages[1].content == "How many books can I borrow?"


def test_conversation_threads_are_isolated():
    graph = build_graph(OfflineLLM())

    run(graph, "student-a", "hello")
    run(graph, "student-b", "find Hyderabad")

    state_a = graph.get_state(
        {"configurable": {"thread_id": "student-a"}}
    )
    state_b = graph.get_state(
        {"configurable": {"thread_id": "student-b"}}
    )

    messages_a = state_a.values["messages"]
    messages_b = state_b.values["messages"]

    human_messages_a = [
        message for message in messages_a
        if isinstance(message, HumanMessage)
    ]

    human_messages_b = [
        message for message in messages_b
        if isinstance(message, HumanMessage)
    ]

    assert len(human_messages_a) == 1
    assert len(human_messages_b) == 1

    assert human_messages_a[0].content == "hello"
    assert human_messages_b[0].content == "find Hyderabad"


def test_payment_waits_for_approval_before_execution():
    graph = build_graph(llm=PaymentApprovalLLM())

    config = {
        "configurable": {
            "thread_id": "payment-approval-test"
        }
    }

    out = graph.invoke(
        {
            "messages": [
                HumanMessage(content="Pay fine for MEM001")
            ]
        },
        config,
    )

    assert out["pending_action"] is not None
    assert out["pending_action"]["actions"][0]["name"] == "process_payment"
    assert (
        out["pending_action"]["actions"][0]["requires_approval"]
        is True
    )

    assert not any(
        isinstance(message, ToolMessage)
        for message in out["messages"]
    )

    graph.update_state(
        config,
        {
            "approved": True,
            "pending_action": None,
        },
        as_node="agent",
    )

    out = graph.invoke(None, config)

    payment_results = [
        message
        for message in out["messages"]
        if isinstance(message, ToolMessage)
        and message.name == "process_payment"
    ]

    assert len(payment_results) == 1
    assert not out.get("pending_action")
    assert out["approved"] is False
    assert out["messages"][-1].content == "Payment tool execution completed."


def test_reminder_waits_for_approval_before_execution():
    graph = build_graph(llm=ReminderApprovalLLM())

    config = {
        "configurable": {
            "thread_id": "reminder-approval-test"
        }
    }

    # Request a reminder.
    out = graph.invoke(
        {
            "messages": [
                HumanMessage(content="Create a reminder for STU001")
            ]
        },
        config,
    )

    # Verify that reminder approval is required.
    assert out["pending_action"] is not None

    action = out["pending_action"]["actions"][0]

    assert action["name"] == "create_reminder"
    assert action["requires_approval"] is True
    assert action["args"]["member_id"] == "STU001"
    assert action["args"]["due_date"] == "2026-12-30"
    assert out["approved"] is False

    # Reminder must not execute before approval.
    assert not any(
        isinstance(message, ToolMessage)
        for message in out["messages"]
    )

    # Approve the pending reminder.
    graph.update_state(
        config,
        {
            "approved": True,
            "pending_action": None,
        },
        as_node="agent",
    )

    # Resume graph execution.
    out = graph.invoke(None, config)

    # Verify the reminder tool executed after approval.
    reminder_results = [
        message
        for message in out["messages"]
        if isinstance(message, ToolMessage)
        and message.name == "create_reminder"
    ]

    assert len(reminder_results) == 1
    assert "scheduled" in reminder_results[0].content.lower()
    assert not out.get("pending_action")
    assert out["approved"] is False
    assert out["messages"][-1].content == "Reminder tool execution completed."
