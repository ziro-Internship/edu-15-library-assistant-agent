
"""Document retrieval tools for the Library Assistant Agent."""

import re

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

    name = document_name.strip().lower()
    document = DOCUMENTS.get(name)

    if document is None:
        return {
            "success": False,
            "error": f"Document '{document_name}' not found."
        }

    return {
        "success": True,
        "document_name": name,
        "content": document.strip()
    }


def _normalize_words(text: str) -> set[str]:
    """Normalize words for simple keyword matching."""

    words = re.findall(r"[a-z]+", text.lower())

    stopwords = {
        "the", "is", "a", "an", "and", "or", "to",
        "of", "in", "on", "for", "can", "i", "my",
        "how", "what", "when", "where", "who",
        "do", "does", "me", "we", "are", "be",
        "if", "it", "this", "that", "you"
    }

    normalized = set()

    for word in words:
        if word in stopwords:
            continue

        if word.endswith("ing") and len(word) > 5:
            word = word[:-3]
        elif word.endswith("ed") and len(word) > 4:
            word = word[:-2]
        elif word.endswith("s") and len(word) > 3:
            word = word[:-1]

        normalized.add(word)

    return normalized


def search_documents(query: str) -> dict:
    """Search library documents using keyword relevance."""

    if not query or not query.strip():
        return {
            "success": False,
            "error": "Search query is required."
        }

    query_words = _normalize_words(query)

    results = []

    for name, content in DOCUMENTS.items():
        document_words = _normalize_words(name + " " + content)

        matched_words = query_words.intersection(document_words)
        score = len(matched_words)

        if score > 0:
            results.append({
                "document_name": name,
                "relevance_score": score,
                "content": content.strip()
            })

    results.sort(
        key=lambda item: item["relevance_score"],
        reverse=True
    )

    if not results:
        return {
            "success": False,
            "error": "No relevant library documents found."
        }

    return {
        "success": True,
        "results": results[:3]
    }
