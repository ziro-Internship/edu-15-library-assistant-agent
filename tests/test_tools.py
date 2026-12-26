
"""Tests for library database and tool functionality."""

import json
import sqlite3

import pytest

from app.tools.example_tool import lookup_record, send_message
from app.tools import library_tools
from app.tools.database import build_database, get_connection


@pytest.fixture
def library_db(tmp_path):
    """Create a temporary database for library tool tests."""
    db_path = tmp_path / "test_library.db"
    build_database(db_path=db_path)
    return db_path


@pytest.fixture
def use_test_database(monkeypatch, library_db):
    """Make library tools use the temporary test database."""
    monkeypatch.setattr(
        library_tools,
        "get_connection",
        lambda: get_connection(library_db),
    )


# Existing example tool tests

def test_lookup_finds_by_city():
    hits = json.loads(lookup_record.invoke({"query": "Hyderabad"}))
    assert hits, "expected at least one record in Hyderabad"
    assert all(h["city"] == "Hyderabad" for h in hits)
    assert len(hits) <= 5


def test_lookup_empty_query_returns_nothing():
    assert lookup_record.invoke({"query": "  "}) == "[]"


def test_send_message_is_demo_only():
    assert "(demo)" in send_message.invoke({"to": "Ravi", "text": "hello"})


# Day 6: Catalogue search tests

def test_search_catalogue_finds_existing_title(use_test_database, library_db):
    with sqlite3.connect(library_db) as conn:
        title = conn.execute(
            "SELECT title FROM books LIMIT 1"
        ).fetchone()[0]

    result = json.loads(
        library_tools.search_catalogue.invoke({"query": title})
    )

    assert result
    assert any(book["title"] == title for book in result)
    assert "available_copies" in result[0]
    assert "total_copies" in result[0]


def test_search_catalogue_missing_book_returns_friendly_message(
    use_test_database,
):
    result = library_tools.search_catalogue.invoke(
        {"query": "Nonexistent Book XYZ 98765"}
    )

    assert "No books found" in result


def test_search_catalogue_empty_query_returns_friendly_message(
    use_test_database,
):
    result = library_tools.search_catalogue.invoke({"query": "  "})

    assert "Please enter" in result


# Day 6: Member loan tests

def test_get_member_loans_returns_current_loans(use_test_database, library_db):
    with sqlite3.connect(library_db) as conn:
        row = conn.execute(
            """
            SELECT student_id
            FROM borrow_records
            WHERE status IN ('issued', 'overdue')
              AND return_date IS NULL
            LIMIT 1
            """
        ).fetchone()

    assert row is not None, "Expected at least one active loan in test data"

    result = json.loads(
        library_tools.get_member_loans.invoke({"member_id": row[0]})
    )

    assert result["member_id"] == row[0]
    assert result["loans"]
    assert "title" in result["loans"][0]
    assert "due_date" in result["loans"][0]
    assert result["loans"][0]["hold_status"] == "not tracked"


def test_get_member_loans_invalid_id_returns_friendly_message(
    use_test_database,
):
    result = library_tools.get_member_loans.invoke(
        {"member_id": "INVALID999"}
    )

    assert "No member found" in result


def test_get_member_loans_empty_id_returns_friendly_message(
    use_test_database,
):
    result = library_tools.get_member_loans.invoke({"member_id": "  "})

    assert "Please provide" in result


# Day 13: Invalid input and database failure tests

def test_search_catalogue_non_string_query_returns_friendly_message():
    result = library_tools.search_catalogue.func(123)

    assert "valid book title" in result.lower()


def test_get_member_loans_non_string_id_returns_friendly_message():
    result = library_tools.get_member_loans.func(123)

    assert "valid member ID" in result


def test_search_catalogue_database_failure_returns_safe_message(
    monkeypatch,
    caplog,
):
    def failing_connection():
        raise sqlite3.OperationalError("Database unavailable")

    monkeypatch.setattr(library_tools, "get_connection", failing_connection)

    with caplog.at_level("ERROR"):
        result = library_tools.search_catalogue.invoke(
            {"query": "Python"}
        )

    assert "couldn't search" in result
    assert "Catalogue search failed" in caplog.text


def test_get_member_loans_database_failure_returns_safe_message(
    monkeypatch,
    caplog,
):
    def failing_connection():
        raise sqlite3.OperationalError("Database unavailable")

    monkeypatch.setattr(library_tools, "get_connection", failing_connection)

    with caplog.at_level("ERROR"):
        result = library_tools.get_member_loans.invoke(
            {"member_id": "STU001"}
        )

    assert "couldn't retrieve" in result
    assert "Member loan lookup failed" in caplog.text
