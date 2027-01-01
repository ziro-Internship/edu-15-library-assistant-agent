# Agent Design (Updated for Day 18)

## Channel Entry Points & Shared Service

User requests enter through two supported channels and share a single conversation and approval service in `app/channels/service.py`:

- **Web Chat & HTTP API (`app/api.py`, `app/web/index.html`):** FastAPI exposes `GET /` (browser UI), `GET /health`, `POST /chat`, and `POST /approve`.
- **Telegram Bot (`app/channels/telegram.py`):** Long-polling Telegram Bot API adapter handling private text messages and `/start`, `/help`, `/approve`, and `/reject` commands using thread IDs of the form `telegram:{chat_id}:{user_id}`.
- **Shared Service (`app/channels/service.py`):**
  - `chat_with_agent(graph, thread_id, message)` blocks new messages with `PendingActionError` if `pending_action` is already set, attaches optional Langfuse tracing (`app/tracing.py`), and invokes the compiled LangGraph workflow.
  - `approve_action(graph, thread_id, approve)` processes human approval or rejection for a pending action.

## Graph

Implemented in `app/graph.py` (`build_graph`) using `StateGraph(AgentState)` and compiled with `MemorySaver` (unless a custom checkpointer is passed):

```mermaid
flowchart TD
    A([START]) --> B[agent: System Prompt + invoke_with_retry]
    B --> C{after_agent: AIMessage has tool_calls?}
    C -->|No| K([END])
    C -->|Yes| D[validate_renewals: resolve borrow_id & check eligibility]
    D --> E{after_validation: validation_failed?}
    E -->|Yes| B
    E -->|No| F[approval: check NEEDS_APPROVAL, client.yaml, & renew action]
    F --> G{after_approval: pending_action set?}
    G -->|Yes| K
    G -->|No| H[tools: ToolNode executes TOOLS]
    H --> B
```

### Node & Edge Behavior

- **`agent`:** Prepends a `SystemMessage` built from `app/prompts/system.md` and `config/client.yaml` (`build_system_prompt`), then calls the tool-bound model (`OfflineLLM` or `init_chat_model` from `app/llm.py`) via `invoke_with_retry` (up to 3 attempts with exponential backoff on `httpx.TransportError`, `TimeoutError`, and `ConnectionError`).
- **`validate_renewals`:** Inspects `tool_calls` before approval. For `renew_or_reserve` with `action="renew"`, it resolves a missing `borrow_id` from `book_id` (`resolve_active_borrow_id`) and runs read-only eligibility checks (`validate_renewal`). If any renewal in the batch fails validation, all tool calls in that batch receive error `ToolMessage`s, `validation_failed` is set to `True`, and `after_validation` routes back to `agent`.
- **`approval`:** Evaluates `requires_approval(call)` for every tool call. If any call requires approval and `state["approved"]` is not `True`, it builds `pending_action` (attaching a read-only `preview` via `get_renewal_preview` for renewals), sets `approved=False`, and `after_approval` routes to `END` to pause for human input.
- **`tools`:** `ToolNode(TOOLS)` executes approved/non-gated tools and returns to `agent`.

## State

Defined in `app/state.py` (`AgentState`):

| Key | Type / What it holds |
|---|---|
| `messages` | `Annotated[list[BaseMessage], add_messages]` — conversation history between user, agent, and tools |
| `pending_action` | `NotRequired[dict[str, Any] | None]` — pending approval payload (`actions`, `message`) when paused |
| `approved` | `NotRequired[bool]` — set to `True` when a human approves the pending action; reset to `False` after approval check |
| `validation_failed` | `NotRequired[bool]` — indicates whether `validate_renewals` rejected the tool-call batch |

## Tools

Registered in `app/tools/__init__.py` (`TOOLS`):

| Tool | Source | What it does | Needs approval? |
|---|---|---|---|
| `lookup_record` | `app/tools/example_tool.py` | Searches generic starter records in `data/sample.json` by name or city | no |
| `search_catalogue` | `app/tools/library_tools.py` | Searches `books` and `book_copies` in SQLite (`data/library.db`) by ID, title, author, or subject | no |
| `get_member_loans` | `app/tools/library_tools.py` | Retrieves currently issued and overdue books with due dates for a member | no |
| `get_member_fines` | `app/tools/library_tools.py` | Retrieves a member's fine records and paid/pending totals | no |
| `get_member_renewals` | `app/tools/library_tools.py` | Retrieves a member's renewal history and updated due dates | no |
| `search_courses` | `app/tools/library_tools.py` | Searches `courses` by course name or department | no |
| `search_syllabus_topics` | `app/tools/library_tools.py` | Searches `syllabus_topics` by topic name, subject, or course name | no |
| `compute_fine` | `app/tools/library_tools.py` | Calculates overdue fines using `fine_per_day` and `currency` from `config/client.yaml` | no |
| `renew_or_reserve` | `app/tools/library_tools.py` | Renews an eligible loan (`action="renew"`) or reserves an unavailable book (`action="reserve"`) | yes (`renew` only) |
| `get_document` | `app/tools/documents.py` | Retrieves a static policy document (`library_rules`, `borrowing_policy`, `membership_policy`) | no |
| `search_documents` | `app/tools/documents.py` | Keyword search across the static library policy documents | no |
| `send_message` | `app/tools/example_tool.py` | Demo notification tool (returns a simulated message string) | yes |
| `process_payment` | `app/tools/payments.py` | Simulated fine payment tool (returns a mock transaction receipt) | yes |
| `create_reminder` | `app/tools/calendar.py` | Simulated return reminder tool (returns a mock scheduled reminder) | yes |

## Human approval points

Approval is enforced in `app/graph.py` (`requires_approval`) for:

- **Application-gated tools (`NEEDS_APPROVAL` in `app/tools/__init__.py`):** `send_message`, `process_payment`, and `create_reminder`.
- **Client-configured tools:** Any tool name listed under `approvals.needs_approval` in `config/client.yaml` (currently `send_message`).
- **Book renewal (`renew_or_reserve` with `action="renew"`):** Always requires approval after passing `validate_renewals`, with a read-only `preview` attached in `pending_action`. (Reservations with `action="reserve"` do not require approval unless added to `config/client.yaml`.)

### Approval, Rejection, and Resumption Flow

1. **Pause:** When `approval` sets `pending_action`, the graph routes to `END`. New chat messages on that thread are blocked (`PendingActionError`).
2. **Approve (`approve=True`):** `approve_action` in `app/channels/service.py` calls `graph.update_state(config, {"approved": True, "pending_action": None}, as_node="agent")` and resumes with `graph.invoke(None, trace_config)`. The graph re-runs `validate_renewals` → `approval` (which sees `approved=True` and resets `approved=False`), executes `tools`, and returns to `agent`.
3. **Reject (`approve=False`):** `approve_action` appends a cancellation `ToolMessage` (`"Action cancelled by the user. It was not executed."`) for each pending tool call and updates state with `pending_action=None` and `approved=False` without invoking `tools`.

*(Note: A dedicated fine-waiver tool is not currently implemented.)*

## What the agent must never do

- Make up book details, availability, or fine amounts.
- Renew books without the required student confirmation.
- Waive or modify fines without librarian approval.
- Send messages requiring approval without authorization.
- Share one student's personal or borrowing information with another student.
- Claim an operation was completed without verifying its result.
- Invent syllabus recommendations unsupported by available catalogue or syllabus data.
- Ignore tool errors or report unverified information as fact.