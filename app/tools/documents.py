
"""Document retrieval tools for the Library Assistant Agent."""

DOCUMENTS = {
    "library_rules": """
    Library Rules:
    1. Students must carry their library ID card.
    2. Books must be returned before the due date.
    3. Students must maintain silence inside the library.
    4. Damaged or lost books may incur fines.
    """,

    "borrowing_policy": """
    Borrowing Policy:
    1. Students can borrow up to 3 books.
    2. Books can be borrowed for 14 days.
    3. Renewals depend on book availability.
    4. Overdue books may incur late fees.
    """,

    "membership_policy": """
    Membership Policy:
    1. Valid student registration is required.
    2. Each member receives a unique member ID.
    3. Library membership is available to registered students.
    """
}


def get_document(document_name: str) -> dict:
    """Retrieve a library document by its name."""

    if not document_name or not document_name.strip():
        return {
            "success": False,
            "error": "Document name is required."
        }

    document = DOCUMENTS.get(document_name.strip().lower())

    if document is None:
        return {
            "success": False,
            "error": f"Document '{document_name}' not found."
        }

    return {
        "success": True,
        "document_name": document_name.strip().lower(),
        "content": document.strip()
    }
