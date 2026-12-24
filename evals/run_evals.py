
"""Day 14: run the scripted conversations and write evals/report.md.

Run: python evals/run_evals.py
"""

import sys
from pathlib import Path

import yaml
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.graph import build_graph  # noqa: E402


def check(case: dict, out: dict) -> list[str]:
    problems = []

    reply = str(out["messages"][-1].content).lower()

    for word in case.get("expect_text", []):
        if word.lower() not in reply:
            problems.append(f"reply is missing '{word}'")

    tools = [
        call["name"]
        for message in out["messages"]
        if isinstance(message, AIMessage)
        for call in message.tool_calls
    ]

    if case.get("expect_tool") and case["expect_tool"] not in tools:
        problems.append(
            f"tool {case['expect_tool']} was not called"
        )

    expected_pending = case.get("expect_pending")

    if expected_pending:
        pending = out.get("pending_action")

        if not pending:
            problems.append(
                f"expected pending approval for {expected_pending}"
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
                    f"{expected_pending} was not found "
                    "as an action requiring approval"
                )

            executed = any(
                isinstance(message, ToolMessage)
                and message.name == expected_pending
                for message in out["messages"]
            )

            if executed:
                problems.append(
                    f"{expected_pending} executed before approval"
                )

    return problems


def main() -> int:
    cases = yaml.safe_load(
        (ROOT / "evals" / "conversations.yaml").read_text(
            encoding="utf-8"
        )
    )

    graph = build_graph()
    rows = []
    passed = 0

    for case in cases:
        out = graph.invoke(
            {
                "messages": [
                    HumanMessage(content=case["say"])
                ]
            },
            {
                "configurable": {
                    "thread_id": f"eval-{case['id']}"
                }
            },
        )

        problems = check(case, out)
        passed += not problems

        rows.append(
            f"| {case['id']} | "
            f"{'PASS' if not problems else 'FAIL'} | "
            f"{'; '.join(problems)} |"
        )

    rate = round(100 * passed / max(len(cases), 1))

    report = "\n".join(
        [
            "# Eval report\n",
            f"Pass rate: **{rate}%** ({passed}/{len(cases)})\n",
            "| Case | Result | Notes |",
            "|---|---|---|",
            *rows,
            "",
        ]
    )

    (ROOT / "evals" / "report.md").write_text(
        report,
        encoding="utf-8",
    )

    print(report)

    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())
