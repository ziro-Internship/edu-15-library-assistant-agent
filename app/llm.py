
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
        """Generate a response or simulate an appropriate tool call."""

        last = messages[-1]

        if isinstance(last, ToolMessage):
            return AIMessage(
                content=f"Here is what I found: {last.content}"
            )

        text = last.content if isinstance(last, HumanMessage) else ""
        text = text if isinstance(text, str) else str(text)
        normalized = text.lower()

        # Extract identifiers.
        member_match = re.search(
            r"\b[A-Z]{1,12}\d{3,8}\b",
            text,
            re.I,
        )
        member_id = (
            member_match.group(0).upper()
            if member_match
            else None
        )

        borrow_match = re.search(
            r"\bBR\d{3,8}\b",
            text,
            re.I,
        )
        borrow_id = (
            borrow_match.group(0).upper()
            if borrow_match
            else None
        )

        book_match = re.search(
            r"\bB\d{3,8}\b",
            text,
            re.I,
        )
        book_id = (
            book_match.group(0).upper()
            if book_match
            else None
        )

        # 1. Messaging requests must be handled early.
        sent = re.search(
            r"\bsend\s+([A-Za-z][A-Za-z0-9_-]*)\s*:\s*(.+)",
            text,
            re.I,
        )

        if not sent:
            sent = re.search(
                r"\bsend\s+([A-Za-z][A-Za-z0-9_-]*)\s+"
                r"(?:a\s+)?message\s+"
                r"(?:saying|that says)\s+(.+)",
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

        # 2. Explicit payment requests.
        payment_match = re.search(
            r"\bpayment\s+of\s+(\d+(?:\.\d+)?)\s*"
            r"(?:INR|rupees?|rs\.?)?\b",
            text,
            re.I,
        )

        if re.search(
            r"\b(process|make|pay)\b.*\bpayment\b",
            normalized,
        ):
            if not member_id:
                return AIMessage(
                    content=(
                        "Please provide your member ID before "
                        "processing a payment."
                    )
                )

            if not payment_match:
                return AIMessage(
                    content="Please specify the payment amount."
                )

            return _call(
                "process_payment",
                {
                    "member_id": member_id,
                    "amount": float(payment_match.group(1)),
                },
            )

        # 3. Explicit reminder requests.
        if re.search(
            r"\b(create|set|schedule|make)\b.*\breminder\b",
            normalized,
        ):
            if not member_id:
                return AIMessage(
                    content=(
                        "Please provide the member ID for the reminder."
                    )
                )

            date_match = re.search(
                r"\b\d{4}-\d{2}-\d{2}\b",
                text,
            )

            if not date_match:
                return AIMessage(
                    content=(
                        "Please provide the reminder date in "
                        "YYYY-MM-DD format."
                    )
                )

            event = re.sub(
                r"^\s*(create|set|schedule|make)\s+"
                r"(?:a\s+)?reminder\s+(?:for|about|to)\s*",
                "",
                text,
                flags=re.I,
            )

            event = re.sub(
                r"\bfor\s+member\s+[A-Z]{1,12}\d{3,8}\b",
                "",
                event,
                flags=re.I,
            ).strip(" .,")

            event = re.sub(
                r"\bon\s+\d{4}-\d{2}-\d{2}\b",
                "",
                event,
                flags=re.I,
            ).strip(" .,")

            return _call(
                "create_reminder",
                {
                    "member_id": member_id,
                    "event": event or "Library return reminder",
                    "due_date": date_match.group(0),
                },
            )

        # 4. Explicit document retrieval.
        if re.search(
            r"\b(retrieve|get|open)\b.*\bdocument\b"
            r"|\bpolicy document\b",
            normalized,
        ):
            if "borrow" in normalized:
                document_name = "borrowing_policy"
            elif "membership" in normalized:
                document_name = "membership_policy"
            else:
                document_name = "library_rules"

            return _call(
                "get_document",
                {"document_name": document_name},
            )

        # 5. Explicit document searches.
        if re.search(
            r"\b(search|find)\b.*\bdocuments?\b",
            normalized,
        ):
            return _call(
                "search_documents",
                {"query": text},
            )

        # 6. Explicit catalogue searches.
        catalogue_request = re.search(
            r"\b(catalogue|catalog)\b"
            r"|\b(find|show|search)\b.*"
            r"\bbooks?\b.*\b(written by|about|called|titled)\b"
            r"|\bbooks?\b.*\b(written by|about|called|titled)\b",
            normalized,
        )

        if catalogue_request:
            return _call(
                "search_catalogue",
                {"query": text},
            )

        # 7. Fine calculation for a specific loan.
        if borrow_id and re.search(
            r"\b(calculate|compute|work out)\b.*\bfine\b"
            r"|\bfine\b.*\b(loan|borrow)\b",
            normalized,
        ):
            return _call(
                "compute_fine",
                {"borrow_id": borrow_id},
            )

        # 8. Personal renewal history.
        renewal_history = re.search(
            r"\b(history|records|status)\b.*\brenewals?\b"
            r"|\brenewals?\b.*\b(history|records|status)\b"
            r"|\bshow\b.*\brenewal history\b",
            normalized,
        )

        if renewal_history:
            if not member_id:
                return AIMessage(
                    content=(
                        "Please provide your member ID to check "
                        "renewal history."
                    )
                )

            return _call(
                "get_member_renewals",
                {"member_id": member_id},
            )

        # 9. General library-policy questions.
        policy_question = re.search(
            r"\b(library rules|borrowing rules|borrowing policy|"
            r"renewal rules|renewal policy|membership policy|"
            r"library policy|how many books can i borrow|"
            r"how long can i borrow|rules students must follow|"
            r"what are the rules|overdue books policy)\b",
            normalized,
        )

        if policy_question:
            return _call(
                "search_documents",
                {"query": text},
            )

        # 10. Renew an existing loan.
        if re.search(r"\b(renew|extend)\b", normalized):
            if not member_id:
                return AIMessage(
                    content=(
                        "Please provide your member ID before "
                        "requesting a renewal."
                    )
                )

            if not borrow_id:
                return AIMessage(
                    content=(
                        "Please provide the loan ID, such as BR0001, "
                        "to renew the book."
                    )
                )

            return _call(
                "renew_or_reserve",
                {
                    "member_id": member_id,
                    "action": "renew",
                    "borrow_id": borrow_id,
                },
            )

        # 11. Reserve a book.
        if re.search(r"\b(reserve|reservation)\b", normalized):
            if not member_id:
                return AIMessage(
                    content=(
                        "Please provide your member ID to reserve a book."
                    )
                )

            if not book_id:
                return AIMessage(
                    content=(
                        "Please provide the book ID, such as B0001, "
                        "to reserve it."
                    )
                )

            return _call(
                "renew_or_reserve",
                {
                    "member_id": member_id,
                    "action": "reserve",
                    "book_id": book_id,
                },
            )

        # 12. Member fine lookup.
        if re.search(
            r"\b(fines?|fine balance|outstanding amount|"
            r"fine amount|fine records|fine status)\b",
            normalized,
        ):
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

        # 13. Member loan lookup.
        if re.search(
            r"\b(due dates?|currently issued|current loans|"
            r"loan records|borrowed books|my loans|"
            r"overdue books|books issued|show.*\bloans?)\b",
            normalized,
        ):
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

        # 14. Syllabus topics before general course searches.
        if re.search(
            r"\b(syllabus|syllabi|syllabus topics?|topics?)\b",
            normalized,
        ):
            return _call(
                "search_syllabus_topics",
                {"query": text},
            )

        # 15. Course and department searches.
        if re.search(
            r"\b(courses?|departments?|semesters?)\b",
            normalized,
        ):
            return _call(
                "search_courses",
                {"query": text},
            )

        # 16. Generic record lookup.
        found = re.search(
            r"^\s*(?:find|look\s*up|lookup|search)\s+(.+)",
            text,
            re.I,
        )

        if found:
            query = found.group(1).strip(" .?!")

            if query:
                return _call(
                    "lookup_record",
                    {"query": query},
                )

        # 17. Clarification for vague book requests.
        if re.search(r"\b(book|books)\b", normalized):
            return AIMessage(
                content=(
                    "I can help you find a book. "
                    "Please provide its title, author, or subject."
                )
            )

        if re.search(
            r"\b(find something|help me find|"
            r"help me with the library)\b",
            normalized,
        ):
            return AIMessage(
                content=(
                    "I can help you find a book. "
                    "Please provide its title, author, or subject."
                )
            )

        # 18. Greeting and general fallback.
        if re.search(
            r"\b(hello|hi|hey|good morning|good afternoon)\b",
            normalized,
        ):
            return AIMessage(
                content=(
                    "Hello! I can look up library records, search the "
                    "catalogue, check fines and loans, view renewal history, "
                    "find syllabus topics and courses, and explain library "
                    "policies. How can I help you?"
                )
            )

        return AIMessage(
            content=(
                "I can look up records, search the catalogue, check "
                "member fines and loans, calculate fines, renew books, "
                "reserve books, retrieve renewal history, search courses "
                "and syllabus topics, find library policies, send "
                "messages, process payments, or create reminders."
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
