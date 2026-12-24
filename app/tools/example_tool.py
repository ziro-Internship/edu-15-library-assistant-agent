
"""Example tools for the Library Assistant Agent."""

import json
from pathlib import Path

from langchain_core.tools import tool

DATA_FILE = Path(__file__).resolve().parents[2] / "data" / "sample.json"


def _records() -> list[dict]:
    if not DATA_FILE.exists():
        return []
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


@tool
def lookup_record(query: str) -> str:
    """Find records whose name or city contains the query."""

    if not isinstance(query, str) or not query.strip():
        return "[]"

    q = query.strip().lower()

    hits = [
        record
        for record in _records()
        if q in record.get("name", "").lower()
        or q in record.get("city", "").lower()
    ]

    return json.dumps(hits[:5], ensure_ascii=False)


@tool
def send_message(to: str, text: str) -> str:
    """Send a message. Requires human approval before execution."""

    if not isinstance(to, str) or not to.strip():
        return "Error: recipient is required."

    if not isinstance(text, str) or not text.strip():
        return "Error: message cannot be empty."

    recipient = to.strip()
    message = text.strip()

    if len(recipient) > 100:
        return "Error: recipient is too long."

    if len(message) > 2000:
        return "Error: message cannot exceed 2000 characters."

    # Demo action. The graph must obtain approval before this executes.
    return f"(demo) message to {recipient}: {message}"
