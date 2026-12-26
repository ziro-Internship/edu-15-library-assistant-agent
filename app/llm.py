
"""Language model configuration for the Library Assistant Agent."""

import os
import re
import uuid

from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    ToolMessage,
)


class OfflineLLM:
    """Rule-based LLM stand-in for offline testing."""

    def bind_tools(self, _tools):
        """Support LangChain tool-binding interface."""
        return self

    def invoke(self, messages: list[BaseMessage]) -> AIMessage:
        """Generate a simple response or simulated tool call."""

        last = messages[-1]

        # Return tool results to the user.
        if isinstance(last, ToolMessage):
            return AIMessage(
                content=f"Here is what I found: {last.content}"
            )

        text = last.content if isinstance(last, HumanMessage) else ""
        text = text if isinstance(text, str) else str(text)

        # Extract a member ID when provided.
        member_match = re.search(
            r"\b[A-Z]{1,5}\d{3,6}\b",
            text,
            re.I,
        )

        member_id = (
            member_match.group(0).upper()
            if member_match
            else None
        )

        # Handle fine balance and fine record lookups.
        fine_question = re.search(
            r"\b(fine|fines|fine balance|outstanding amount|"
            r"fine amount|fine records|fine status)\b",
            text,
            re.I,
        )

        if fine_question:
            if not member_id:
                return AIMessage(
                    content=(
                        "Please provide your member ID so I can "
                        "check your actual library fine records."
                    )
                )

            return _call(
                "get_member_fines",
                {"member_id": member_id},
            )

        # Handle member loans and book due-date questions.
        loan_question = re.search(
            r"\b(due date|due dates|currently issued|"
            r"current loans|loans|loan records|"
            r"borrowed books|my loans|overdue books|"
            r"books issued)\b",
            text,
            re.I,
        )

        if loan_question:
            if not member_id:
                return AIMessage(
                    content=(
                        "Please provide your member ID so I can "
                        "check your current loans and due dates."
                    )
                )

            return _call(
                "get_member_loans",
                {"member_id": member_id},
            )

        # Handle personal renewal history and status.
        renewal_question = re.search(
            r"\b(renewal|renewals)\b",
            text,
            re.I,
        )

        personal_renewal = re.search(
            r"\b(my|mine|our)\b.*\b(renewal|renewals)\b"
            r"|\b(renewal|renewals)\b.*"
            r"\b(history|records|status|requests)\b"
            r"|\b(check|show|view|get|list)\s+"
            r"(?:my\s+)?renewals?\b",
            text,
            re.I,
        )

        # An explicit member ID plus a renewal question is
        # also treated as a personal renewal lookup.
        if renewal_question and (personal_renewal or member_id):
            if not member_id:
                return AIMessage(
                    content=(
                        "Please provide your member ID so I can "
                        "check your library renewal records."
                    )
                )

            return _call(
                "get_member_renewals",
                {"member_id": member_id},
            )

        # Handle syllabus and topic searches before course searches.
        syllabus_question = re.search(
            r"\b(syllabus|syllabi|syllabus topics?|topics?)\b",
            text,
            re.I,
        )

        if syllabus_question:
            return _call(
                "search_syllabus_topics",
                {"query": text},
            )

        # Handle course, department, and semester searches.
        course_question = re.search(
            r"\b(courses?|departments?|semesters?)\b",
            text,
            re.I,
        )

        if course_question:
            return _call(
                "search_courses",
                {"query": text},
            )

        # Handle explicit messaging before policy detection.
        sent = re.search(
            r"(?:send|message)\s+(\w+)\s*[:,-]\s*(.+)",
            text,
            re.I,
        )

        if sent:
            return _call(
                "send_message",
                {
                    "to": sent.group(1),
                    "text": sent.group(2).strip(),
                },
            )

        # Handle library policy and document questions.
        policy_question = re.search(
            r"\b(borrow|borrowed|books|book|library|"
            r"membership|member|overdue|renewal|renew|"
            r"lost|damaged|rules|policy)\b",
            text,
            re.I,
        )

        if policy_question:
            return _call(
                "search_documents",
                {"query": text},
            )

        # Handle catalogue and record lookup.
        found = re.search(
            r"(?:find|look ?up|search)\s+(.+)",
            text,
            re.I,
        )

        if found:
            return _call(
                "lookup_record",
                {"query": found.group(1).strip(" .?!")},
            )

        return AIMessage(
            content=(
                "I can look up records ('find <name or city>'), "
                "check member fines, loans, and renewal history, "
                "search courses and syllabus topics, search "
                "library policies, or send a message "
                "('send <name>: <text>')."
            )
        )

    def with_structured_output(self, schema):
        """Provide structured output support for offline testing."""

        class OfflineStructuredLLM:

            def invoke(self, messages):
                last = messages[-1]
                content = getattr(last, "content", "")

                if not isinstance(content, str):
                    content = str(content)

                return schema(
                    status="info",
                    message=content or "No message provided.",
                )

        return OfflineStructuredLLM()


def _call(name: str, args: dict) -> AIMessage:
    """Create a simulated LangChain tool call."""

    return AIMessage(
        content="",
        tool_calls=[
            {
                "name": name,
                "args": args,
                "id": f"call_{uuid.uuid4().hex[:8]}",
            }
        ],
    )


def get_llm():
    """Return the configured LLM or offline fallback."""

    model = os.getenv("LLM_MODEL", "").strip()

    if not model:
        return OfflineLLM()

    from langchain.chat_models import init_chat_model

    return init_chat_model(model, temperature=0)


def get_structured_llm(schema):
    """Return an LLM configured for structured Pydantic output."""

    model = get_llm()

    return model.with_structured_output(schema)
