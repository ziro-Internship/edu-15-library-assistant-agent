
"""The Library Assistant Agent graph."""

import time
from pathlib import Path

import httpx
from langchain_core.messages import AIMessage, SystemMessage, ToolMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode

from app.llm import get_llm
from app.state import AgentState
from app.tools import NEEDS_APPROVAL, TOOLS


SYSTEM_PROMPT = (
    Path(__file__).parent / "prompts" / "system.md"
).read_text(encoding="utf-8")


def invoke_with_retry(
    model,
    messages,
    max_attempts: int = 3,
    base_delay: float = 0.25,
):
    """Retry model invocation after temporary network failures."""

    if not isinstance(max_attempts, int) or isinstance(max_attempts, bool):
        raise ValueError("max_attempts must be a positive integer.")

    if max_attempts < 1:
        raise ValueError("max_attempts must be a positive integer.")

    if (
        not isinstance(base_delay, (int, float))
        or isinstance(base_delay, bool)
        or base_delay < 0
    ):
        raise ValueError("base_delay must be a non-negative number.")

    retryable_errors = (
        httpx.TransportError,
        TimeoutError,
        ConnectionError,
    )

    for attempt in range(max_attempts):
        try:
            return model.invoke(messages)

        except retryable_errors:
            if attempt == max_attempts - 1:
                raise

            delay = base_delay * (2 ** attempt)
            time.sleep(delay)


def build_graph(llm=None, checkpointer=None):
    model = (llm or get_llm()).bind_tools(TOOLS)

    def agent(state: AgentState):
        messages = [
            SystemMessage(content=SYSTEM_PROMPT),
            *state["messages"],
        ]

        reply = invoke_with_retry(model, messages)

        return {"messages": [reply]}

    def after_agent(state: AgentState):
        last = state["messages"][-1]

        if isinstance(last, AIMessage) and last.tool_calls:
            return "approval"

        return END

    def approval(state: AgentState):
        last = state["messages"][-1]
        calls = last.tool_calls

        risky = [
            call for call in calls
            if call["name"] in NEEDS_APPROVAL
        ]

        if risky and not state.get("approved", False):
            pending = {
                "name": "approval_required",
                "actions": [
                    {
                        "name": call["name"],
                        "args": call["args"],
                        "id": call["id"],
                        "requires_approval": (
                            call["name"] in NEEDS_APPROVAL
                        ),
                    }
                    for call in calls
                ],
                "message": (
                    "Human approval is required. Approving will "
                    "execute all listed actions."
                ),
            }

            return {
                "pending_action": pending,
                "approved": False,
            }

        return {
            "pending_action": None,
            "approved": False,
        }

    def after_approval(state: AgentState):
        if state.get("pending_action"):
            return END

        return "tools"

    graph = StateGraph(AgentState)

    graph.add_node("agent", agent)
    graph.add_node("approval", approval)
    graph.add_node("tools", ToolNode(TOOLS))

    graph.add_edge(START, "agent")

    graph.add_conditional_edges(
        "agent",
        after_agent,
        ["approval", END],
    )

    graph.add_conditional_edges(
        "approval",
        after_approval,
        ["tools", END],
    )

    graph.add_edge("tools", "agent")

    return graph.compile(
        checkpointer=checkpointer or MemorySaver()
    )


if __name__ == "__main__":
    from dotenv import load_dotenv
    from langchain_core.messages import HumanMessage

    load_dotenv()

    graph = build_graph()
    config = {"configurable": {"thread_id": "cli"}}

    print("Library Assistant started. Type 'exit' to stop.")

    while True:
        user_input = input("\n> ").strip()

        if user_input.lower() in {"exit", "quit"}:
            break

        if not user_input:
            continue

        out = graph.invoke(
            {"messages": [HumanMessage(content=user_input)]},
            config,
        )

        pending = out.get("pending_action")

        if pending:
            print("\nApproval required:")
            print(pending["message"])

            for action in pending["actions"]:
                print(f"\nAction: {action['name']}")
                print(f"Arguments: {action['args']}")
                print(
                    f"Requires approval: "
                    f"{action['requires_approval']}"
                )

            answer = input("\nApprove all listed actions? (y/n): ")
            approved = answer.strip().lower() == "y"

            if approved:
                graph.update_state(
                    config,
                    {
                        "approved": True,
                        "pending_action": None,
                    },
                    as_node="agent",
                )

                out = graph.invoke(None, config)

            else:
                state = graph.get_state(config)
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

                print("Action cancelled. Nothing was executed.")
                continue

        print(out["messages"][-1].content)
