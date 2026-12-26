
"""Library catalogue, member-loan, fine, renewal, and academic lookup tools."""

import json
import logging

from langchain_core.tools import tool

from app.tools.database import get_connection


logger = logging.getLogger(__name__)


@tool
def search_catalogue(query: str) -> str:
    """Search books by title, author, or subject and return availability."""

    if not isinstance(query, str) or not query.strip():
        return "Please enter a valid book title, author, or subject to search."

    query = query.strip()
    search_term = f"%{query}%"

    try:
        with get_connection() as conn:
            rows = conn.execute(
                """
                SELECT
                    b.book_id,
                    b.title,
                    b.author,
                    b.subject,
                    COUNT(bc.copy_id) AS total_copies,
                    SUM(
                        CASE WHEN bc.status = 'available'
                        THEN 1 ELSE 0 END
                    ) AS available_copies
                FROM books b
                LEFT JOIN book_copies bc ON b.book_id = bc.book_id
                WHERE b.title LIKE ?
                   OR b.author LIKE ?
                   OR b.subject LIKE ?
                GROUP BY b.book_id
                ORDER BY b.title
                LIMIT 10
                """,
                (search_term, search_term, search_term),
            ).fetchall()

        if not rows:
            return f"No books found matching '{query}'."

        results = [dict(row) for row in rows]
        return json.dumps(results, ensure_ascii=False)

    except Exception:
        logger.exception("Catalogue search failed.")
        return "Sorry, I couldn't search the book catalogue right now."


@tool
def get_member_loans(member_id: str) -> str:
    """Find a member's currently issued and overdue books with due dates."""

    if not isinstance(member_id, str) or not member_id.strip():
        return "Please provide a valid member ID."

    member_id = member_id.strip()

    try:
        with get_connection() as conn:
            member = conn.execute(
                "SELECT student_id, name FROM students WHERE student_id = ?",
                (member_id,),
            ).fetchone()

            if not member:
                return f"No member found with ID '{member_id}'."

            rows = conn.execute(
                """
                SELECT
                    br.borrow_id,
                    b.title,
                    br.issue_date,
                    br.due_date,
                    br.status,
                    'not tracked' AS hold_status
                FROM borrow_records br
                JOIN book_copies bc ON br.copy_id = bc.copy_id
                JOIN books b ON bc.book_id = b.book_id
                WHERE br.student_id = ?
                  AND br.status IN ('issued', 'overdue')
                  AND br.return_date IS NULL
                ORDER BY br.due_date
                """,
                (member_id,),
            ).fetchall()

        if not rows:
            return f"No current loans found for member '{member_id}'."

        result = {
            "member_id": member["student_id"],
            "member_name": member["name"],
            "loans": [dict(row) for row in rows],
        }

        return json.dumps(result, ensure_ascii=False)

    except Exception:
        logger.exception("Member loan lookup failed.")
        return "Sorry, I couldn't retrieve the member's loans right now."


@tool
def get_member_fines(member_id: str) -> str:
    """Retrieve a member's fine records and paid and pending totals."""

    if not isinstance(member_id, str) or not member_id.strip():
        return "Please provide a valid member ID."

    member_id = member_id.strip()

    try:
        with get_connection() as conn:
            member = conn.execute(
                """
                SELECT student_id, name
                FROM students
                WHERE student_id = ?
                """,
                (member_id,),
            ).fetchone()

            if not member:
                return f"No member found with ID '{member_id}'."

            rows = conn.execute(
                """
                SELECT
                    f.fine_id,
                    f.borrow_id,
                    b.title,
                    f.amount_inr,
                    f.reason,
                    f.payment_status
                FROM fines f
                JOIN borrow_records br
                    ON f.borrow_id = br.borrow_id
                JOIN book_copies bc
                    ON br.copy_id = bc.copy_id
                JOIN books b
                    ON bc.book_id = b.book_id
                WHERE br.student_id = ?
                ORDER BY f.fine_id
                """,
                (member_id,),
            ).fetchall()

        fines = [dict(row) for row in rows]

        paid = sum(
            float(row["amount_inr"])
            for row in fines
            if row["payment_status"].lower() == "paid"
        )

        pending = sum(
            float(row["amount_inr"])
            for row in fines
            if row["payment_status"].lower() == "pending"
        )

        total = sum(float(row["amount_inr"]) for row in fines)

        result = {
            "member_id": member["student_id"],
            "member_name": member["name"],
            "total_fines_inr": round(total, 2),
            "paid_amount_inr": round(paid, 2),
            "pending_amount_inr": round(pending, 2),
            "fines": fines,
        }

        if not fines:
            result["message"] = "No fine records found."

        return json.dumps(result, ensure_ascii=False)

    except Exception:
        logger.exception("Member fine lookup failed.")
        return "Sorry, I couldn't retrieve the member's fines right now."


@tool
def get_member_renewals(member_id: str) -> str:
    """Retrieve a member's book renewal history and updated due dates."""

    if not isinstance(member_id, str) or not member_id.strip():
        return "Please provide a valid member ID."

    member_id = member_id.strip()

    try:
        with get_connection() as conn:
            member = conn.execute(
                """
                SELECT student_id, name
                FROM students
                WHERE student_id = ?
                """,
                (member_id,),
            ).fetchone()

            if not member:
                return f"No member found with ID '{member_id}'."

            rows = conn.execute(
                """
                SELECT
                    r.renewal_id,
                    r.borrow_id,
                    b.title,
                    r.request_date,
                    r.new_due_date,
                    r.status
                FROM renewals r
                JOIN borrow_records br
                    ON r.borrow_id = br.borrow_id
                JOIN book_copies bc
                    ON br.copy_id = bc.copy_id
                JOIN books b
                    ON bc.book_id = b.book_id
                WHERE br.student_id = ?
                ORDER BY r.request_date DESC
                """,
                (member_id,),
            ).fetchall()

        renewals = [dict(row) for row in rows]

        result = {
            "member_id": member["student_id"],
            "member_name": member["name"],
            "total_renewals": len(renewals),
            "renewals": renewals,
        }

        if not renewals:
            result["message"] = "No renewal records found."

        return json.dumps(result, ensure_ascii=False)

    except Exception:
        logger.exception("Member renewal lookup failed.")
        return "Sorry, I couldn't retrieve the member's renewals right now."


@tool
def search_courses(query: str) -> str:
    """Search courses by course name or department."""

    if not isinstance(query, str) or not query.strip():
        return "Please enter a valid course name or department to search."

    query = query.strip()
    search_term = f"%{query}%"

    try:
        with get_connection() as conn:
            rows = conn.execute(
                """
                SELECT
                    course_id,
                    course_name,
                    department,
                    semester
                FROM courses
                WHERE course_name LIKE ?
                   OR department LIKE ?
                ORDER BY course_name
                LIMIT 20
                """,
                (search_term, search_term),
            ).fetchall()

        if not rows:
            return f"No courses found matching '{query}'."

        return json.dumps(
            [dict(row) for row in rows],
            ensure_ascii=False,
        )

    except Exception:
        logger.exception("Course search failed.")
        return "Sorry, I couldn't search courses right now."


@tool
def search_syllabus_topics(query: str) -> str:
    """Search syllabus topics by topic name, subject, or course name."""

    if not isinstance(query, str) or not query.strip():
        return "Please enter a valid syllabus topic or subject to search."

    query = query.strip()
    search_term = f"%{query}%"

    try:
        with get_connection() as conn:
            rows = conn.execute(
                """
                SELECT
                    st.topic_id,
                    st.course_id,
                    c.course_name,
                    st.topic_name,
                    st.subject,
                    c.department,
                    c.semester
                FROM syllabus_topics st
                JOIN courses c
                    ON st.course_id = c.course_id
                WHERE st.topic_name LIKE ?
                   OR st.subject LIKE ?
                   OR c.course_name LIKE ?
                ORDER BY c.course_name, st.topic_name
                LIMIT 50
                """,
                (search_term, search_term, search_term),
            ).fetchall()

        if not rows:
            return f"No syllabus topics found matching '{query}'."

        return json.dumps(
            [dict(row) for row in rows],
            ensure_ascii=False,
        )

    except Exception:
        logger.exception("Syllabus topic search failed.")
        return "Sorry, I couldn't search syllabus topics right now."
