
"""Shared conversation and approval logic for all channels."""

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from app.tracing import build_trace_config


class PendingActionError(Exception):
    """Raised when a new message is sent during a pending approval."""


class NoPendingActionError(Exception):
    """Raised when approval is requested without a pending action."""


def get_config(thread_id: str):
    """Build a validated LangGraph conversation configuration."""
    if not isinstance(thread_id, str) or not thread_id.strip():
        raise ValueError("Thread ID cannot be empty.")

    return {"configurable": {"thread_id": thread_id.strip()}}


def chat_with_agent(graph, thread_id: str, message: str):
    """Validate input and send a message to the shared agent."""
    if not isinstance(message, str) or not message.strip():
        raise ValueError("Message cannot be empty.")

    config = get_config(thread_id)
    current = graph.get_state(config)

    if (
        current
        and current.values
        and current.values.get("pending_action")
    ):
        raise PendingActionError(
            "Please approve or reject the pending action first."
        )

    trace_config, _ = build_trace_config(
        config,
        run_name="library-assistant-chat",
        tags=["library-assistant", "chat"],
        metadata={"channel": "chat"},
    )

    out = graph.invoke(
        {"messages": [HumanMessage(content=message.strip())]},
        trace_config,
    )

    messages = out.get("messages", [])
    reply = messages[-1].content if messages else (
        "I couldn't generate a response. Please try again."
    )

    return {
        "reply": reply,
        "pending_action": out.get("pending_action"),
    }


def approve_action(graph, thread_id: str, approve: bool):
    """Approve or reject an action waiting for human confirmation."""
    if not isinstance(approve, bool):
        raise ValueError("Approval must be True or False.")

    config = get_config(thread_id)
    state = graph.get_state(config)

    if not state or not state.values:
        raise NoPendingActionError(
            "There is no pending action to approve or reject."
        )

    pending = state.values.get("pending_action")

    if not pending:
        raise NoPendingActionError(
            "There is no pending action to approve or reject."
        )

    messages = state.values.get("messages", [])
    last = messages[-1] if messages else None

    if not isinstance(last, AIMessage) or not last.tool_calls:
        raise NoPendingActionError(
            "The pending action is invalid. Please start a new request."
        )

    if approve:
        graph.update_state(
            config,
            {
                "approved": True,
                "pending_action": None,
            },
            as_node="agent",
        )

        trace_config, _ = build_trace_config(
            config,
            run_name="library-assistant-approval",
            tags=["library-assistant", "approval"],
            metadata={"channel": "approval"},
        )

        out = graph.invoke(None, trace_config)
        messages = out.get("messages", [])

        return {
            "reply": (
                messages[-1].content if messages else
                "The action was approved, but no response was generated."
            ),
            "pending_action": out.get("pending_action"),
        }

    cancelled_messages = [
        ToolMessage(
            content=(
                "Action cancelled by the user. "
                "It was not executed."
            ),
            tool_call_id=call["id"],
        )
        for call in last.tool_calls
    ]

    graph.update_state(
        config,
        {
            "messages": cancelled_messages,
            "pending_action": None,
            "approved": False,
        },
    )

    return {
        "reply": "Action rejected. No pending tool actions were executed.",
        "pending_action": None,
    }
