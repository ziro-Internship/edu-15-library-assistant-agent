
"""HTTP API for the Library Assistant Agent."""

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from langchain_core.messages import HumanMessage, ToolMessage
from pydantic import BaseModel, Field

from app.graph import build_graph


load_dotenv()

app = FastAPI(title="Library Assistant Agent API")
graph = build_graph()


class ChatIn(BaseModel):
    thread_id: str = Field(min_length=1, max_length=100)
    message: str = Field(min_length=1, max_length=4000)


class ApproveIn(BaseModel):
    thread_id: str = Field(min_length=1, max_length=100)
    approve: bool


def get_config(thread_id: str):
    return {"configurable": {"thread_id": thread_id}}


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/chat")
def chat(body: ChatIn):
    if not body.message.strip():
        raise HTTPException(
            status_code=422,
            detail="Message cannot be empty.",
        )

    config = get_config(body.thread_id)
    current = graph.get_state(config)

    if (
        current
        and current.values
        and current.values.get("pending_action")
    ):
        raise HTTPException(
            status_code=409,
            detail="Please approve or reject the pending action first.",
        )

    out = graph.invoke(
        {
            "messages": [
                HumanMessage(content=body.message.strip())
            ]
        },
        config,
    )

    return {
        "reply": out["messages"][-1].content,
        "pending_action": out.get("pending_action"),
    }


@app.post("/approve")
def approve(body: ApproveIn):
    config = get_config(body.thread_id)
    state = graph.get_state(config)

    if not state or not state.values:
        raise HTTPException(
            status_code=409,
            detail="There is no pending action to approve or reject.",
        )

    pending = state.values.get("pending_action")

    if not pending:
        raise HTTPException(
            status_code=409,
            detail="There is no pending action to approve or reject.",
        )

    if body.approve:
        graph.update_state(
            config,
            {
                "approved": True,
                "pending_action": None,
            },
            as_node="agent",
        )

        out = graph.invoke(None, config)

        return {
            "reply": out["messages"][-1].content,
            "pending_action": out.get("pending_action"),
        }

    last = state.values["messages"][-1]

    cancelled_messages = [
        ToolMessage(
            content=(
                "Action cancelled by the user. "
                "It was not executed."
            ),
            tool_call_id=call["id"],
        )
        for call in last.tool_calls
    ]

    graph.update_state(
        config,
        {
            "messages": cancelled_messages,
            "pending_action": None,
            "approved": False,
        },
    )

    return {
        "reply": "Action rejected. No pending tool actions were executed.",
        "pending_action": None,
    }
