
"""HTTP API for the Library Assistant Agent."""

import logging
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.graph import build_graph
from app.channels.service import (
    PendingActionError,
    NoPendingActionError,
    chat_with_agent,
    approve_action,
)


load_dotenv()

logger = logging.getLogger(__name__)

app = FastAPI(title="Library Assistant Agent API")
graph = build_graph()


class ChatIn(BaseModel):
    thread_id: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=4000)


class ApproveIn(BaseModel):
    thread_id: str = Field(min_length=1, max_length=100)
    approve: bool


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/", include_in_schema=False)
def web_chat():
    """Serve the browser-based chat interface."""
    html_file = Path(__file__).parent / "web" / "index.html"
    return FileResponse(html_file)


@app.post("/chat")
def chat(body: ChatIn):
    if not body.thread_id.strip():
        raise HTTPException(
            status_code=422,
            detail="Thread ID cannot be empty.",
        )

    if not body.message.strip():
        raise HTTPException(
            status_code=422,
            detail="Message cannot be empty.",
        )

    try:
        return chat_with_agent(
            graph,
            body.thread_id,
            body.message,
        )
    except PendingActionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unexpected error while processing chat request.")
        raise HTTPException(
            status_code=500,
            detail="The assistant encountered an unexpected error. Please try again.",
        ) from exc


@app.post("/approve")
def approve(body: ApproveIn):
    if not body.thread_id.strip():
        raise HTTPException(
            status_code=422,
            detail="Thread ID cannot be empty.",
        )

    try:
        return approve_action(
            graph,
            body.thread_id,
            body.approve,
        )
    except NoPendingActionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Unexpected error while processing approval request.")
        raise HTTPException(
            status_code=500,
            detail="The approval could not be processed. Please try again.",
        ) from exc
