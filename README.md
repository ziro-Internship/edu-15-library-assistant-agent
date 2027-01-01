# EDU-15 · Library Assistant Agent

A library assistant agent for colleges and universities that helps students check book availability, understand due dates and fines, renew or reserve books, and discover textbooks mapped to their syllabus.

Built in the **Ziro.digital 20-Day Agent Internship**.

## Who uses it

- **Students:** Spend less time asking about book availability, due dates, fines, and library services.
- **Faculty:** Help students discover textbooks and learning resources relevant to their courses.
- **Librarians:** Reduce repetitive enquiries and spend more time supporting students and managing library services.

The problem and user requirements are documented in [PROBLEM.md](PROBLEM.md).

## What it does

The Library Assistant Agent is designed to help with common library tasks:

- **Catalogue search:** Search for books and check catalogue information.
- **Loan information:** Help members understand their issued books and loan status.
- **Due dates and fines:** Provide information about due dates, overdue books, and applicable fines.
- **Renewals and reservations:** Support book renewal and reservation workflows.
- **Syllabus-based recommendations:** Help students discover textbooks and resources relevant to their syllabus.
- **Library policies:** Retrieve information from library rules and policy documents.
- **Reminders:** Support reminder creation for important library dates.
- **Librarian intervention:** Require human approval for sensitive actions before execution.

The project is being developed incrementally. Core workflows, tools, channels, evaluations, and client configuration are implemented, while production integrations (PostgreSQL, ChromaDB, WhatsApp Cloud API, Koha REST API) and member authentication remain planned.

### Registered tools (14)

All active tools are registered in `app/tools/__init__.py`:

| Tool | Source | Purpose | Approval required? |
|---|---|---|---|
| `lookup_record` | `app/tools/example_tool.py` | Searches generic starter records in `data/sample.json` by name or city | No |
| `search_catalogue` | `app/tools/library_tools.py` | Searches `books` and `book_copies` in SQLite by ID, title, author, or subject | No |
| `get_member_loans` | `app/tools/library_tools.py` | Retrieves a member's currently issued and overdue loans with due dates | No |
| `get_member_fines` | `app/tools/library_tools.py` | Retrieves a member's fine records and paid/pending totals | No |
| `get_member_renewals` | `app/tools/library_tools.py` | Retrieves a member's renewal history and updated due dates | No |
| `search_courses` | `app/tools/library_tools.py` | Searches `courses` by course name or department | No |
| `search_syllabus_topics` | `app/tools/library_tools.py` | Searches `syllabus_topics` by topic name, subject, or course name | No |
| `compute_fine` | `app/tools/library_tools.py` | Calculates overdue fines using `fine_per_day` and `currency` from `config/client.yaml` | No |
| `renew_or_reserve` | `app/tools/library_tools.py` | Renews eligible loans (extending due date) or reserves unavailable books | Yes (for `renew` only) |
| `get_document` | `app/tools/documents.py` | Retrieves a static policy document (`library_rules`, `borrowing_policy`, `membership_policy`) | No |
| `search_documents` | `app/tools/documents.py` | Keyword search across the static library policy documents | No |
| `send_message` | `app/tools/example_tool.py` | Demo notification tool (returns a simulated message string) | Yes |
| `process_payment` | `app/tools/payments.py` | Simulated fine payment tool (returns a mock transaction receipt) | Yes |
| `create_reminder` | `app/tools/calendar.py` | Simulated return reminder tool (returns a mock scheduled reminder) | Yes |

*Note: `search_courses` and `search_syllabus_topics` query structured academic data, while `search_catalogue` queries books; a dedicated syllabus-to-book recommendation tool is not yet implemented.*

## How it works

The agent uses a **LangGraph-based workflow** to understand user requests, decide which tools are required, and respond using the available information.

The architecture follows a single-agent approach with tool calling and human-in-the-loop approval.

### Basic workflow

```text
START
  |
Student sends a message
  |
Supported channel (Web Chat / Telegram)
  |
Shared Conversation Service (app/channels/service.py)
  |
LangGraph Agent (agent node with retry)
  |
Tool call needed? -- No --> END
  | Yes
validate_renewals (resolves book_id -> borrow_id & checks eligibility)
  |
Validation failed? -- Yes --> agent (returns error to user)
  | No
approval (checks NEEDS_APPROVAL, client.yaml, and renew actions)
  |
Pending approval? -- Yes --> END (pauses for /approve or /reject)
  | No
tools (ToolNode executes approved/safe tools)
  |
agent (processes tool output) --> END
```

For actions requiring approval, the workflow pauses with `pending_action` populated and waits for explicit human approval or rejection before execution.

### Human-in-the-loop approval

Actions in `NEEDS_APPROVAL` (`send_message`, `process_payment`, `create_reminder`), any tool listed in `config/client.yaml` under `approvals.needs_approval`, and `renew_or_reserve` when `action="renew"` require human approval:

- For renewals, `validate_renewals` verifies eligibility first and `approval` attaches a read-only `preview` (member, book title, current and proposed due dates, extension days).
- The action remains pending in `AgentState` (`MemorySaver`) until `/approve` (Web `POST /approve` or Telegram `/approve`) is called.
- If approved, `approve_action` updates state (`approved=True`) and resumes the graph to execute the tool.
- If rejected, `approve_action` records cancellation `ToolMessage`s without executing the tool and clears `pending_action`.

See [DESIGN.md](DESIGN.md) for the architecture and implementation details.

## Tech stack

### Implemented

- **Python** – Main programming language.
- **LangGraph** – Agent workflow and state management (`StateGraph`, `ToolNode`, `MemorySaver`).
- **LangChain** – LLM integration (`init_chat_model` + `OfflineLLM` fallback) and tool calling.
- **FastAPI** – HTTP API and browser chat backend.
- **SQLite** – Local relational library database (`data/library.db`).
- **Telegram Bot API** – Telegram channel integration.
- **HTML, CSS and JavaScript** – Browser-based web chat interface (`app/web/index.html`).
- **PyYAML & Pydantic** – Client configuration (`config/client.yaml`) and response schemas (`app/schemas.py`).
- **Langfuse (optional)** – Execution tracing and observability (`app/tracing.py`).
- **Pytest** – Automated testing.
- **HTTPX** – HTTP requests and Telegram API communication.

### Planned or future integrations

- **PostgreSQL** – Persistent production relational database integration.
- **ChromaDB** – Vector database integration for document/syllabus RAG.
- **WhatsApp Cloud API** – WhatsApp channel integration.
- **Koha REST API** – Library management system integration.

These technologies are not all integrated into the current working implementation.

## Run it

### 1. Set up the environment

Create and activate a virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
pip install -r requirements.txt
```

Create your local environment file:

```powershell
Copy-Item .env.example .env
```

Configure the required LLM credentials in `.env` (leave `LLM_MODEL=` empty to run with the deterministic `OfflineLLM` fallback). Optionally configure `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` for Langfuse tracing, and customize library identity/policies in `config/client.yaml` (see [ADOPTION.md](ADOPTION.md)).

Do not commit your `.env` file or share API keys and tokens.

### 2. Generate development data and build the SQLite database

Run the data generation script:

```powershell
python scripts/generate_data.py --rows 200 --seed 42
```

This generates reproducible synthetic JSON datasets in `data/` (`students.json`, `books.json`, `book_copies.json`, `borrow_records.json`, `renewals.json`, `fines.json`, `courses.json`, `syllabus_topics.json`) while leaving `data/sample.json` intact.

Build the SQLite database (`data/library.db`, which includes the 8 schema tables plus `reservations`):

```powershell
python scripts/build_library_db.py
```

*(Note: `app/tools/database.py` also automatically builds `data/library.db` from the JSON files on first connection if it does not yet exist.)*

### 3. Run the API and Web Chat

Start the FastAPI application:

```powershell
uvicorn app.api:app --reload
```

Open the browser-based Library Assistant:

`http://localhost:8000`

API documentation:

`http://localhost:8000/docs`

Available endpoints include:

- `GET /health` – Health check.
- `GET /` – Browser-based chat interface.
- `POST /chat` – Send a message to the agent.
- `POST /approve` – Approve or reject a pending action.

The web interface (`app/web/index.html`) supports browser-based conversations with `localStorage` chat history, light/dark themes, Markdown/table rendering, and interactive approval cards with renewal previews.

### 4. Run the Telegram bot

The Library Assistant supports Telegram through the Telegram Bot API.

1. Create a Telegram bot using [@BotFather](https://t.me/BotFather).
2. Copy the bot token.
3. Add the token to your local `.env` file:

```text
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
```

4. Start the Telegram bot:

```powershell
python -m app.channels.telegram
```

The bot will connect to Telegram and begin listening for messages.

Available Telegram commands:

- `/start` – Start the assistant.
- `/help` – Show available commands.
- `/approve` – Approve a pending action.
- `/reject` – Reject a pending action.

You can also send normal text messages to interact with the Library Assistant.

The Telegram adapter uses the shared LangGraph agent and conversation service. Actions requiring approval must be explicitly approved before execution.

**Note:** Keep the bot process running while using Telegram. Stop it with `Ctrl+C` in the terminal.

## Tests and evals

Run the automated test suite:

```powershell
pytest -q
```

Run the evaluation suite:

```powershell
python evals/run_evals.py
```

The tests cover agent workflows, API endpoints, tool behaviour, approval and rejection flows, and Telegram message handling.

The latest recorded full test run (documented in [EVALS.md](EVALS.md) and [evals/report.md](evals/report.md)) completed with **170 passing tests**.

The latest recorded scripted evaluation run (using `OfflineLLM` in `evals/run_evals.py`) completed with **100% passing (24/24 cases)**.

Both the Telegram integration and browser-based web chat have been tested through live conversations.

## Deploy

The project includes Docker configuration for container-based deployment.

Build and start the services:

```powershell
docker compose up --build
```

Deployment and production-readiness improvements remain ongoing work.

Live demo: To be added  
Demo video: To be added

## Repo map

| File / Directory | Purpose | Day |
|---|---|---:|
| `PROBLEM.md` | Users, pain points, and user stories | 2 |
| `DATA_SCHEMA.md` | Database tables and fields | 3 |
| `scripts/generate_data.py`, `scripts/build_library_db.py` | Synthetic library data generation and SQLite DB builder | 4 |
| `data/` | Generated JSON datasets, `sample.json`, and `library.db` | 4 |
| `DATA_CARD.md` | Documentation for synthetic data | 4 |
| `DESIGN.md` | Agent graph, state, tools, and approvals | 5 |
| `app/tools/` | Library tools and integrations | 6–7 |
| `tests/` | Automated tests | 6–7 |
| `app/prompts/` | Agent system prompts | 8 |
| `app/llm.py`, `app/schemas.py` | LLM configuration (`OfflineLLM` + providers) and Pydantic schema | 8 |
| `app/graph.py` | LangGraph agent workflow and renewal validation | 9 |
| `app/state.py` | Shared agent state | 9 |
| `app/channels/service.py` | Shared conversation and approval logic | 12 |
| `app/channels/telegram.py` | Telegram channel adapter | 12 |
| `app/api.py` | FastAPI endpoints and agent integration | 12 |
| `app/web/index.html` | Browser-based chat interface | 12 |
| `EVALS.md` | Evaluation documentation | 14–15 |
| `evals/` | Evaluation conversations and reports | 14–15 |
| `Dockerfile` | Container image configuration | 16 |
| `docker-compose.yml` | Container orchestration | 16 |
| `ADOPTION.md` | Client adoption documentation | 17 |
| `app/tracing.py` | Optional Langfuse tracing integration | 15 |
| `app/client_config.py`, `config/client.yaml` | Client configuration loader and YAML settings | 17 |

## Important notes

- Never commit `.env` files, API keys, credentials, or private student data.
- Synthetic data is used during development and testing.
- Member information should only be accessed after appropriate authentication is implemented.
- Fine waivers and designated sensitive actions require librarian approval.
- The current `send_message`, `process_payment`, and `create_reminder` tools are demonstration/simulation implementations; approving them does not send a real external message, process a real payment, or update the SQLite database.
- `app/tools/documents.py` serves static in-memory policy text (where `borrowing_policy` currently states a 3-book limit, whereas `config/client.yaml` sets `max_loans_per_member: 4` for the system prompt).
- The Koha integration is not a live production integration.
- WhatsApp Cloud API integration remains future work.
- Telegram and browser-based web chat are the currently implemented and tested channels.

## Project status

**Day 18 – End-to-end verification and documentation alignment.**

### Implemented

- LangGraph agent (`app/graph.py`) with `MemorySaver` state management, retry logic, and pre-approval renewal validation (`validate_renewals` + `get_renewal_preview`).
- SQLite library database (`data/library.db`) built from synthetic JSON datasets, including `reservations`.
- Library catalogue, member loan/fine/renewal lookup, course/syllabus search, fine calculation, and renewal/reservation tools (`app/tools/library_tools.py`).
- Simulated payment (`process_payment`), reminder (`create_reminder`), and messaging (`send_message`) tools.
- Static keyword-based document retrieval for library rules and policies (`app/tools/documents.py`).
- Human-in-the-loop approval and rejection workflow (`app/channels/service.py`).
- FastAPI chat and approval endpoints (`app/api.py`).
- Telegram bot integration (`app/channels/telegram.py`) with private chat enforcement and `/start`, `/help`, `/approve`, `/reject` commands.
- Browser-based web chat interface (`app/web/index.html`) with `localStorage` history, dark mode, table rendering, and renewal preview approval cards.
- 24-case scripted evaluation suite (`evals/run_evals.py`) and optional Langfuse tracing (`app/tracing.py`).
- Client-specific YAML configuration loader (`app/client_config.py`, `config/client.yaml`) and adoption guide (`ADOPTION.md`).
- Docker and Docker Compose configuration (`Dockerfile`, `docker-compose.yml`).
- Automated test suite across 13 test modules (`tests/`).

### Latest verification

- **170 automated tests passing** (recorded in [EVALS.md](EVALS.md) and [evals/report.md](evals/report.md)).
- **100% scripted evaluation pass rate (24/24)** using `OfflineLLM` (recorded in [evals/report.md](evals/report.md)).
- Optional Langfuse tracing verified with a live Groq-powered conversation ([EVALS.md](EVALS.md)).
- Telegram bot, browser-based web chat, client configuration swapping, and approval/rejection workflows covered by automated tests.

### Future work

- Member authentication and student-level access control.
- Fine-waiver tool and syllabus-to-book recommendation matching (`recommend_books`).
- WhatsApp Cloud API integration.
- Production library management system integration (Koha REST API).
- Persistent production database (PostgreSQL) and vector RAG (ChromaDB).

The project is being developed incrementally as part of the Ziro.digital 20-Day Agent Internship.