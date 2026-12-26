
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


# Fine lookup tests

def test_get_member_fines_returns_fine_records_and_totals(
    use_test_database,
    library_db,
):
    """Verify fine records and totals for a member with fines."""

    with sqlite3.connect(library_db) as conn:
        row = conn.execute(
            """
            SELECT student_id
            FROM fines
            JOIN borrow_records USING (borrow_id)
            LIMIT 1
            """
        ).fetchone()

    assert row is not None, "Expected at least one fine in test data"

    member_id = row[0]

    result = json.loads(
        library_tools.get_member_fines.invoke(
            {"member_id": member_id}
        )
    )

    assert result["member_id"] == member_id
    assert result["fines"]
    assert result["total_fines_inr"] >= 0
    assert result["paid_amount_inr"] >= 0
    assert result["pending_amount_inr"] >= 0

    assert (
        result["total_fines_inr"]
        == result["paid_amount_inr"] + result["pending_amount_inr"]
    )

    assert "fine_id" in result["fines"][0]
    assert "amount_inr" in result["fines"][0]
    assert "payment_status" in result["fines"][0]


def test_get_member_fines_member_without_fines_returns_zero_totals(
    use_test_database,
    library_db,
):
    """Verify a member without fines receives zero totals."""

    with sqlite3.connect(library_db) as conn:
        row = conn.execute(
            """
            SELECT s.student_id
            FROM students s
            LEFT JOIN borrow_records b
                ON s.student_id = b.student_id
            LEFT JOIN fines f
                ON b.borrow_id = f.borrow_id
            WHERE f.fine_id IS NULL
            LIMIT 1
            """
        ).fetchone()

    assert row is not None, "Expected a member without fines"

    result = json.loads(
        library_tools.get_member_fines.invoke(
            {"member_id": row[0]}
        )
    )

    assert result["member_id"] == row[0]
    assert result["fines"] == []
    assert result["total_fines_inr"] == 0
    assert result["paid_amount_inr"] == 0
    assert result["pending_amount_inr"] == 0


def test_get_member_fines_unknown_member_returns_friendly_message(
    use_test_database,
):
    result = library_tools.get_member_fines.invoke(
        {"member_id": "INVALID999"}
    )

    assert "No member found" in result


def test_get_member_fines_empty_id_returns_friendly_message(
    use_test_database,
):
    result = library_tools.get_member_fines.invoke(
        {"member_id": "  "}
    )

    assert "Please provide" in result


def test_get_member_fines_non_string_id_returns_friendly_message():
    result = library_tools.get_member_fines.func(123)

    assert "valid member ID" in result


def test_get_member_fines_database_failure_returns_safe_message(
    monkeypatch,
    caplog,
):
    def failing_connection():
        raise sqlite3.OperationalError("Database unavailable")

    monkeypatch.setattr(
        library_tools,
        "get_connection",
        failing_connection,
    )

    with caplog.at_level("ERROR"):
        result = library_tools.get_member_fines.invoke(
            {"member_id": "S0185"}
        )

    assert "couldn't retrieve" in result
    assert "Member fine lookup failed" in caplog.text


# Renewal lookup tests

def test_get_member_renewals_returns_renewal_records(
    use_test_database,
    library_db,
):
    """Verify renewal records and their expected fields."""

    with sqlite3.connect(library_db) as conn:
        row = conn.execute(
            """
            SELECT br.student_id
            FROM renewals r
            JOIN borrow_records br
                ON r.borrow_id = br.borrow_id
            LIMIT 1
            """
        ).fetchone()

    assert row is not None, "Expected at least one renewal in test data"

    member_id = row[0]

    result = json.loads(
        library_tools.get_member_renewals.invoke(
            {"member_id": member_id}
        )
    )

    assert result["member_id"] == member_id
    assert result["total_renewals"] > 0
    assert result["renewals"]

    renewal = result["renewals"][0]

    assert "renewal_id" in renewal
    assert "borrow_id" in renewal
    assert "title" in renewal
    assert "request_date" in renewal
    assert "new_due_date" in renewal
    assert "status" in renewal


def test_get_member_renewals_member_without_renewals(
    use_test_database,
    library_db,
):
    """Verify a member without renewals receives an empty result."""

    with sqlite3.connect(library_db) as conn:
        row = conn.execute(
            """
            SELECT s.student_id
            FROM students s
            WHERE NOT EXISTS (
                SELECT 1
                FROM borrow_records br
                JOIN renewals r
                    ON br.borrow_id = r.borrow_id
                WHERE br.student_id = s.student_id
            )
            LIMIT 1
            """
        ).fetchone()

    assert row is not None, "Expected a member without renewals"

    result = json.loads(
        library_tools.get_member_renewals.invoke(
            {"member_id": row[0]}
        )
    )

    assert result["member_id"] == row[0]
    assert result["total_renewals"] == 0
    assert result["renewals"] == []
    assert result["message"] == "No renewal records found."


def test_get_member_renewals_unknown_member_returns_friendly_message(
    use_test_database,
):
    result = library_tools.get_member_renewals.invoke(
        {"member_id": "INVALID999"}
    )

    assert "No member found" in result


def test_get_member_renewals_empty_id_returns_friendly_message(
    use_test_database,
):
    result = library_tools.get_member_renewals.invoke(
        {"member_id": "  "}
    )

    assert "Please provide" in result


def test_get_member_renewals_non_string_id_returns_friendly_message():
    result = library_tools.get_member_renewals.func(123)

    assert "valid member ID" in result


def test_get_member_renewals_database_failure_returns_safe_message(
    monkeypatch,
    caplog,
):
    def failing_connection():
        raise sqlite3.OperationalError("Database unavailable")

    monkeypatch.setattr(
        library_tools,
        "get_connection",
        failing_connection,
    )

    with caplog.at_level("ERROR"):
        result = library_tools.get_member_renewals.invoke(
            {"member_id": "S0185"}
        )

    assert "couldn't retrieve" in result
    assert "Member renewal lookup failed" in caplog.text


# Academic course search tests

def test_search_courses_finds_existing_course(
    use_test_database,
    library_db,
):
    """Verify course search returns matching course details."""

    with sqlite3.connect(library_db) as conn:
        row = conn.execute(
            "SELECT course_name FROM courses LIMIT 1"
        ).fetchone()

    assert row is not None

    course_name = row[0]

    result = json.loads(
        library_tools.search_courses.invoke(
            {"query": course_name}
        )
    )

    assert result
    assert any(
        course["course_name"] == course_name
        for course in result
    )
    assert "course_id" in result[0]
    assert "department" in result[0]
    assert "semester" in result[0]


def test_search_courses_finds_by_department(use_test_database):
    """Verify courses can be searched by department."""

    result = json.loads(
        library_tools.search_courses.invoke(
            {"query": "Computer Science"}
        )
    )

    assert result
    assert all(
        course["department"] == "Computer Science"
        for course in result
    )


def test_search_courses_no_matches_returns_friendly_message(
    use_test_database,
):
    result = library_tools.search_courses.invoke(
        {"query": "Nonexistent Course XYZ 98765"}
    )

    assert "No courses found" in result


def test_search_courses_empty_query_returns_friendly_message(
    use_test_database,
):
    result = library_tools.search_courses.invoke({"query": "  "})

    assert "Please enter" in result


def test_search_courses_non_string_query_returns_friendly_message():
    result = library_tools.search_courses.func(123)

    assert "valid course name or department" in result.lower()


def test_search_courses_database_failure_returns_safe_message(
    monkeypatch,
    caplog,
):
    def failing_connection():
        raise sqlite3.OperationalError("Database unavailable")

    monkeypatch.setattr(
        library_tools,
        "get_connection",
        failing_connection,
    )

    with caplog.at_level("ERROR"):
        result = library_tools.search_courses.invoke(
            {"query": "Computer Science"}
        )

    assert "couldn't search courses" in result
    assert "Course search failed" in caplog.text


# Academic syllabus topic search tests

def test_search_syllabus_topics_finds_existing_topic(
    use_test_database,
    library_db,
):
    """Verify topic search returns syllabus and course details."""

    with sqlite3.connect(library_db) as conn:
        row = conn.execute(
            "SELECT topic_name FROM syllabus_topics LIMIT 1"
        ).fetchone()

    assert row is not None

    topic_name = row[0]

    result = json.loads(
        library_tools.search_syllabus_topics.invoke(
            {"query": topic_name}
        )
    )

    assert result
    assert any(
        topic["topic_name"] == topic_name
        for topic in result
    )

    expected_fields = {
        "topic_id",
        "course_id",
        "course_name",
        "topic_name",
        "subject",
        "department",
        "semester",
    }

    assert expected_fields.issubset(result[0].keys())


def test_search_syllabus_topics_finds_by_course_name(
    use_test_database,
):
    """Verify syllabus topics can be searched by course name."""

    result = json.loads(
        library_tools.search_syllabus_topics.invoke(
            {"query": "Computer Science"}
        )
    )

    assert result

    assert any(
        topic["course_name"] == "Computer Science"
        for topic in result
    )

    assert all(
        "course_name" in topic
        and "topic_name" in topic
        for topic in result
    )


def test_search_syllabus_topics_no_matches_returns_friendly_message(
    use_test_database,
):
    result = library_tools.search_syllabus_topics.invoke(
        {"query": "Nonexistent Topic XYZ 98765"}
    )

    assert "No syllabus topics found" in result


def test_search_syllabus_topics_empty_query_returns_friendly_message(
    use_test_database,
):
    result = library_tools.search_syllabus_topics.invoke(
        {"query": "  "}
    )

    assert "Please enter" in result


def test_search_syllabus_topics_non_string_query_returns_friendly_message():
    result = library_tools.search_syllabus_topics.func(123)

    assert "valid syllabus topic or subject" in result.lower()


def test_search_syllabus_topics_database_failure_returns_safe_message(
    monkeypatch,
    caplog,
):
    def failing_connection():
        raise sqlite3.OperationalError("Database unavailable")

    monkeypatch.setattr(
        library_tools,
        "get_connection",
        failing_connection,
    )

    with caplog.at_level("ERROR"):
        result = library_tools.search_syllabus_topics.invoke(
            {"query": "Algorithms"}
        )

    assert "couldn't search syllabus topics" in result
    assert "Syllabus topic search failed" in caplog.text
