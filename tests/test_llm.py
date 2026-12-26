
"""Tests for OfflineLLM natural-language tool routing."""

import pytest

from langchain_core.messages import HumanMessage

from app.llm import OfflineLLM


@pytest.fixture
def llm():
    return OfflineLLM()


def get_tool_call(llm, message):
    """Return the simulated tool call from an offline LLM response."""

    response = llm.invoke([HumanMessage(content=message)])

    assert response.tool_calls, (
        f"Expected a tool call for: {message}"
    )

    return response.tool_calls[0]


# Fine lookup routing

def test_routes_fine_lookup_with_member_id(llm):
    call = get_tool_call(
        llm,
        "Check my fines for STU001",
    )

    assert call["name"] == "get_member_fines"
    assert call["args"] == {"member_id": "STU001"}


def test_asks_for_member_id_for_fine_lookup(llm):
    response = llm.invoke(
        [HumanMessage(content="Check my fine balance")]
    )

    assert "member ID" in response.content


# Loan lookup routing

def test_routes_loan_lookup_with_member_id(llm):
    call = get_tool_call(
        llm,
        "Show my current loans for STU001",
    )

    assert call["name"] == "get_member_loans"
    assert call["args"] == {"member_id": "STU001"}


def test_asks_for_member_id_for_loan_lookup(llm):
    response = llm.invoke(
        [HumanMessage(content="Show my borrowed books")]
    )

    assert "member ID" in response.content


# Renewal lookup routing

def test_routes_personal_renewal_history_with_member_id(llm):
    call = get_tool_call(
        llm,
        "Show my renewal history for STU001",
    )

    assert call["name"] == "get_member_renewals"
    assert call["args"] == {"member_id": "STU001"}


def test_routes_renewal_status_with_member_id(llm):
    call = get_tool_call(
        llm,
        "Check renewal status for STU001",
    )

    assert call["name"] == "get_member_renewals"
    assert call["args"] == {"member_id": "STU001"}


def test_asks_for_member_id_for_personal_renewal_lookup(llm):
    response = llm.invoke(
        [HumanMessage(content="Show my renewal history")]
    )

    assert "member ID" in response.content


def test_general_renewal_policy_uses_document_search(llm):
    call = get_tool_call(
        llm,
        "What are the library renewal rules?",
    )

    assert call["name"] == "search_documents"
    assert call["args"] == {
        "query": "What are the library renewal rules?"
    }


# Syllabus topic routing

def test_routes_syllabus_search(llm):
    call = get_tool_call(
        llm,
        "Find syllabus topics about Algorithms",
    )

    assert call["name"] == "search_syllabus_topics"
    assert call["args"] == {
        "query": "Find syllabus topics about Algorithms"
    }


def test_routes_topic_search_before_course_search(llm):
    call = get_tool_call(
        llm,
        "Find syllabus topics for Computer Science course",
    )

    assert call["name"] == "search_syllabus_topics"


# Course routing

def test_routes_course_search(llm):
    call = get_tool_call(
        llm,
        "Find courses in Computer Science",
    )

    assert call["name"] == "search_courses"
    assert call["args"] == {
        "query": "Find courses in Computer Science"
    }


def test_routes_department_search(llm):
    call = get_tool_call(
        llm,
        "Show departments",
    )

    assert call["name"] == "search_courses"


# Existing policy routing

def test_routes_library_policy_search(llm):
    call = get_tool_call(
        llm,
        "What are the library borrowing rules?",
    )

    assert call["name"] == "search_documents"


# Existing catalogue routing

def test_routes_catalogue_search(llm):
    call = get_tool_call(
        llm,
        "Find Python",
    )

    assert call["name"] == "lookup_record"
    assert call["args"] == {"query": "Python"}


# Existing messaging routing

def test_routes_message_request(llm):
    call = get_tool_call(
        llm,
        "Send Ravi: Your book is ready",
    )

    assert call["name"] == "send_message"
    assert call["args"] == {
        "to": "Ravi",
        "text": "Your book is ready",
    }


# Tool result handling

def test_returns_tool_result_to_user(llm):
    from langchain_core.messages import ToolMessage

    response = llm.invoke(
        [
            ToolMessage(
                content='{"total_renewals": 1}',
                tool_call_id="call_test",
            )
        ]
    )

    assert "Here is what I found" in response.content
    assert '{"total_renewals": 1}' in response.content


# General fallback

def test_unknown_request_returns_capabilities_message(llm):
    response = llm.invoke(
        [HumanMessage(content="Hello there")]
    )

    assert "fines" in response.content
    assert "renewal history" in response.content
    assert "syllabus topics" in response.content
