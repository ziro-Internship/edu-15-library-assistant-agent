
"""Your agent's tools (Days 6-10)."""

from langchain_core.tools import StructuredTool

from app.tools.example_tool import lookup_record, send_message

from app.tools.library_tools import (
    search_catalogue,
    get_member_loans,
    get_member_fines,
    get_member_renewals,
    search_courses,
    search_syllabus_topics,
    compute_fine,
    renew_or_reserve,
)

from app.tools.payments import process_payment
from app.tools.calendar import create_reminder
from app.tools.documents import get_document, search_documents


# Convert regular Python functions into LangChain tools.
process_payment_tool = StructuredTool.from_function(
    func=process_payment,
    name="process_payment",
    description=process_payment.__doc__ or "Process a payment.",
)

create_reminder_tool = StructuredTool.from_function(
    func=create_reminder,
    name="create_reminder",
    description=create_reminder.__doc__ or "Create a reminder.",
)

get_document_tool = StructuredTool.from_function(
    func=get_document,
    name="get_document",
    description=get_document.__doc__ or "Retrieve a library document.",
)

search_documents_tool = StructuredTool.from_function(
    func=search_documents,
    name="search_documents",
    description=search_documents.__doc__ or "Search library documents.",
)


TOOLS = [
    lookup_record,
    send_message,
    search_catalogue,
    get_member_loans,
    get_member_fines,
    get_member_renewals,
    search_courses,
    search_syllabus_topics,
    compute_fine,
    renew_or_reserve,
    process_payment_tool,
    create_reminder_tool,
    get_document_tool,
    search_documents_tool,
]


# Tools that require explicit human approval before execution.
NEEDS_APPROVAL = {
    "send_message",
    "process_payment",
    "create_reminder",
}
