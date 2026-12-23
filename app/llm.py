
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

        # Handle library policy and document questions.
        policy_question = re.search(
            r"\b(borrow|borrowed|books|book|library|"
            r"membership|member|fine|fines|overdue|"
            r"renewal|renew|lost|damaged|rules|policy)\b",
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

        # Handle messaging requests.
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

        return AIMessage(
            content=(
                "I can look up records ('find <name or city>'), "
                "search library policies, or send a message "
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
