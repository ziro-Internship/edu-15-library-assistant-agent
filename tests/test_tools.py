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


# Example tool tests

def test_lookup_finds_by_city():
    hits = json.loads(lookup_record.invoke({"query": "Hyderabad"}))
    assert hits
    assert all(hit["city"] == "Hyderabad" for hit in hits)
    assert len(hits) <= 5


def test_lookup_empty_query_returns_nothing():
    assert lookup_record.invoke({"query": "  "}) == "[]"


def test_send_message_is_demo_only():
    assert "(demo)" in send_message.invoke(
        {"to": "Ravi", "text": "hello"}
    )


# Catalogue search tests

def test_search_catalogue_finds_existing_title(use_test_database, library_db):
    with sqlite3.connect(library_db) as conn:
        row = conn.execute(
            "SELECT title FROM books LIMIT 1"
        ).fetchone()

    assert row is not None
    title = row[0]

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


# Member loan tests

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

    assert row is not None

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


# Invalid input and database failure tests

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
    with sqlite3.connect(library_db) as conn:
        row = conn.execute(
            """
            SELECT student_id
            FROM fines
            JOIN borrow_records USING (borrow_id)
            LIMIT 1
            """
        ).fetchone()

    assert row is not None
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

    assert row is not None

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
    result = library_tools.get_member_fines.invoke({"member_id": "  "})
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

    monkeypatch.setattr(library_tools, "get_connection", failing_connection)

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

    assert row is not None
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

    assert row is not None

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

    monkeypatch.setattr(library_tools, "get_connection", failing_connection)

    with caplog.at_level("ERROR"):
        result = library_tools.get_member_renewals.invoke(
            {"member_id": "S0185"}
        )

    assert "couldn't retrieve" in result
    assert "Member renewal lookup failed" in caplog.text


# Academic course search tests

def test_search_courses_finds_existing_course(use_test_database, library_db):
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


def test_search_courses_no_matches_returns_friendly_message(use_test_database):
    result = library_tools.search_courses.invoke(
        {"query": "Nonexistent Course XYZ 98765"}
    )
    assert "No courses found" in result


def test_search_courses_empty_query_returns_friendly_message(use_test_database):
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

    monkeypatch.setattr(library_tools, "get_connection", failing_connection)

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


def test_search_syllabus_topics_finds_by_course_name(use_test_database):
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
        "course_name" in topic and "topic_name" in topic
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
    result = library_tools.search_syllabus_topics.invoke({"query": "  "})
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

    monkeypatch.setattr(library_tools, "get_connection", failing_connection)

    with caplog.at_level("ERROR"):
        result = library_tools.search_syllabus_topics.invoke(
            {"query": "Algorithms"}
        )

    assert "couldn't search syllabus topics" in result
    assert "Syllabus topic search failed" in caplog.text


# Day 14: Fine calculation tests

def test_compute_fine_calculates_unreturned_loan_fine(
    use_test_database,
    library_db,
):
    with sqlite3.connect(library_db) as conn:
        row = conn.execute(
            "SELECT borrow_id FROM borrow_records LIMIT 1"
        ).fetchone()

        assert row is not None
        borrow_id = row[0]

        conn.execute(
            """
            UPDATE borrow_records
            SET due_date = ?, return_date = NULL, status = ?
            WHERE borrow_id = ?
            """,
            ("2026-12-20", "overdue", borrow_id),
        )

    result = json.loads(
        library_tools.compute_fine.invoke(
            {
                "borrow_id": borrow_id,
                "as_of_date": "2026-12-23",
            }
        )
    )

    assert result["success"] is True
    assert result["overdue_days"] == 3
    assert result["rate_per_day_inr"] == 5.0
    assert result["calculated_fine_inr"] == 15.0
    assert result["rate_is_provisional"] is True


def test_compute_fine_calculates_returned_loan_fine(
    use_test_database,
    library_db,
):
    with sqlite3.connect(library_db) as conn:
        row = conn.execute(
            "SELECT borrow_id FROM borrow_records LIMIT 1"
        ).fetchone()

        assert row is not None
        borrow_id = row[0]

        conn.execute(
            """
            UPDATE borrow_records
            SET due_date = ?, return_date = ?, status = ?
            WHERE borrow_id = ?
            """,
            ("2026-12-20", "2026-12-23", "returned", borrow_id),
        )

    result = json.loads(
        library_tools.compute_fine.invoke(
            {
                "borrow_id": borrow_id,
                "as_of_date": "2026-12-27",
            }
        )
    )

    assert result["success"] is True
    assert result["overdue_days"] == 3
    assert result["calculated_fine_inr"] == 15.0


def test_compute_fine_returns_zero_when_not_overdue(
    use_test_database,
    library_db,
):
    with sqlite3.connect(library_db) as conn:
        row = conn.execute(
            "SELECT borrow_id FROM borrow_records LIMIT 1"
        ).fetchone()

        assert row is not None
        borrow_id = row[0]

        conn.execute(
            """
            UPDATE borrow_records
            SET due_date = ?, return_date = NULL, status = ?
            WHERE borrow_id = ?
            """,
            ("2026-12-24", "issued", borrow_id),
        )

    result = json.loads(
        library_tools.compute_fine.invoke(
            {
                "borrow_id": borrow_id,
                "as_of_date": "2026-12-23",
            }
        )
    )

    assert result["overdue_days"] == 0
    assert result["calculated_fine_inr"] == 0


def test_compute_fine_returns_zero_when_returned_on_due_date(
    use_test_database,
    library_db,
):
    with sqlite3.connect(library_db) as conn:
        row = conn.execute(
            "SELECT borrow_id FROM borrow_records LIMIT 1"
        ).fetchone()

        assert row is not None
        borrow_id = row[0]

        conn.execute(
            """
            UPDATE borrow_records
            SET due_date = ?, return_date = ?, status = ?
            WHERE borrow_id = ?
            """,
            ("2026-12-20", "2026-12-20", "returned", borrow_id),
        )

    result = json.loads(
        library_tools.compute_fine.invoke(
            {"borrow_id": borrow_id}
        )
    )

    assert result["overdue_days"] == 0
    assert result["calculated_fine_inr"] == 0


def test_compute_fine_returns_zero_when_returned_before_due_date(
    use_test_database,
    library_db,
):
    with sqlite3.connect(library_db) as conn:
        row = conn.execute(
            "SELECT borrow_id FROM borrow_records LIMIT 1"
        ).fetchone()

        assert row is not None
        borrow_id = row[0]

        conn.execute(
            """
            UPDATE borrow_records
            SET due_date = ?, return_date = ?, status = ?
            WHERE borrow_id = ?
            """,
            ("2026-12-24", "2026-12-23", "returned", borrow_id),
        )

    result = json.loads(
        library_tools.compute_fine.invoke(
            {
                "borrow_id": borrow_id,
                "as_of_date": "2026-12-27",
            }
        )
    )

    assert result["overdue_days"] == 0
    assert result["calculated_fine_inr"] == 0


def test_compute_fine_missing_borrow_id_returns_friendly_message(
    use_test_database,
):
    result = library_tools.compute_fine.invoke(
        {"borrow_id": "INVALID-BORROW-ID"}
    )
    assert "No loan found" in result


def test_compute_fine_empty_borrow_id_returns_friendly_message():
    result = library_tools.compute_fine.func("  ")
    assert "valid borrow ID" in result


def test_compute_fine_rejects_negative_rate():
    result = library_tools.compute_fine.func(
        "BR0001",
        rate_per_day=-5,
    )
    assert "valid non-negative fine rate" in result


def test_compute_fine_rejects_invalid_date():
    result = library_tools.compute_fine.func(
        "BR0001",
        as_of_date="invalid-date",
    )
    assert "YYYY-MM-DD" in result


def test_compute_fine_database_failure_returns_safe_message(
    monkeypatch,
    caplog,
):
    def failing_connection():
        raise sqlite3.OperationalError("Database unavailable")

    monkeypatch.setattr(library_tools, "get_connection", failing_connection)

    with caplog.at_level("ERROR"):
        result = library_tools.compute_fine.invoke(
            {
                "borrow_id": "BR0001",
                "as_of_date": "2026-12-27",
            }
        )

    assert "couldn't calculate the fine" in result
    assert "Fine calculation failed" in caplog.text


# Day 14: Renewal and reservation operation tests

def test_renew_or_reserve_successfully_renews_eligible_loan(
    use_test_database,
    library_db,
):
    """An eligible loan should receive a 14-day extension."""

    with sqlite3.connect(library_db) as conn:
        row = conn.execute(
            """
            SELECT borrow_id, student_id
            FROM borrow_records
            WHERE return_date IS NULL
            LIMIT 1
            """
        ).fetchone()

        assert row is not None

        borrow_id, member_id = row

        conn.execute(
            """
            UPDATE borrow_records
            SET due_date = ?, status = 'issued', return_date = NULL
            WHERE borrow_id = ?
            """,
            ("2026-12-30", borrow_id),
        )

    result = json.loads(
        library_tools.renew_or_reserve.invoke(
            {
                "member_id": member_id,
                "action": "renew",
                "borrow_id": borrow_id,
                "as_of_date": "2026-12-27",
            }
        )
    )

    assert result["success"] is True
    assert result["action"] == "renew"
    assert result["status"] == "approved"
    assert result["previous_due_date"] == "2026-12-30"
    assert result["new_due_date"] == "2027-01-13"

    with sqlite3.connect(library_db) as conn:
        loan = conn.execute(
            "SELECT due_date FROM borrow_records WHERE borrow_id = ?",
            (borrow_id,),
        ).fetchone()

        renewal = conn.execute(
            """
            SELECT new_due_date, status
            FROM renewals
            WHERE renewal_id = ?
            """,
            (result["renewal_id"],),
        ).fetchone()

    assert loan[0] == "2027-01-13"
    assert renewal[0] == "2027-01-13"
    assert renewal[1] == "approved"


def test_renew_or_reserve_rejects_overdue_loan(
    use_test_database,
    library_db,
):
    """Overdue loans must not be renewed."""

    with sqlite3.connect(library_db) as conn:
        row = conn.execute(
            """
            SELECT borrow_id, student_id
            FROM borrow_records
            WHERE return_date IS NULL
            LIMIT 1
            """
        ).fetchone()

        assert row is not None

        borrow_id, member_id = row

        conn.execute(
            """
            UPDATE borrow_records
            SET due_date = ?, status = 'overdue'
            WHERE borrow_id = ?
            """,
            ("2026-12-20", borrow_id),
        )

    result = library_tools.renew_or_reserve.invoke(
        {
            "member_id": member_id,
            "action": "renew",
            "borrow_id": borrow_id,
            "as_of_date": "2026-12-27",
        }
    )

    assert "overdue" in result.lower()

    with sqlite3.connect(library_db) as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM renewals WHERE borrow_id = ?",
            (borrow_id,),
        ).fetchone()[0]

    assert count == 0


def test_renew_or_reserve_rejects_renewal_when_another_student_is_waiting(
    use_test_database,
    library_db,
):
    """Renewal must be rejected when another student has a reservation."""

    with sqlite3.connect(library_db) as conn:
        row = conn.execute(
            """
            SELECT br.borrow_id, br.student_id, bc.book_id
            FROM borrow_records br
            JOIN book_copies bc ON br.copy_id = bc.copy_id
            WHERE br.return_date IS NULL
            LIMIT 1
            """
        ).fetchone()

        assert row is not None

        borrow_id, member_id, book_id = row

        other_student = conn.execute(
            """
            SELECT student_id
            FROM students
            WHERE student_id != ?
            LIMIT 1
            """,
            (member_id,),
        ).fetchone()

        assert other_student is not None

        conn.execute(
            """
            UPDATE borrow_records
            SET due_date = ?, status = 'issued'
            WHERE borrow_id = ?
            """,
            ("2026-12-30", borrow_id),
        )

        conn.execute(
            """
            INSERT INTO reservations (
                reservation_id,
                student_id,
                book_id,
                request_date,
                status
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                "TEST-WAITING-001",
                other_student[0],
                book_id,
                "2026-12-25",
                "waiting",
            ),
        )

    result = library_tools.renew_or_reserve.invoke(
        {
            "member_id": member_id,
            "action": "renew",
            "borrow_id": borrow_id,
            "as_of_date": "2026-12-27",
        }
    )

    assert "another student" in result.lower()
    assert "waiting" in result.lower()


def test_renew_or_reserve_rejects_loan_belonging_to_another_member(
    use_test_database,
    library_db,
):
    """A member cannot renew another student's loan."""

    with sqlite3.connect(library_db) as conn:
        row = conn.execute(
            """
            SELECT borrow_id, student_id
            FROM borrow_records
            WHERE return_date IS NULL
            LIMIT 1
            """
        ).fetchone()

        assert row is not None

        borrow_id, owner_id = row

        other_student = conn.execute(
            """
            SELECT student_id
            FROM students
            WHERE student_id != ?
            LIMIT 1
            """,
            (owner_id,),
        ).fetchone()

        assert other_student is not None

    result = library_tools.renew_or_reserve.invoke(
        {
            "member_id": other_student[0],
            "action": "renew",
            "borrow_id": borrow_id,
            "as_of_date": "2026-12-27",
        }
    )

    assert "No loan found" in result


def test_renew_or_reserve_successfully_reserves_unavailable_book(
    use_test_database,
    library_db,
):
    """A member can reserve a book when all copies are unavailable."""

    with sqlite3.connect(library_db) as conn:
        member = conn.execute(
            "SELECT student_id FROM students LIMIT 1"
        ).fetchone()

        book = conn.execute(
            """
            SELECT b.book_id
            FROM books b
            JOIN book_copies bc ON b.book_id = bc.book_id
            GROUP BY b.book_id
            HAVING COUNT(bc.copy_id) > 0
            LIMIT 1
            """
        ).fetchone()

        assert member is not None
        assert book is not None

        member_id = member[0]
        book_id = book[0]

        conn.execute(
            """
            UPDATE book_copies
            SET status = 'borrowed'
            WHERE book_id = ?
            """,
            (book_id,),
        )

    result = json.loads(
        library_tools.renew_or_reserve.invoke(
            {
                "member_id": member_id,
                "action": "reserve",
                "book_id": book_id,
                "as_of_date": "2026-12-27",
            }
        )
    )

    assert result["success"] is True
    assert result["action"] == "reserve"
    assert result["status"] == "waiting"
    assert result["queue_position"] == 1

    with sqlite3.connect(library_db) as conn:
        reservation = conn.execute(
            """
            SELECT student_id, book_id, status
            FROM reservations
            WHERE reservation_id = ?
            """,
            (result["reservation_id"],),
        ).fetchone()

    assert reservation is not None
    assert reservation[0] == member_id
    assert reservation[1] == book_id
    assert reservation[2] == "waiting"


def test_renew_or_reserve_rejects_reservation_when_copy_is_available(
    use_test_database,
    library_db,
):
    """Members should borrow an available copy instead of reserving it."""

    with sqlite3.connect(library_db) as conn:
        member = conn.execute(
            "SELECT student_id FROM students LIMIT 1"
        ).fetchone()

        book = conn.execute(
            """
            SELECT b.book_id
            FROM books b
            JOIN book_copies bc ON b.book_id = bc.book_id
            WHERE bc.status = 'available'
            LIMIT 1
            """
        ).fetchone()

        assert member is not None
        assert book is not None

    result = library_tools.renew_or_reserve.invoke(
        {
            "member_id": member[0],
            "action": "reserve",
            "book_id": book[0],
            "as_of_date": "2026-12-27",
        }
    )

    assert "available" in result.lower()
    assert "borrow" in result.lower()


def test_renew_or_reserve_prevents_duplicate_reservations(
    use_test_database,
    library_db,
):
    """A member cannot join the same waiting list twice."""

    with sqlite3.connect(library_db) as conn:
        member = conn.execute(
            "SELECT student_id FROM students LIMIT 1"
        ).fetchone()

        book = conn.execute(
            """
            SELECT b.book_id
            FROM books b
            JOIN book_copies bc ON b.book_id = bc.book_id
            GROUP BY b.book_id
            HAVING COUNT(bc.copy_id) > 0
            LIMIT 1
            """
        ).fetchone()

        assert member is not None
        assert book is not None

        member_id = member[0]
        book_id = book[0]

        conn.execute(
            """
            UPDATE book_copies
            SET status = 'borrowed'
            WHERE book_id = ?
            """,
            (book_id,),
        )

    arguments = {
        "member_id": member_id,
        "action": "reserve",
        "book_id": book_id,
        "as_of_date": "2026-12-27",
    }

    first_result = library_tools.renew_or_reserve.invoke(arguments)
    assert json.loads(first_result)["success"] is True

    second_result = library_tools.renew_or_reserve.invoke(arguments)

    assert "already have an active reservation" in second_result.lower()


def test_renew_or_reserve_rejects_unknown_member(use_test_database):
    result = library_tools.renew_or_reserve.invoke(
        {
            "member_id": "INVALID999",
            "action": "reserve",
            "book_id": "BK0001",
        }
    )

    assert "No member found" in result


def test_renew_or_reserve_rejects_unknown_book(
    use_test_database,
    library_db,
):
    """An unknown book ID must not create a reservation."""

    with sqlite3.connect(library_db) as conn:
        member = conn.execute(
            "SELECT student_id FROM students LIMIT 1"
        ).fetchone()

    assert member is not None

    result = library_tools.renew_or_reserve.invoke(
        {
            "member_id": member[0],
            "action": "reserve",
            "book_id": "INVALID-BOOK-ID",
            "as_of_date": "2026-12-27",
        }
    )

    assert "No book found" in result