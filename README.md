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

The project is being developed incrementally. Some integrations and production features remain planned.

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
Shared Conversation Service
  |
LangGraph Agent
  |
Select and call appropriate tool
  |
Execute tool (when permitted)
  |
Agent processes result
  |
Respond to student
  |
END
```

For actions requiring approval, the workflow pauses and waits for explicit human approval or rejection before execution.

### Human-in-the-loop approval

Certain actions, such as sending messages and processing payments, require approval.

- The agent explains the proposed action.
- The action remains pending until approval is provided.
- If approved, the workflow resumes and executes the action.
- If rejected, the action is cancelled and is not executed.

See [DESIGN.md](DESIGN.md) for the architecture and implementation details.

## Tech stack

### Implemented

- **Python** – Main programming language.
- **LangGraph** – Agent workflow and state management.
- **LangChain** – LLM integration and tool calling.
- **FastAPI** – HTTP API and browser chat backend.
- **Telegram Bot API** – Telegram channel integration.
- **HTML, CSS and JavaScript** – Browser-based web chat interface.
- **LangGraph MemorySaver** – Conversation checkpointing.
- **Pytest** – Automated testing.
- **HTTPX** – HTTP requests and Telegram API communication.

### Planned or future integrations

- **PostgreSQL** – Persistent relational database integration.
- **ChromaDB** – Vector database integration.
- **WhatsApp Cloud API** – WhatsApp channel integration.
- **Koha REST API** – Library management system integration.
- **Langfuse** – Observability and tracing.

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

Configure the required LLM credentials in `.env`.

Do not commit your `.env` file or share API keys and tokens.

### 2. Generate development data

Run the data generation script:

```powershell
python scripts/generate_data.py --rows 200 --seed 42
```

This generates reproducible synthetic library data for development and testing.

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

The web interface supports conversations with the Library Assistant through the browser.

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

The latest full test run completed with **65 passing tests**.

The latest scripted evaluation run completed with **100% passing (3/3 cases)**.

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
| `scripts/generate_data.py` | Synthetic library data generation | 4 |
| `data/` | Generated development data | 4 |
| `DATA_CARD.md` | Documentation for synthetic data | 4 |
| `DESIGN.md` | Agent graph, state, tools, and approvals | 5 |
| `app/tools/` | Library tools and integrations | 6–7 |
| `tests/` | Automated tests | 6–7 |
| `app/prompts/` | Agent system prompts | 8 |
| `app/llm.py` | LLM configuration | 8 |
| `app/graph.py` | LangGraph agent workflow | 9 |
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
| `config/client.yaml` | Client configuration | 17 |

## Important notes

- Never commit `.env` files, API keys, credentials, or private student data.
- Synthetic data is used during development and testing.
- Member information should only be accessed after appropriate authentication is implemented.
- Fine waivers and designated sensitive actions require librarian approval.
- The current `send_message` tool is a demonstration implementation; approval of that tool does not mean a real external message has been delivered.
- The Koha integration is not a live production integration.
- WhatsApp Cloud API integration remains future work.
- Telegram and browser-based web chat are the currently implemented and tested channels.

## Project status

**Day 12 – Channel integration.**

### Implemented

- LangGraph agent with conversation state management.
- Library catalogue and member loan tools.
- Payment and reminder tools.
- Document retrieval for library rules and policies.
- Human-in-the-loop approval and rejection.
- FastAPI chat and approval endpoints.
- Shared conversation and approval service for channel reuse.
- Telegram bot integration using the Telegram Bot API.
- Private Telegram chat support.
- Telegram commands for starting, help, approval, and rejection.
- Browser-based web chat interface.
- Web chat integration with the shared agent and approval service.
- Automated tests for API, Telegram message handling, and channel behaviour.

### Latest verification

- **65 automated tests passing.**
- **100% scripted evaluation pass rate (3/3).**
- Telegram bot successfully connected to the Telegram API.
- Live Telegram conversation tested successfully.
- Browser-based web chat tested successfully.
- Approval and rejection workflows tested through Telegram and API tests.

### Future work

- WhatsApp Cloud API integration.
- Production library management system integration.
- Persistent production database.
- Further security, reliability, and deployment improvements.

The project is being developed incrementally as part of the Ziro.digital 20-Day Agent Internship.