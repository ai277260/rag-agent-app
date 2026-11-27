from pathlib import Path
from unittest.mock import create_autospec
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient
from openai import AsyncOpenAI

from agent_rag.api import main
from agent_rag.core import AgentLoop
from agent_rag.eval.mock_backend import create_mock_backend


def test_chat_passes_query_to_agent_and_validates_input() -> None:
    agent = create_autospec(AgentLoop, instance=True)
    agent.run.return_value = {"answer": "测试回答", "sources": ["guide.md"]}
    with TestClient(main.create_app(agent)) as client:
        response = client.post("/chat", json={"query": " 如何归档？ "})
        assert response.status_code == 200
        assert response.json() == {"answer": "测试回答", "sources": ["guide.md"]}
        for payload in ({}, {"query": "  "}, {"query": 1}):
            assert client.post("/chat", json=payload).status_code == 422
        agent.run.assert_awaited_once_with("如何归档？")


def test_chat_indexes_configured_documents_during_startup(tmp_path: Path, monkeypatch) -> None:
    question = "文档规定保留多少天？"
    (tmp_path / "guide.md").write_text("# 归档政策\n\n保留 7 天。", encoding="utf-8")
    transport = httpx.MockTransport(create_mock_backend([{
        "id": "chat-test",
        "question": question,
        "calls": [{"name": "search_docs", "arguments": {"query": "归档政策"}}],
        "answer": "保留 7 天。",
        "source": "guide.md",
    }]))
    monkeypatch.setenv("OPENAI_CHAT_MODEL", "test-chat")
    monkeypatch.setenv("RAG_DOCUMENTS_DIR", str(tmp_path))
    monkeypatch.setattr(main, "AsyncOpenAI", lambda: AsyncOpenAI(
        api_key=uuid4().hex,
        base_url="https://chat.example.invalid/v1",
        http_client=httpx.AsyncClient(transport=transport),
    ))

    with TestClient(main.app) as client:
        response = client.post("/chat", json={"query": question})

    assert response.status_code == 200
    assert response.json() == {"answer": "保留 7 天。", "sources": ["guide.md"]}
