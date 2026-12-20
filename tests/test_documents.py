
from app.tools.documents import get_document


def test_get_document_success():
    result = get_document("library_rules")

    assert result["success"] is True
    assert result["document_name"] == "library_rules"
    assert "Library Rules" in result["content"]


def test_get_borrowing_policy():
    result = get_document("borrowing_policy")

    assert result["success"] is True
    assert "Borrowing Policy" in result["content"]


def test_get_document_not_found():
    result = get_document("unknown_document")

    assert result["success"] is False
    assert "not found" in result["error"]


def test_get_document_empty_name():
    result = get_document("")

    assert result["success"] is False


def test_get_document_whitespace():
    result = get_document("   ")

    assert result["success"] is False


def test_get_document_case_insensitive():
    result = get_document("LIBRARY_RULES")

    assert result["success"] is True
