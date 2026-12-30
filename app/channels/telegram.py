
"""Telegram channel adapter using the Telegram Bot API."""

import json
import logging
import os
import re
import time

import httpx
from dotenv import load_dotenv

from app.api import graph
from app.channels.service import (
    NoPendingActionError,
    PendingActionError,
    approve_action,
    chat_with_agent,
)


logger = logging.getLogger(__name__)

load_dotenv()

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
API_URL = f"https://api.telegram.org/bot{TOKEN}" if TOKEN else None


# -------------------------------------------------------------------
# Response formatting
# -------------------------------------------------------------------

def format_catalogue(data):
    """Format structured catalogue results for Telegram."""

    if not data:
        return "📚 No books found in the catalogue."

    lines = [
        "📚 Library Catalogue Results",
        "━━━━━━━━━━━━━━━━━━",
        "",
    ]

    for index, book in enumerate(data, start=1):
        lines.extend([
            f"{index}. {book.get('title', 'Untitled')}",
            f"   ✍️ Author: {book.get('author', 'Not available')}",
            f"   📖 Subject: {book.get('subject', 'Not available')}",
            (
                "   📦 Availability: "
                f"{book.get('available_copies', 0)} of "
                f"{book.get('total_copies', 0)} copies"
            ),
            "",
        ])

    lines.append(f"Total books found: {len(data)}")

    return "\n".join(lines)


def format_loans(data):
    """Format structured member loan details for Telegram."""

    loans = data.get("loans", [])

    lines = [
        "📚 Member Loan Details",
        "━━━━━━━━━━━━━━━━━━",
        "",
        f"👤 Member: {data.get('member_name', 'Not available')}",
        f"🪪 Member ID: {data.get('member_id', 'Not available')}",
        "",
    ]

    if not loans:
        lines.append("You currently have no active loans.")
        return "\n".join(lines)

    for index, loan in enumerate(loans, start=1):
        status = str(loan.get("status", "Unknown")).upper()

        lines.extend([
            f"📖 {index}. {loan.get('title', 'Untitled')}",
            f"   Loan ID: {loan.get('borrow_id', 'Not available')}",
            f"   Issue date: {loan.get('issue_date', 'Not available')}",
            f"   Due date: {loan.get('due_date', 'Not available')}",
            f"   Status: {status}",
            "",
        ])

    lines.append(f"Total active loans: {len(loans)}")

    return "\n".join(lines)


def format_markdown_table(text):
    """Convert Markdown tables into readable Telegram text."""

    lines = text.splitlines()
    output = []
    index = 0

    while index < len(lines):
        line = lines[index]

        is_table = (
            "|" in line
            and index + 1 < len(lines)
            and "|" in lines[index + 1]
            and all(
                char in "|-: "
                for char in lines[index + 1].strip()
            )
        )

        if not is_table:
            output.append(line)
            index += 1
            continue

        headers = [
            cell.strip()
            for cell in line.strip().strip("|").split("|")
        ]

        index += 2
        rows = []

        while index < len(lines) and "|" in lines[index]:
            values = [
                cell.strip()
                for cell in lines[index].strip().strip("|").split("|")
            ]

            if any(values):
                rows.append(values)

            index += 1

        for row_number, values in enumerate(rows, start=1):
            output.append(f"• Record {row_number}")

            for column, value in zip(headers, values):
                if value:
                    output.append(f"  {column}: {value}")

            output.append("")

    return "\n".join(output).strip()


def format_structured_data(data):
    """Format general JSON data into readable Telegram text."""

    if isinstance(data, list):
        if not data:
            return "No records found."

        if all(isinstance(item, dict) for item in data):
            if all("title" in item for item in data):
                return format_catalogue(data)

            lines = ["📋 RESULTS", "━━━━━━━━━━━━━━━━━━", ""]

            for index, item in enumerate(data, start=1):
                lines.append(f"Record {index}")

                for key, value in item.items():
                    label = key.replace("_", " ").title()

                    if isinstance(value, (dict, list)):
                        value = json.dumps(
                            value,
                            ensure_ascii=False,
                        )

                    lines.append(f"  {label}: {value}")

                lines.append("")

            lines.append(f"Total records: {len(data)}")

            return "\n".join(lines)

        return "\n".join(
            f"• {item}" for item in data
        )

    if isinstance(data, dict):
        if "loans" in data and "member_id" in data:
            return format_loans(data)

        lines = ["📋 DETAILS", "━━━━━━━━━━━━━━━━━━", ""]

        for key, value in data.items():
            label = key.replace("_", " ").title()

            if isinstance(value, (dict, list)):
                value = json.dumps(
                    value,
                    indent=2,
                    ensure_ascii=False,
                )

            lines.append(f"{label}: {value}")

        return "\n".join(lines)

    return str(data)


def format_telegram_response(text):
    """Format structured or textual responses for Telegram."""

    if not isinstance(text, str):
        return format_structured_data(text)

    cleaned = text.strip()

    if not cleaned:
        return ""

    try:
        data = json.loads(cleaned)
        return format_structured_data(data)

    except (json.JSONDecodeError, TypeError):
        pass

    cleaned = format_markdown_table(cleaned)

    cleaned = re.sub(r"\*\*(.*?)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"__(.*?)__", r"\1", cleaned)
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)

    cleaned = re.sub(
        r"(?m)^#{1,6}\s+",
        "",
        cleaned,
    )

    return cleaned.strip()


# -------------------------------------------------------------------
# Approval message formatting
# -------------------------------------------------------------------

def format_action_name(action):
    """Return a friendly action name."""

    action_names = {
        "renew_or_reserve": {
            "renew": "Book Renewal",
            "reserve": "Book Reservation",
        },
        "process_payment": "Payment Processing",
        "send_message": "Send Message",
        "create_reminder": "Create Reminder",
    }

    name = action.get("name", "Library Action")
    args = action.get("args", {})

    if name == "renew_or_reserve":
        operation = args.get("action", "")

        return action_names[name].get(
            operation,
            "Book Management",
        )

    return action_names.get(
        name,
        name.replace("_", " ").title(),
    )


def format_approval_prompt(pending):
    """Create a readable approval prompt."""

    actions = pending.get("actions", [])

    lines = [
        "⚠️ APPROVAL REQUIRED",
        "━━━━━━━━━━━━━━━━━━",
        "",
        "The assistant wants to perform the following action:",
        "",
    ]

    for index, action in enumerate(actions, start=1):
        args = action.get("args", {})
        name = format_action_name(action)

        lines.extend([
            f"🔹 {index}. {name}",
            f"   Tool: {action.get('name', 'Unknown')}",
        ])

        if action.get("name") == "renew_or_reserve":
            if args.get("member_id"):
                lines.append(
                    f"   Member ID: {args['member_id']}"
                )

            if args.get("borrow_id"):
                lines.append(
                    f"   Loan ID: {args['borrow_id']}"
                )

            if args.get("book_id"):
                lines.append(
                    f"   Book ID: {args['book_id']}"
                )

        else:
            for key, value in args.items():
                if value not in ("", None):
                    label = key.replace("_", " ").title()
                    lines.append(f"   {label}: {value}")

        approval_status = (
            "Approval required"
            if action.get("requires_approval")
            else "Included in approval batch"
        )

        lines.append(f"   Status: {approval_status}")
        lines.append("")

    lines.extend([
        "Please review the details before proceeding.",
        "",
        "✅ Send /approve to execute the pending actions.",
        "❌ Send /reject to cancel them.",
    ])

    return "\n".join(lines)


# -------------------------------------------------------------------
# Telegram API helpers
# -------------------------------------------------------------------

def telegram_request(client, method, payload=None):
    """Send a request to the Telegram Bot API."""

    response = client.post(
        f"{API_URL}/{method}",
        json=payload or {},
    )

    response.raise_for_status()

    result = response.json()

    if not result.get("ok"):
        raise RuntimeError(
            f"Telegram API error: "
            f"{result.get('description', 'Unknown error')}"
        )

    return result["result"]


def split_telegram_message(text, limit=4000):
    """Split long messages without unnecessarily breaking lines."""

    chunks = []
    current = ""

    for line in text.splitlines(keepends=True):
        while len(line) > limit:
            if current:
                chunks.append(current)
                current = ""

            chunks.append(line[:limit])
            line = line[limit:]

        if len(current) + len(line) > limit:
            if current:
                chunks.append(current)

            current = line

        else:
            current += line

    if current:
        chunks.append(current)

    return chunks


def send_message(client, chat_id, text):
    """Send a formatted text reply to a Telegram chat."""

    text = format_telegram_response(text)

    if not text:
        return

    for chunk in split_telegram_message(text):
        telegram_request(
            client,
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": chunk,
            },
        )


# -------------------------------------------------------------------
# Telegram update handling
# -------------------------------------------------------------------

def handle_update(client, update):
    """Process one incoming Telegram update."""

    message = update.get("message")

    if not message:
        return

    chat = message.get("chat", {})
    chat_id = chat.get("id")
    sender = message.get("from", {})
    user_id = sender.get("id")

    if not chat_id or not user_id:
        return

    if chat.get("type") != "private":
        send_message(
            client,
            chat_id,
            "🔒 Please message me privately to use the Library Assistant.",
        )
        return

    text = message.get("text", "")

    if not isinstance(text, str) or not text.strip():
        send_message(
            client,
            chat_id,
            "Please send a text message so I can help you.",
        )
        return

    command = text.strip().split(maxsplit=1)[0].split("@")[0].lower()

    if command == "/start":
        send_message(
            client,
            chat_id,
            "👋 Welcome to the Library Assistant!\n\n"
            "I can help you with:\n"
            "📚 Searching the book catalogue\n"
            "📖 Checking your loans\n"
            "💰 Checking fines\n"
            "🔄 Renewing books\n"
            "📌 Reserving books\n\n"
            "Just send me a message describing what you need.\n\n"
            "Use /help to see available commands.",
        )
        return

    if command == "/help":
        send_message(
            client,
            chat_id,
            "📚 LIBRARY ASSISTANT HELP\n"
            "━━━━━━━━━━━━━━━━━━\n\n"
            "Available commands:\n\n"
            "/start - Start the assistant\n"
            "/help - Show this help message\n"
            "/approve - Approve a pending action\n"
            "/reject - Reject a pending action\n\n"
            "You can also ask questions normally, for example:\n\n"
            "• Search for Python books\n"
            "• Show loans for student S0126\n"
            "• Check my library fines\n"
            "• Renew loan BR0006 for student S0126\n"
            "• Reserve book B0092 for student S0126",
        )
        return

    thread_id = f"telegram:{chat_id}:{user_id}"

    if command == "/approve":
        try:
            result = approve_action(graph, thread_id, True)

        except NoPendingActionError:
            send_message(
                client,
                chat_id,
                "ℹ️ There is no pending action to approve.",
            )
            return

        except Exception:
            logger.exception("Unexpected Telegram approval error.")

            send_message(
                client,
                chat_id,
                "❌ I couldn't process the approval. "
                "Please try again.",
            )
            return

        send_message(client, chat_id, result["reply"])
        return

    if command == "/reject":
        try:
            result = approve_action(graph, thread_id, False)

        except NoPendingActionError:
            send_message(
                client,
                chat_id,
                "ℹ️ There is no pending action to reject.",
            )
            return

        except Exception:
            logger.exception("Unexpected Telegram rejection error.")

            send_message(
                client,
                chat_id,
                "❌ I couldn't process the rejection. "
                "Please try again.",
            )
            return

        send_message(client, chat_id, result["reply"])
        return

    try:
        result = chat_with_agent(graph, thread_id, text)

    except PendingActionError:
        send_message(
            client,
            chat_id,
            "⚠️ You already have an action waiting for approval.\n\n"
            "Please use /approve or /reject before sending another request.",
        )
        return

    except Exception:
        logger.exception("Unexpected Telegram chat error.")

        send_message(
            client,
            chat_id,
            "❌ The assistant encountered an error.\n\n"
            "Please try again in a moment.",
        )
        return

    if result.get("pending_action"):
        pending = result["pending_action"]

        send_message(
            client,
            chat_id,
            format_approval_prompt(pending),
        )
        return

    if result.get("reply"):
        send_message(
            client,
            chat_id,
            result["reply"],
        )


# -------------------------------------------------------------------
# Telegram polling
# -------------------------------------------------------------------

def main():
    """Start the Telegram long-polling loop."""

    if not TOKEN:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN is missing. Add it to your environment."
        )

    offset = None
    timeout = httpx.Timeout(40.0)

    print("Telegram bot is running. Press Ctrl+C to stop.")

    with httpx.Client(timeout=timeout) as client:
        bot = telegram_request(client, "getMe")
        print(f"Connected as @{bot['username']}")

        while True:
            payload = {"timeout": 30}

            if offset is not None:
                payload["offset"] = offset

            try:
                updates = telegram_request(
                    client,
                    "getUpdates",
                    payload,
                )

                for update in updates:
                    try:
                        handle_update(client, update)

                    except Exception:
                        logger.exception(
                            "Could not process Telegram update %s.",
                            update["update_id"],
                        )

                    finally:
                        offset = update["update_id"] + 1

            except httpx.HTTPError as exc:
                print(
                    f"Telegram connection error: {type(exc).__name__}"
                )
                time.sleep(3)

            except RuntimeError as exc:
                print(f"Telegram API error: {exc}")
                time.sleep(3)


if __name__ == "__main__":
    main()
