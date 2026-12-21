
from langchain_core.messages import HumanMessage

from app import llm as llm_module
from app.llm import OfflineLLM, get_structured_llm
from app.schemas import AgentResponse


def test_structured_output_returns_agent_response(monkeypatch):
    monkeypatch.setattr(
        llm_module,
        "get_llm",
        lambda: OfflineLLM(),
    )

    llm = get_structured_llm(AgentResponse)

    result = llm.invoke([
        HumanMessage(content="Hello library assistant")
    ])

    assert isinstance(result, AgentResponse)
    assert result.status == "info"
    assert result.message == "Hello library assistant"


def test_structured_output_has_all_fields(monkeypatch):
    monkeypatch.setattr(
        llm_module,
        "get_llm",
        lambda: OfflineLLM(),
    )

    llm = get_structured_llm(AgentResponse)

    result = llm.invoke([
        HumanMessage(content="Find a book")
    ])

    data = result.model_dump()

    assert "status" in data
    assert "message" in data
    assert "data" in data
    assert "requires_approval" in data


def test_offline_llm_still_supports_tool_binding():
    llm = OfflineLLM()

    assert llm.bind_tools([]) is llm
