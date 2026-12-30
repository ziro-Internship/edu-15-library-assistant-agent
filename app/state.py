
"""Shared state for the Library Assistant Agent (Day 9)."""

from typing import Annotated, Any, NotRequired, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    """State shared between the agent, approval, and tool nodes."""

    # Conversation history.
    messages: Annotated[list[BaseMessage], add_messages]

    # A sensitive action waiting for human approval.
    pending_action: NotRequired[dict[str, Any] | None]

    # Set to True when a human approves the pending action.
    approved: NotRequired[bool]

    # Indicates that a renewal validation failed before execution.
    validation_failed: NotRequired[bool]
