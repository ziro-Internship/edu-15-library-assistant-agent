# EDU-15 · Library Assistant Agent

> A library assistant agent for colleges and universities that helps students check book availability, understand due dates and fines, renew or reserve books, and discover textbooks mapped to their syllabus.

Built in the **Ziro.digital 20-Day Agent Internship**.

## Who uses it

- **Students:** Spend less time asking about book availability, due dates, renewals, and fines.
- **Faculty:** Help students discover relevant textbooks for their courses and syllabus units.
- **Librarians:** Reduce repetitive enquiries and focus on library operations that need human attention.

The problem and user requirements are documented in [PROBLEM.md](PROBLEM.md).

## What it does

The planned Library Assistant Agent will:

- Search the library catalogue by book title, author, or subject.
- Check issued books, due dates, and outstanding fines.
- Help students renew books or reserve unavailable books.
- Recommend textbooks relevant to syllabus units.
- Route renewals blocked by library policy and fine-waiver requests to a librarian.

## How it works

The agent uses a **ReAct single-agent architecture** built with LangGraph. It will authenticate the student before accessing member-specific information, understand the request, and call the appropriate tool.

The planned workflow:

```text
START
  |
Member Authentication
  |
Agent
  |
Select and call tool
  |
Execute tool
  |
Agent
  |
Respond to student
  |
END
```

Requests that require librarian intervention, such as policy-blocked renewals or fine waivers, will be routed for human approval.

See [DESIGN.md](DESIGN.md) for the architecture and implementation details.

## Tech stack

- Python
- LangGraph and LangChain
- FastAPI
- PostgreSQL
- ChromaDB
- WhatsApp Cloud API
- Koha REST API (mock integration)
- Langfuse

## Run it

The repository currently contains the internship starter scaffold. These commands are the planned development workflow; individual features will be implemented and verified during the internship.

```bash
python -m venv .venv
```

Activate the environment:

```bash
# Windows PowerShell
.venv\Scripts\Activate.ps1

# macOS / Linux
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create your environment file:

```bash
# Windows PowerShell
Copy-Item .env.example .env

# macOS / Linux
cp .env.example .env
```

Generate sample data:

```bash
python scripts/generate_data.py --rows 200
```

Run the API:

```bash
uvicorn app.api:app --reload
```

Open the API documentation at `http://localhost:8000/docs`.

## Tests and evals

```bash
pytest -q
python evals/run_evals.py
```

## Deploy

```bash
docker compose up --build
```

Live demo: To be added  
Demo video: To be added

## Repo map

| Path | What | Day |
|---|---|---|
| `PROBLEM.md` | Users, pain points, and user stories | 2 |
| `DATA_SCHEMA.md` | Database tables and fields | 3 |
| `scripts/generate_data.py`, `data/`, `DATA_CARD.md` | Synthetic library data | 4 |
| `DESIGN.md` | Graph, state, tools, and approvals | 5 |
| `app/tools/` and `tests/` | Library tools and tests | 6–7 |
| `app/prompts/`, `app/llm.py` | Agent prompts and model setup | 8 |
| `app/graph.py`, `app/state.py` | Agent workflow and state | 9–11 |
| `app/api.py` | API and messaging integration | 12 |
| `EVALS.md`, `evals/` | Evaluation conversations and results | 14–15 |
| `Dockerfile`, `docker-compose.yml` | Deployment | 16 |
| `ADOPTION.md`, `config/client.yaml` | Client adoption and configuration | 17 |

## Important notes

- Never commit `.env`, API keys, credentials, or real student data.
- Use synthetic data during development and testing.
- Student-specific information must only be accessed after authentication.
- Fine waivers and other designated sensitive actions require librarian approval.
- The Koha integration is planned as a mock API for the internship demo, not a live library-system integration.

## Project status

**Day 1 – Project kickoff and environment setup.**

The repository currently starts from the internship scaffold. Library-specific tools, data, authentication, and integrations will be developed incrementally throughout the internship.
