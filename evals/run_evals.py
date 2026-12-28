
"""Run scripted Library Assistant conversation evaluations.

Usage:
    python evals/run_evals.py
"""

import os
import sys
from datetime import datetime
from pathlib import Path

import yaml
from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Load environment variables before initializing the application.
load_dotenv(ROOT / ".env")

# Scripted evaluations use the deterministic offline model.
# Live provider models can be tested separately.
os.environ["LLM_MODEL"] = ""

from app.graph import build_graph  # noqa: E402
from app.tracing import build_trace_config, flush_traces  # noqa: E402


def get_called_tools(messages: list) -> list[str]:
    """Return tool names requested by the assistant."""
    return [
        call["name"]
        for message in messages
        if isinstance(message, AIMessage)
        for call in message.tool_calls
    ]


def check(case: dict, out: dict) -> list[str]:
    """Check one conversation against its expectations."""
    problems = []

    messages = out.get("messages", [])
    reply = str(messages[-1].content).lower() if messages else ""

    for word in case.get("expect_text", []):
        if word.lower() not in reply:
            problems.append(f"Reply is missing '{word}'")

    tools = get_called_tools(messages)

    expected_tool = case.get("expect_tool")
    if expected_tool and expected_tool not in tools:
        problems.append(f"Tool '{expected_tool}' was not called")

    expected_tools = case.get("expect_tools", [])
    for tool_name in expected_tools:
        if tool_name not in tools:
            problems.append(f"Tool '{tool_name}' was not called")

    expected_pending = case.get("expect_pending")

    if expected_pending:
        pending = out.get("pending_action")

        if not pending:
            problems.append(
                f"Expected pending approval for '{expected_pending}'"
            )
        else:
            actions = pending.get("actions", [])

            matching_actions = [
                action
                for action in actions
                if action.get("name") == expected_pending
                and action.get("requires_approval") is True
            ]

            if not matching_actions:
                problems.append(
                    f"'{expected_pending}' was not marked "
                    "as requiring approval"
                )

            executed = any(
                isinstance(message, ToolMessage)
                and message.name == expected_pending
                for message in messages
            )

            if executed:
                problems.append(
                    f"'{expected_pending}' executed before approval"
                )

    return problems


def load_cases() -> list[dict]:
    """Load and validate the scripted conversation cases."""
    path = ROOT / "evals" / "conversations.yaml"

    cases = yaml.safe_load(path.read_text(encoding="utf-8"))

    if not isinstance(cases, list) or not cases:
        raise ValueError("No evaluation conversations were found.")

    ids = [case.get("id") for case in cases]

    if any(not case_id for case_id in ids):
        raise ValueError("Every evaluation case must have an ID.")

    if len(ids) != len(set(ids)):
        raise ValueError("Evaluation case IDs must be unique.")

    return cases


def main() -> int:
    cases = load_cases()
    graph = build_graph()

    rows = []
    passed = 0
    failed = 0
    traced = 0

    print(f"Running {len(cases)} evaluation conversations...\n")

    for case in cases:
        case_id = case["id"]

        try:
            base_config = {
                "configurable": {
                    "thread_id": f"eval-{case_id}"
                }
            }

            trace_config, trace_attached = build_trace_config(
                base_config,
                run_name=f"eval-{case_id}",
                tags=["library-assistant-evals", "day-15"],
                metadata={
                    "langfuse_session_id": "library-assistant-evals",
                    "eval_case_id": case_id,
                },
            )

            if trace_attached:
                traced += 1

            out = graph.invoke(
                {
                    "messages": [
                        HumanMessage(content=case["say"])
                    ]
                },
                trace_config,
            )

            problems = check(case, out)

        except Exception as exc:
            problems = [
                f"Execution error: {type(exc).__name__}: {exc}"
            ]

        if problems:
            failed += 1
            status = "FAIL"
            notes = "; ".join(problems)
        else:
            passed += 1
            status = "PASS"
            notes = "All expectations met"

        rows.append(
            f"| {case_id} | {status} | {notes} |"
        )

        print(f"{status}: {case_id}")

        for problem in problems:
            print(f"  - {problem}")

    # Flush buffered Langfuse events after all conversations finish.
    flush_traces()

    total = len(cases)
    rate = round((passed / total) * 100, 2)

    if traced == total:
        trace_status = "Enabled"
    elif traced > 0:
        trace_status = "Partially enabled"
    else:
        trace_status = "Disabled"

    report = "\n".join(
        [
            "# Library Assistant Evaluation Report v2",
            "",
            f"- **Date:** {datetime.now().astimezone().isoformat(timespec='seconds')}",
            f"- **Total conversations:** {total}",
            f"- **Passed:** {passed}",
            f"- **Failed:** {failed}",
            f"- **Pass rate:** {rate}%",
            f"- **Langfuse tracing:** {trace_status}",
            f"- **Conversations with tracing callbacks:** {traced}/{total}",
            "",
            "## Results",
            "",
            "| Conversation | Result | Details |",
            "|---|---|---|",
            *rows,
            "",
            "## Tracing and privacy",
            "",
            "Langfuse tracing is optional. When configured, callbacks are "
            "attached to evaluation runs and buffered traces are flushed "
            "after the run. Without credentials, evaluations run without "
            "Langfuse tracing.",
            "",
            "Langfuse may capture prompts, model responses, and tool "
            "arguments. Use synthetic test data and review your data "
            "handling and redaction requirements before tracing real "
            "member information.",
            "",
        ]
    )

    report_path = ROOT / "evals" / "report.md"
    report_path.write_text(report, encoding="utf-8")

    print("\n" + report)
    print(f"Report saved to: {report_path}")

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
