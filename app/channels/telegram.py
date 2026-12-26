
"""Telegram channel adapter using the Telegram Bot API."""

import json
import logging
import os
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


def format_catalogue(data):
    """Format structured catalogue results for Telegram."""
    lines = [
        "📚 Library Catalogue Results",
        "",
    ]

    for index, book in enumerate(data, start=1):
        lines.extend([
            f"{index}. {book.get('title', 'Untitled')}",
            f"   Author: {book.get('author', 'Not available')}",
            f"   Subject: {book.get('subject', 'Not available')}",
            (
                "   Availability: "
                f"{book.get('available_copies', 0)} of "
                f"{book.get('total_copies', 0)} copies"
            ),
            "",
        ])

    lines.append(f"Total books found: {len(data)}")
    return "\n".join(lines)


def format_loans(data):
    """Format structured member loan details for Telegram."""
    lines = [
        "📚 Member Loan Details",
        "",
        f"Member: {data.get('member_name', 'Not available')}",
        f"Member ID: {data.get('member_id', 'Not available')}",
        "",
    ]

    loans = data.get("loans", [])

    if not loans:
        lines.append("No current loans found.")
        return "\n".join(lines)

    for index, loan in enumerate(loans, start=1):
        lines.extend([
            f"{index}. {loan.get('title', 'Untitled')}",
            f"   Issue date: {loan.get('issue_date', 'Not available')}",
            f"   Due date: {loan.get('due_date', 'Not available')}",
            f"   Status: {loan.get('status', 'Not available')}",
            "",
        ])

    lines.append(f"Total current loans: {len(loans)}")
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


def format_telegram_response(text):
    """Format structured or tabular responses for Telegram."""
    if not isinstance(text, str):
        return str(text)

    cleaned = text.strip()

    if not cleaned:
        return ""

    try:
        data = json.loads(cleaned)

        if isinstance(data, list) and data:
            if all(isinstance(item, dict) for item in data):
                if all("title" in item for item in data):
                    return format_catalogue(data)

        if isinstance(data, dict):
            if "loans" in data and "member_id" in data:
                return format_loans(data)

    except (json.JSONDecodeError, TypeError):
        pass

    return format_markdown_table(cleaned)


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


def send_message(client, chat_id, text):
    """Send a formatted text reply to a Telegram chat."""
    text = format_telegram_response(text)

    if not text:
        return

    # Telegram limits message text to 4096 characters.
    for start in range(0, len(text), 4000):
        telegram_request(
            client,
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": text[start:start + 4000],
            },
        )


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
            "Please message me privately to use the Library Assistant.",
        )
        return

    text = message.get("text", "")

    if not isinstance(text, str) or not text.strip():
        send_message(
            client,
            chat_id,
            "Please send a text message.",
        )
        return

    command = text.strip().split(maxsplit=1)[0].split("@")[0].lower()

    if command == "/start":
        send_message(
            client,
            chat_id,
            "Welcome to the Library Assistant! Send me a message "
            "to ask about library services.\n\n"
            "Use /help to see available commands.",
        )
        return

    if command == "/help":
        send_message(
            client,
            chat_id,
            "Available commands:\n"
            "/start - Start the assistant\n"
            "/help - Show this help message\n"
            "/approve - Approve a pending action\n"
            "/reject - Reject a pending action\n\n"
            "You can also send a normal text message to chat.",
        )
        return

    # Separate conversations by Telegram chat and sender.
    thread_id = f"telegram:{chat_id}:{user_id}"

    if command == "/approve":
        try:
            result = approve_action(graph, thread_id, True)

        except NoPendingActionError as exc:
            send_message(client, chat_id, str(exc))
            return

        except Exception:
            logger.exception("Unexpected Telegram approval error.")
            send_message(
                client,
                chat_id,
                "I couldn't process the approval. Please try again.",
            )
            return

        send_message(client, chat_id, result["reply"])
        return

    if command == "/reject":
        try:
            result = approve_action(graph, thread_id, False)

        except NoPendingActionError as exc:
            send_message(client, chat_id, str(exc))
            return

        except Exception:
            logger.exception("Unexpected Telegram rejection error.")
            send_message(
                client,
                chat_id,
                "I couldn't process the rejection. Please try again.",
            )
            return

        send_message(client, chat_id, result["reply"])
        return

    try:
        result = chat_with_agent(graph, thread_id, text)

    except PendingActionError as exc:
        send_message(client, chat_id, str(exc))
        return

    except Exception:
        logger.exception("Unexpected Telegram chat error.")
        send_message(
            client,
            chat_id,
            "The assistant encountered an error. Please try again.",
        )
        return

    # A tool call awaiting approval has empty AIMessage content.
    # Do not format or send that empty response as an error.
    if result.get("pending_action"):
        pending = result["pending_action"]

        actions = pending.get("actions", [])

        action_details = json.dumps(
            actions,
            indent=2,
            ensure_ascii=False,
        )

        send_message(
            client,
            chat_id,
            "⚠️ Human approval required.\n\n"
            "The following action is waiting for your approval:\n\n"
            f"{action_details}\n\n"
            "Use /approve to approve or /reject to cancel.",
        )
        return

    if result.get("reply"):
        send_message(client, chat_id, result["reply"])


def main():
    """Start the Telegram long-polling loop."""
    if not TOKEN:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN is missing. Add it to your .env file."
        )

    offset = None
    timeout = httpx.Timeout(40.0)

    print("Telegram bot is running. Press Ctrl+C to stop.")

    with httpx.Client(timeout=timeout) as client:
        # Verify the bot token before starting polling.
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
                        # Advance even when handling fails.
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
