"""Shared conversation and approval logic for all channels."""

from langchain_core.messages import HumanMessage, ToolMessage


class PendingActionError(Exception):
    """Raised when a new message is sent during a pending approval."""


class NoPendingActionError(Exception):
    """Raised when approval is requested without a pending action."""


def get_config(thread_id: str):
    return {"configurable": {"thread_id": thread_id}}


def chat_with_agent(graph, thread_id: str, message: str):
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

    out = graph.invoke(
        {"messages": [HumanMessage(content=message.strip())]},
        config,
    )

    return {
        "reply": out["messages"][-1].content,
        "pending_action": out.get("pending_action"),
    }


def approve_action(graph, thread_id: str, approve: bool):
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

    if approve:
        graph.update_state(
            config,
            {
                "approved": True,
                "pending_action": None,
            },
            as_node="agent",
        )

        out = graph.invoke(None, config)

        return {
            "reply": out["messages"][-1].content,
            "pending_action": out.get("pending_action"),
        }

    last = state.values["messages"][-1]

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
