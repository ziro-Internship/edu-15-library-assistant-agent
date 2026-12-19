# Agent Design (Day 5)

## Graph

```mermaid
flowchart TD
    A([START]) --> B[Receive Student Message]
    B --> C[Agent - Identify Intent]
    C --> D{Tool Call Needed?}
    D -->|No| H[Generate Response]
    D -->|Yes| E{Approval Required?}
    E -->|No| F[Execute Tool]
    E -->|Yes| G[Human Approval]
    G -->|Approved| F
    G -->|Rejected| I[Cancel Action]
    F --> J[Store Tool Result]
    J --> C
    I --> H
    H --> K([END])
```

## State

| Key | What it holds |
|---|---|
| messages | Conversation history between student and agent |
| user_id | Unique student identifier |
| pending_action | A tool call waiting for approval |
| approved | Approval status set by a human |
| tool_result | Result returned by the executed tool |
| error | Error information if a tool execution fails |

## Tools

| Tool | What it does | Needs approval? |
|---|---|---|
| lookup_record | Searches student records and library data | no |
| check_availability | Checks book availability in the library catalogue | no |
| get_borrowed_books | Retrieves books currently borrowed by a student | no |
| renew_book | Processes an eligible book renewal | yes |
| calculate_fine | Calculates outstanding library fines | no |
| recommend_books | Recommends books based on syllabus topics | no |
| send_message | Sends a message or notification to a student | yes |

## Human approval points

- **Book renewal:** Student confirmation is required before processing the renewal.
- **Exceptional renewal:** Librarian approval is required if a renewal does not meet library rules.
- **Fine waiver:** Librarian approval is required before waiving or modifying a fine.
- **Sending messages:** Approval is required before sending messages that require human authorization.

If an approval request is rejected, the pending action is cancelled and the agent informs the student. The agent must not execute the rejected action.

## What the agent must never do

- Make up book details, availability, or fine amounts.
- Renew books without the required student confirmation.
- Waive or modify fines without librarian approval.
- Send messages requiring approval without authorization.
- Share one student's personal or borrowing information with another student.
- Claim an operation was completed without verifying its result.
- Invent syllabus recommendations unsupported by available catalogue or syllabus data.
- Ignore tool errors or report unverified information as fact.