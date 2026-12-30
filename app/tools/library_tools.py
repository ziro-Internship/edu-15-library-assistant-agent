
"""Library catalogue, member-loan, fine, renewal, and academic lookup tools."""

import json
import logging
from datetime import date, timedelta
from uuid import uuid4

from langchain_core.tools import tool

from app.client_config import load_client_config
from app.tools.database import get_connection


logger = logging.getLogger(__name__)


@tool
def search_catalogue(query: str) -> str:
    """Search books by ID, title, author, or subject and return availability."""

    if not isinstance(query, str) or not query.strip():
        return (
            "Please enter a valid book title, author, or subject "
            "(or book ID) to search."
        )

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
                WHERE UPPER(b.book_id) = UPPER(?)
                   OR b.title LIKE ?
                   OR b.author LIKE ?
                   OR b.subject LIKE ?
                GROUP BY b.book_id
                ORDER BY b.title
                LIMIT 10
                """,
                (query, search_term, search_term, search_term),
            ).fetchall()

        if not rows:
            return f"No books found matching '{query}'."

        return json.dumps(
            [dict(row) for row in rows],
            ensure_ascii=False,
        )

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


@tool
def compute_fine(
    borrow_id: str,
    rate_per_day: float | None = None,
    as_of_date: str = "",
) -> str:
    """Calculate an overdue fine using the active client's configured rate.

    If rate_per_day is omitted, the rate is loaded from config/client.yaml.
    An explicit rate remains supported for backward compatibility with
    existing direct tool callers.
    """

    if not isinstance(borrow_id, str) or not borrow_id.strip():
        return "Please provide a valid borrow ID."

    try:
        client_config = load_client_config()
        configured_rate = client_config["policies"]["fine_per_day"]
        currency = client_config["policies"]["currency"]
    except (FileNotFoundError, ValueError, KeyError) as exc:
        logger.exception("Client fine configuration could not be loaded.")
        return (
            "Fine calculation unavailable because client configuration "
            f"is invalid: {exc}"
        )

    if rate_per_day is None:
        rate_per_day = configured_rate

    if (
        isinstance(rate_per_day, bool)
        or not isinstance(rate_per_day, (int, float))
        or rate_per_day < 0
    ):
        return "Please provide a valid non-negative fine rate."

    if not isinstance(as_of_date, str):
        return "Invalid calculation date. Use YYYY-MM-DD format."

    try:
        calculation_date = (
            date.fromisoformat(as_of_date)
            if as_of_date.strip()
            else date.today()
        )
    except ValueError:
        return "Invalid calculation date. Use YYYY-MM-DD format."

    try:
        with get_connection() as conn:
            loan = conn.execute(
                """
                SELECT
                    borrow_id,
                    student_id,
                    due_date,
                    return_date,
                    status
                FROM borrow_records
                WHERE borrow_id = ?
                """,
                (borrow_id.strip(),),
            ).fetchone()

        if not loan:
            return f"No loan found with ID '{borrow_id}'."

        try:
            due_date = date.fromisoformat(loan["due_date"])
            return_date = (
                date.fromisoformat(loan["return_date"])
                if loan["return_date"]
                else None
            )
        except (ValueError, TypeError):
            return "The loan contains an invalid date."

        if return_date and return_date < due_date:
            overdue_days = 0
        else:
            end_date = return_date or calculation_date

            if end_date < due_date:
                overdue_days = 0
            else:
                overdue_days = (end_date - due_date).days

        amount = round(overdue_days * rate_per_day, 2)

        return json.dumps(
            {
                "success": True,
                "borrow_id": loan["borrow_id"],
                "student_id": loan["student_id"],
                "due_date": due_date.isoformat(),
                "return_date": (
                    return_date.isoformat() if return_date else None
                ),
                "overdue_days": overdue_days,
                "currency": currency,
                "rate_per_day": rate_per_day,
                "calculated_fine": amount,
                "rate_per_day_inr": rate_per_day,
                "calculated_fine_inr": amount,
                "rate_is_provisional": True,
            },
            ensure_ascii=False,
        )

    except Exception:
        logger.exception("Fine calculation failed.")
        return "Sorry, I couldn't calculate the fine right now."


def resolve_active_borrow_id(member_id: str, book_id: str) -> str:
    """Resolve a member and book ID to exactly one active borrow ID.

    This is a read-only helper. It never modifies the database.
    """

    if not isinstance(member_id, str) or not member_id.strip():
        return "Please provide a valid member ID."

    if not isinstance(book_id, str) or not book_id.strip():
        return "Please provide a valid book ID."

    member_id = member_id.strip()
    book_id = book_id.strip()

    try:
        with get_connection() as conn:
            rows = conn.execute(
                """
                SELECT br.borrow_id
                FROM borrow_records br
                JOIN book_copies bc
                    ON br.copy_id = bc.copy_id
                WHERE br.student_id = ?
                  AND UPPER(bc.book_id) = UPPER(?)
                  AND br.return_date IS NULL
                  AND LOWER(br.status) IN ('issued', 'overdue')
                ORDER BY br.borrow_id
                """,
                (member_id, book_id),
            ).fetchall()

        if not rows:
            return (
                f"No active loan found for member '{member_id}' "
                f"and book '{book_id}'."
            )

        if len(rows) > 1:
            return (
                f"Multiple active loans were found for member "
                f"'{member_id}' and book '{book_id}'. "
                "Please provide the borrow ID."
            )

        return rows[0]["borrow_id"]

    except Exception:
        logger.exception("Active borrow ID lookup failed.")
        return "Sorry, I couldn't look up the active loan right now."


def validate_renewal(
    member_id: str,
    borrow_id: str,
    as_of_date: str = "",
) -> str | None:
    """Read-only validation of a renewal before human approval.

    Returns None when the loan is eligible.
    Returns an error message when the renewal must be rejected.

    This function never inserts or updates database records.
    """

    if not isinstance(member_id, str) or not member_id.strip():
        return "Please provide a valid member ID."

    if not isinstance(borrow_id, str) or not borrow_id.strip():
        return "Please provide a valid borrow ID for renewal."

    if not isinstance(as_of_date, str):
        return "Invalid date. Use YYYY-MM-DD format."

    try:
        request_date = (
            date.fromisoformat(as_of_date.strip())
            if as_of_date.strip()
            else date.today()
        )
    except ValueError:
        return "Invalid date. Use YYYY-MM-DD format."

    member_id = member_id.strip()
    borrow_id = borrow_id.strip()

    try:
        with get_connection() as conn:
            member = conn.execute(
                """
                SELECT student_id
                FROM students
                WHERE student_id = ?
                """,
                (member_id,),
            ).fetchone()

            if not member:
                return f"No member found with ID '{member_id}'."

            loan = conn.execute(
                """
                SELECT
                    br.borrow_id,
                    br.student_id,
                    br.due_date,
                    br.return_date,
                    br.status,
                    bc.book_id
                FROM borrow_records br
                JOIN book_copies bc
                    ON br.copy_id = bc.copy_id
                WHERE br.borrow_id = ?
                  AND br.student_id = ?
                """,
                (borrow_id, member_id),
            ).fetchone()

            if not loan:
                return (
                    f"No loan found with ID '{borrow_id}' "
                    f"belonging to member '{member_id}'."
                )

            if loan["return_date"] is not None:
                return (
                    "This book has already been returned "
                    "and cannot be renewed."
                )

            if loan["status"].lower() not in {"issued", "overdue"}:
                return "This loan is not currently eligible for renewal."

            try:
                current_due_date = date.fromisoformat(loan["due_date"])
            except (ValueError, TypeError):
                return "The loan contains an invalid due date."

            if (
                loan["status"].lower() == "overdue"
                or current_due_date < request_date
            ):
                return "This book is overdue and cannot be renewed."

            waiting_student = conn.execute(
                """
                SELECT reservation_id
                FROM reservations
                WHERE book_id = ?
                  AND student_id != ?
                  AND status = 'waiting'
                LIMIT 1
                """,
                (loan["book_id"], member_id),
            ).fetchone()

            if waiting_student:
                return (
                    "Renewal denied because another student "
                    "is waiting for this book."
                )

        return None

    except Exception:
        logger.exception("Read-only renewal validation failed.")
        return (
            "Sorry, I couldn't verify renewal eligibility right now. "
            "Please try again later."
        )


def get_renewal_preview(
    member_id: str,
    borrow_id: str,
    as_of_date: str = "",
) -> dict | str:
    """Build a read-only summary of a proposed loan renewal."""

    error = validate_renewal(
        member_id=member_id,
        borrow_id=borrow_id,
        as_of_date=as_of_date,
    )

    if error:
        return error

    try:
        client_config = load_client_config()
        renewal_days = client_config["policies"]["renewal_period_days"]

        with get_connection() as conn:
            row = conn.execute(
                """
                SELECT
                    s.name AS member_name,
                    br.borrow_id,
                    br.student_id,
                    br.due_date,
                    bc.book_id,
                    b.title AS book_title
                FROM borrow_records br
                JOIN students s
                    ON br.student_id = s.student_id
                JOIN book_copies bc
                    ON br.copy_id = bc.copy_id
                JOIN books b
                    ON bc.book_id = b.book_id
                WHERE br.borrow_id = ?
                  AND br.student_id = ?
                """,
                (borrow_id.strip(), member_id.strip()),
            ).fetchone()

        if not row:
            return "The loan could not be found for the renewal preview."

        current_due_date = date.fromisoformat(row["due_date"])
        proposed_due_date = current_due_date + timedelta(days=renewal_days)

        return {
            "member_id": row["student_id"],
            "member_name": row["member_name"],
            "borrow_id": row["borrow_id"],
            "book_id": row["book_id"],
            "book_title": row["book_title"],
            "current_due_date": current_due_date.isoformat(),
            "proposed_due_date": proposed_due_date.isoformat(),
            "extension_days": renewal_days,
        }

    except Exception:
        logger.exception("Renewal preview generation failed.")
        return "Sorry, I couldn't prepare the renewal preview."


@tool
def renew_or_reserve(
    member_id: str,
    action: str,
    borrow_id: str = "",
    book_id: str = "",
    as_of_date: str = "",
) -> str:
    """Renew an eligible loan or reserve an unavailable book.

    For renewal, provide member_id, action='renew', and borrow_id.
    A book_id may also be supplied and resolved before approval.
    For reservation, provide member_id, action='reserve', and book_id.
    Successful renewals extend the current due date by the configured
    renewal_period_days value in config/client.yaml.
    """

    if not isinstance(member_id, str) or not member_id.strip():
        return "Please provide a valid member ID."

    if not isinstance(action, str) or action.strip().lower() not in {
        "renew", "reserve"
    }:
        return "Invalid action. Choose 'renew' or 'reserve'."

    member_id = member_id.strip()
    action = action.strip().lower()

    if not isinstance(as_of_date, str):
        return "Invalid date. Use YYYY-MM-DD format."

    try:
        request_date = (
            date.fromisoformat(as_of_date.strip())
            if as_of_date.strip()
            else date.today()
        )
    except ValueError:
        return "Invalid date. Use YYYY-MM-DD format."

    try:
        client_config = load_client_config()
        renewal_period_days = client_config["policies"]["renewal_period_days"]

        if (
            isinstance(renewal_period_days, bool)
            or not isinstance(renewal_period_days, int)
            or renewal_period_days <= 0
        ):
            raise ValueError(
                "Configured renewal_period_days must be a positive integer."
            )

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

            if action == "renew":
                if not isinstance(borrow_id, str):
                    return "Please provide a valid borrow ID for renewal."

                borrow_id = borrow_id.strip()

                if not borrow_id and isinstance(book_id, str) and book_id.strip():
                    resolved = resolve_active_borrow_id(member_id, book_id)

                    if (
                        resolved.startswith("No active loan")
                        or resolved.startswith("Multiple active loans")
                        or resolved.startswith("Sorry,")
                        or resolved.startswith("Please provide")
                    ):
                        return resolved

                    borrow_id = resolved

                if not borrow_id:
                    return (
                        "Please provide a borrow ID or a book ID "
                        "for the renewal."
                    )

                loan = conn.execute(
                    """
                    SELECT
                        br.borrow_id,
                        br.student_id,
                        br.due_date,
                        br.return_date,
                        br.status,
                        bc.book_id,
                        b.title
                    FROM borrow_records br
                    JOIN book_copies bc
                        ON br.copy_id = bc.copy_id
                    JOIN books b
                        ON bc.book_id = b.book_id
                    WHERE br.borrow_id = ?
                      AND br.student_id = ?
                    """,
                    (borrow_id, member_id),
                ).fetchone()

                if not loan:
                    return (
                        f"No loan found with ID '{borrow_id}' "
                        f"belonging to member '{member_id}'."
                    )

                if loan["return_date"] is not None:
                    return (
                        "This book has already been returned "
                        "and cannot be renewed."
                    )

                if loan["status"].lower() not in {"issued", "overdue"}:
                    return "This loan is not currently eligible for renewal."

                try:
                    current_due_date = date.fromisoformat(loan["due_date"])
                except (ValueError, TypeError):
                    return "The loan contains an invalid due date."

                if (
                    loan["status"].lower() == "overdue"
                    or current_due_date < request_date
                ):
                    return "This book is overdue and cannot be renewed."

                waiting_student = conn.execute(
                    """
                    SELECT reservation_id
                    FROM reservations
                    WHERE book_id = ?
                      AND student_id != ?
                      AND status = 'waiting'
                    LIMIT 1
                    """,
                    (loan["book_id"], member_id),
                ).fetchone()

                if waiting_student:
                    return (
                        "Renewal denied because another student "
                        "is waiting for this book."
                    )

                new_due_date = current_due_date + timedelta(
                    days=renewal_period_days
                )
                renewal_id = f"RN-{uuid4().hex[:12].upper()}"

                conn.execute(
                    """
                    INSERT INTO renewals (
                        renewal_id,
                        borrow_id,
                        request_date,
                        new_due_date,
                        status
                    )
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        renewal_id,
                        borrow_id,
                        request_date.isoformat(),
                        new_due_date.isoformat(),
                        "approved",
                    ),
                )

                conn.execute(
                    """
                    UPDATE borrow_records
                    SET due_date = ?, status = 'issued'
                    WHERE borrow_id = ?
                    """,
                    (new_due_date.isoformat(), borrow_id),
                )

                return json.dumps(
                    {
                        "success": True,
                        "action": "renew",
                        "renewal_id": renewal_id,
                        "member_id": member_id,
                        "borrow_id": borrow_id,
                        "book_title": loan["title"],
                        "previous_due_date": current_due_date.isoformat(),
                        "new_due_date": new_due_date.isoformat(),
                        "status": "approved",
                        "message": "Book renewed successfully.",
                    },
                    ensure_ascii=False,
                )

            # Reservation action
            if not isinstance(book_id, str) or not book_id.strip():
                return "Please provide a valid book ID for reservation."

            book_id = book_id.strip()

            book = conn.execute(
                """
                SELECT
                    b.book_id,
                    b.title,
                    COUNT(bc.copy_id) AS total_copies,
                    SUM(
                        CASE WHEN bc.status = 'available'
                        THEN 1 ELSE 0 END
                    ) AS available_copies
                FROM books b
                LEFT JOIN book_copies bc
                    ON b.book_id = bc.book_id
                WHERE b.book_id = ?
                GROUP BY b.book_id
                """,
                (book_id,),
            ).fetchone()

            if not book:
                return f"No book found with ID '{book_id}'."

            if book["total_copies"] == 0:
                return (
                    "This book has no registered copies "
                    "and cannot be reserved."
                )

            available_copies = book["available_copies"] or 0

            if available_copies > 0:
                return (
                    f"'{book['title']}' currently has "
                    f"{available_copies} available copy/copies. "
                    "Please borrow an available copy instead of reserving it."
                )

            existing = conn.execute(
                """
                SELECT reservation_id
                FROM reservations
                WHERE student_id = ?
                  AND book_id = ?
                  AND status = 'waiting'
                """,
                (member_id, book_id),
            ).fetchone()

            if existing:
                return (
                    f"You already have an active reservation "
                    f"for '{book['title']}'."
                )

            reservation_id = f"RS-{uuid4().hex[:12].upper()}"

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
                    reservation_id,
                    member_id,
                    book_id,
                    request_date.isoformat(),
                    "waiting",
                ),
            )

            queue_position = conn.execute(
                """
                SELECT COUNT(*)
                FROM reservations
                WHERE book_id = ?
                  AND status = 'waiting'
                """,
                (book_id,),
            ).fetchone()[0]

            return json.dumps(
                {
                    "success": True,
                    "action": "reserve",
                    "reservation_id": reservation_id,
                    "member_id": member_id,
                    "book_id": book_id,
                    "book_title": book["title"],
                    "status": "waiting",
                    "queue_position": queue_position,
                    "request_date": request_date.isoformat(),
                    "message": "Book reservation added successfully.",
                },
                ensure_ascii=False,
            )

    except Exception:
        logger.exception("Renewal or reservation operation failed.")
        return (
            "Sorry, I couldn't complete the renewal or reservation "
            "right now."
        )
