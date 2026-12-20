
"""Your agent's tools (Days 6-7)."""

from app.tools.example_tool import lookup_record, send_message
from app.tools.library_tools import search_catalogue, get_member_loans

TOOLS = [
    lookup_record,
    send_message,
    search_catalogue,
    get_member_loans,
]

# Tools that change something in the real world need human approval.
NEEDS_APPROVAL = {"send_message"}
