
# Library Assistant Evaluation Suite

## Overview

This evaluation suite tests scripted conversations with the Library Assistant Agent to verify tool selection, response quality, application behavior and human approval workflows.

It contains 24 scripted evaluation conversations covering:

- Book catalogue searches by title, author and subject
- Member loans, fines and renewal history
- Fine calculation
- Book renewal and reservation
- Course and syllabus searches
- Library policy and document retrieval
- Human approval for sensitive operations
- Greetings and unclear requests
- Unknown member and book queries

## Evaluation Files

| File | Purpose |
|---|---|
| `evals/conversations.yaml` | Contains 24 scripted conversation cases |
| `evals/run_evals.py` | Executes conversations and checks expected behavior |
| `evals/report.md` | Generated evaluation results and pass-rate report |
| `app/tracing.py` | Optional Langfuse tracing configuration |

## Running Evaluations

Activate the Python virtual environment and run:

```powershell
python evals/run_evals.py
```

The evaluation runner uses the offline rule-based model for deterministic scripted evaluations, regardless of the `LLM_MODEL` value in `.env`.

This avoids external API rate limits and makes evaluation results repeatable.

The evaluation runner checks:

1. Whether the expected tool was called.
2. Whether the response contains required text.
3. Whether sensitive operations require human approval.
4. Whether approval-gated actions remain unexecuted before approval.
5. Whether each conversation completes without an execution error.

The runner generates a Markdown report containing:

- Evaluation date
- Total conversations
- Passed and failed cases
- Overall pass rate
- Individual case results
- Langfuse tracing status

## Langfuse Tracing

The project supports optional LLM observability through Langfuse.

Langfuse tracing is integrated with:

- Shared chat service
- Human approval execution
- Scripted evaluation conversations

### Configuration

Install project dependencies:

```powershell
python -m pip install -r requirements.txt
```

Add the following variables to `.env`:

```dotenv
LANGFUSE_PUBLIC_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_BASE_URL=https://cloud.langfuse.com
```

Tracing is enabled when both the public and secret keys are configured.

Without credentials, the application and evaluation suite continue to work without Langfuse.

### Trace Information

When enabled, Langfuse callbacks capture execution traces for supported LangGraph runs, including model and tool activity.

Evaluation traces include:

- Evaluation case ID
- Evaluation session metadata
- Library Assistant evaluation tags

After the evaluation run, buffered traces are flushed to Langfuse.

### Privacy Considerations

Langfuse may capture prompts, model responses and tool arguments.

Use synthetic test data during development. Review data handling and redaction requirements before enabling tracing with real member information.

### Langfuse Verification

End-to-end Langfuse trace delivery was successfully verified using a real Groq-powered Library Assistant conversation.

Verification details:

- **Tracing integration:** Enabled
- **Test model:** Groq
- **Test conversation:** Hello! This is a tracing test. Please reply briefly.
- **Agent response:** Hello! How can I help you today?
- **Trace flush:** Completed successfully
- **Dashboard verification:** Trace successfully observed in Langfuse

This confirms that the application can send real execution traces to the Langfuse dashboard.

## Latest Verified Results

**Evaluation date:** December 28, 2026

| Metric | Result |
|---|---:|
| Total conversations | 24 |
| Passed | 24 |
| Failed | 0 |
| Pass rate | 100% |
| Full pytest suite | 170 passed |
| Langfuse tracing during scripted evaluation | Disabled |
| Conversations with tracing callbacks | 0/24 |
| Separate live Langfuse trace verification | Successful |

All 24 scripted conversations passed, including catalogue searches, member records, fine calculations, renewals, reservations, document searches and approval-gated operations.

The complete individual evaluation results are recorded in `evals/report.md`.

## Important Notes

- Scripted evaluations use the offline model to ensure deterministic results.
- Live language model behavior can vary and should be tested separately.
- A failed conversation should be investigated before changing application code.
- Check model responses, tool selection, tool arguments and approval state when diagnosing failures.
- The pytest suite separately verifies deterministic application, API, graph and tool behavior.
- Langfuse is optional and does not prevent local execution when credentials are absent.
- The live Langfuse verification was performed separately from the scripted evaluation run.

## Current Status

The Library Assistant Agent successfully completed all 24 scripted evaluation conversations with a 100% pass rate.

The full automated test suite also passed with 170 tests.

Optional Langfuse tracing has been integrated into the application and evaluation runner. A real trace from the Groq-powered agent was successfully generated, flushed and verified in the Langfuse dashboard.
