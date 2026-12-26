
"""Your agent's tools (Days 6-10)."""

from app.tools.example_tool import lookup_record, send_message
from app.tools.library_tools import search_catalogue, get_member_loans
from app.tools.payments import process_payment
from app.tools.calendar import create_reminder
from app.tools.documents import get_document, search_documents

TOOLS = [
    lookup_record,
    send_message,
    search_catalogue,
    get_member_loans,
    process_payment,
    create_reminder,
    get_document,
    search_documents,
]

# Tools that require explicit human approval before execution.
NEEDS_APPROVAL = {
    "send_message",
    "process_payment",
    "create_reminder",
}
