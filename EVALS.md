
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

## Running Evaluations

Activate the Python virtual environment and run:

```powershell
python evals/run_evals.py
```

The evaluation runner checks:

1. Whether the expected tool was called.
2. Whether the response contains required text.
3. Whether sensitive operations require human approval.
4. Whether approval-gated actions remain unexecuted before approval.
5. Whether each conversation completes without an execution error.

The runner generates a Markdown report containing the evaluation date, total conversations, passed and failed cases, overall pass rate and individual case results.

## Latest Verified Results

**Evaluation date:** December 27, 2026

| Metric | Result |
|---|---:|
| Total conversations | 24 |
| Passed | 24 |
| Failed | 0 |
| Pass rate | 100% |
| Focused LLM, graph and API tests | 38 passed |
| Full pytest suite | 170 passed |

All 24 scripted conversations passed, including catalogue searches, member records, fine calculations, renewals, reservations, document searches and approval-gated operations.

The complete individual evaluation results are recorded in `evals/report.md`.

## Important Notes

- Conversation evaluations use the configured LLM. Results may vary between runs when using a live language model.
- The offline testing model provides deterministic rule-based responses for local testing.
- A failed conversation should be investigated before changing application code.
- Check model responses, tool selection, tool arguments and approval state when diagnosing failures.
- The pytest suite separately verifies deterministic application, API, graph and tool behavior.

## Current Status

The Library Assistant Agent successfully completed all 24 scripted evaluation conversations with a 100% pass rate.

The full automated test suite also passed with 170 tests.
