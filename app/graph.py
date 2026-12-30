"""The Library Assistant Agent graph."""

import time
from pathlib import Path

import httpx
from langchain_core.messages import (
    AIMessage,
    SystemMessage,
    ToolMessage,
)
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode

from app.client_config import load_client_config
from app.llm import get_llm
from app.state import AgentState
from app.tools import NEEDS_APPROVAL, TOOLS
from app.tools.library_tools import (
    get_renewal_preview,
    resolve_active_borrow_id,
    validate_renewal,
)


def build_system_prompt(config):
    """Build a system prompt using the active library configuration."""

    base_prompt = (
        Path(__file__).parent / "prompts" / "system.md"
    ).read_text(encoding="utf-8")

    library = config["library"]
    policies = config["policies"]
    operations = config["operations"]

    client_instructions = f"""
ACTIVE LIBRARY CONFIGURATION

Library name: {library['name']}
Business type: {library['business_type']}
City: {library['city']}
Language: {library['language']}
Timezone: {library['timezone']}

LIBRARY POLICIES
Maximum loans per member: {policies['max_loans_per_member']}
Loan period: {policies['loan_period_days']} days
Renewal period: {policies['renewal_period_days']} days
Fine per overdue day: {policies['fine_per_day']} {policies['currency']}
Currency: {policies['currency']}

OPERATING INFORMATION
Contact hours: {operations['contact_hours']}
Holidays: {operations['holidays']}

IMPORTANT:
- Identify yourself as {library['name']}.
- Follow the configured library policies when answering policy questions.
- Never invent policies or claim that a policy is enforced unless the application implements it.
- Do not describe placeholder contact details as verified contact information.
- If a policy cannot be verified or enforced by an available tool, explain this honestly.
"""

    return base_prompt + "\n\n" + client_instructions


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
    """Build the agent graph using the active client configuration."""

    client_config = load_client_config()
    system_prompt = build_system_prompt(client_config)

    model = (llm or get_llm()).bind_tools(TOOLS)

    configured_approvals = set(
        client_config["approvals"]["needs_approval"]
    )

    def agent(state: AgentState):
        messages = [
            SystemMessage(content=system_prompt),
            *state["messages"],
        ]

        reply = invoke_with_retry(model, messages)

        return {"messages": [reply]}

    def after_agent(state: AgentState):
        last = state["messages"][-1]

        if isinstance(last, AIMessage) and last.tool_calls:
            return "validate_renewals"

        return END

    def validate_renewals(state: AgentState):
        """Resolve and validate renewal requests before approval."""

        last = state["messages"][-1]
        calls = last.tool_calls

        validation_errors = {}
        updated_calls = []

        for call in calls:
            updated_call = dict(call)
            args = dict(call.get("args") or {})
            updated_call["args"] = args

            is_renewal = (
                call["name"] == "renew_or_reserve"
                and isinstance(args.get("action"), str)
                and args["action"].strip().lower() == "renew"
            )

            if is_renewal:
                member_id = args.get("member_id", "")
                borrow_id = args.get("borrow_id", "")
                book_id = args.get("book_id", "")

                # Resolve the borrow ID if the request contains a book ID
                # instead of a borrow ID.
                if (
                    isinstance(borrow_id, str)
                    and not borrow_id.strip()
                    and isinstance(book_id, str)
                    and book_id.strip()
                ):
                    resolved = resolve_active_borrow_id(
                        member_id=member_id,
                        book_id=book_id,
                    )

                    resolution_error_prefixes = (
                        "No active loan",
                        "Multiple active loans",
                        "Please provide",
                        "Sorry,",
                    )

                    if (
                        isinstance(resolved, str)
                        and resolved.startswith(
                            resolution_error_prefixes
                        )
                    ):
                        validation_errors[call["id"]] = resolved
                    elif isinstance(resolved, str) and resolved.strip():
                        args["borrow_id"] = resolved
                    else:
                        validation_errors[call["id"]] = (
                            "The active loan could not be resolved."
                        )

                # Validate the resolved or originally supplied borrow ID.
                if call["id"] not in validation_errors:
                    error = validate_renewal(
                        member_id=member_id,
                        borrow_id=args.get("borrow_id", ""),
                        as_of_date=args.get("as_of_date", ""),
                    )

                    if error:
                        validation_errors[call["id"]] = error

            updated_calls.append(updated_call)

        if not validation_errors:
            # Keep the original AI message ID so the message reducer
            # replaces it with the version containing resolved arguments.
            updated_message = last.model_copy(
                update={"tool_calls": updated_calls}
            )

            return {
                "messages": [updated_message],
                "validation_failed": False,
            }

        # Reject the entire batch if any renewal is invalid.
        # This prevents unrelated bundled tool calls from executing.
        validation_messages = []

        for call in calls:
            error = validation_errors.get(call["id"])

            if error:
                content = error
            else:
                content = (
                    "This action was not executed because another "
                    "action in the same request failed validation."
                )

            validation_messages.append(
                ToolMessage(
                    content=content,
                    tool_call_id=call["id"],
                    name=call["name"],
                )
            )

        return {
            "messages": validation_messages,
            "validation_failed": True,
        }

    def after_validation(state: AgentState):
        if state.get("validation_failed", False):
            return "agent"

        return "approval"

    def requires_approval(call):
        """Determine whether a tool call requires human approval."""

        tool_name = call["name"]

        # Preserve existing application-level approval requirements.
        if tool_name in NEEDS_APPROVAL:
            return True

        # Apply client-specific approval requirements.
        if tool_name in configured_approvals:
            return True

        # Renewals always require approval.
        if tool_name == "renew_or_reserve":
            action = call.get("args", {}).get("action")

            return (
                isinstance(action, str)
                and action.strip().lower() == "renew"
            )

        return False

    def approval(state: AgentState):
        """Pause execution and prepare readable action previews."""

        last = state["messages"][-1]
        calls = last.tool_calls

        risky = [
            call for call in calls
            if requires_approval(call)
        ]

        if risky and not state.get("approved", False):
            pending_actions = []

            for call in calls:
                args = call.get("args") or {}

                action = {
                    "name": call["name"],
                    "args": args,
                    "id": call["id"],
                    "requires_approval": requires_approval(call),
                }

                is_renewal = (
                    call["name"] == "renew_or_reserve"
                    and isinstance(args.get("action"), str)
                    and args["action"].strip().lower() == "renew"
                )

                # Attach a read-only preview to renewal actions.
                # Preview metadata is kept outside tool arguments so
                # ToolNode never passes it to the renewal tool.
                if is_renewal:
                    preview = get_renewal_preview(
                        member_id=args.get("member_id", ""),
                        borrow_id=args.get("borrow_id", ""),
                        as_of_date=args.get("as_of_date", ""),
                    )

                    action["preview"] = (
                        preview if isinstance(preview, dict) else None
                    )

                    if not isinstance(preview, dict):
                        action["preview_error"] = str(preview)

                pending_actions.append(action)

            pending = {
                "name": "approval_required",
                "actions": pending_actions,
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
    graph.add_node("validate_renewals", validate_renewals)
    graph.add_node("approval", approval)
    graph.add_node("tools", ToolNode(TOOLS))

    graph.add_edge(START, "agent")

    graph.add_conditional_edges(
        "agent",
        after_agent,
        ["validate_renewals", END],
    )

    graph.add_conditional_edges(
        "validate_renewals",
        after_validation,
        ["agent", "approval"],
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

                preview = action.get("preview")

                if preview:
                    print("\nRenewal preview:")
                    print(f"Member: {preview['member_name']}")
                    print(f"Book: {preview['book_title']}")
                    print(f"Borrow ID: {preview['borrow_id']}")
                    print(
                        f"Current due date: "
                        f"{preview['current_due_date']}"
                    )
                    print(
                        f"Proposed due date: "
                        f"{preview['proposed_due_date']}"
                    )
                    print(
                        f"Extension: "
                        f"{preview['extension_days']} days"
                    )
                elif action.get("preview_error"):
                    print(
                        "Preview unavailable:",
                        action["preview_error"],
                    )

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