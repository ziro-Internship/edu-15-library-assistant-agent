
"""Library catalogue and member-loan lookup tools."""

import json

from langchain_core.tools import tool

from app.tools.database import get_connection


@tool
def search_catalogue(query: str) -> str:
    """Search books by title, author, or subject and return availability."""

    query = query.strip()

    if not query:
        return "Please enter a book title, author, or subject to search."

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
        return "Sorry, I couldn't search the book catalogue right now."


@tool
def get_member_loans(member_id: str) -> str:
    """Find a member's currently issued and overdue books with due dates."""

    member_id = member_id.strip()

    if not member_id:
        return "Please provide a valid member ID."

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
        return "Sorry, I couldn't retrieve the member's loans right now."
