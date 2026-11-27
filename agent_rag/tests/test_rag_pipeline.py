import json
from unittest.mock import create_autospec
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
import respx
from openai import AsyncOpenAI

from agent_rag.core import RAGPipeline
from agent_rag.core.rag_pipeline import Retriever
from agent_rag.ingestion import Chunk


QUESTION = "中文手册和 PDF 分别写了什么？"


@pytest_asyncio.fixture
async def rag():
    base_url = "https://chat.example.invalid/v1"
    router = respx.Router(assert_all_mocked=True)
    route = router.post(f"{base_url}/chat/completions")
    transport = httpx.MockTransport(router.async_handler)
    retriever = create_autospec(Retriever, instance=True)
    async with AsyncOpenAI(
        api_key=uuid4().hex,
        base_url=base_url,
        max_retries=0,
        http_client=httpx.AsyncClient(transport=transport),
    ) as client:
        yield RAGPipeline(retriever, client, "test-chat"), retriever, route


def _completion(content: str | None, finish_reason: str = "stop", refusal: str | None = None) -> dict:
    return {
        "id": "chat-test",
        "object": "chat.completion",
        "model": "test-chat",
        "created": 0,
        "choices": [{
            "index": 0,
            "finish_reason": finish_reason,
            "message": {"role": "assistant", "content": content, "refusal": refusal},
        }],
    }


@pytest.mark.asyncio
async def test_answer_returns_only_cited_markdown_and_pdf_sources(rag) -> None:
    pipeline, retriever, route = rag
    retriever.search.return_value = [
        Chunk(text="Markdown 规定保存三天。", metadata={"source": "员工手册.md"}),
        Chunk(text="PDF 规定保存七天。", metadata={"source": "Q4 report.PDF"}),
        Chunk(text="与问题无关。", metadata={"source": "unused.md"}),
        Chunk(text="附件在归档后保存。", metadata={"source": "Q4 report.PDF"}),
    ]
    answer = "PDF 规定七天，中文手册规定三天。"
    route.respond(200, json=_completion(json.dumps({"answer": answer, "citation_ids": [2, 1, 4, 2]})))

    assert await pipeline.answer(QUESTION, top_k=4) == {
        "answer": answer,
        "sources": ["Q4 report.PDF", "员工手册.md"],
    }
    retriever.search.assert_awaited_once_with(QUESTION, top_k=4)
    assert route.call_count == 1
    request = json.loads(route.calls.last.request.content)
    assert request["model"] == "test-chat"
    assert request["response_format"] == {"type": "json_object"}
    system, user = request["messages"]
    assert system["role"] == "system"
    assert "请只根据提供的上下文回答，如果上下文不包含答案，请直接回答不知道" in system["content"]
    assert user["role"] == "user"
    assert json.loads(user["content"]) == {
        "question": QUESTION,
        "context": [
            {"id": i, "source": chunk.metadata["source"], "text": chunk.text}
            for i, chunk in enumerate(retriever.search.return_value, start=1)
        ],
    }


@pytest.mark.asyncio
async def test_empty_retrieval_refuses_without_calling_llm(rag) -> None:
    pipeline, retriever, route = rag
    retriever.search.return_value = []
    route.respond(200, json=_completion(None))

    result = await pipeline.answer(QUESTION)

    assert "无法回答" in result["answer"]
    assert result["sources"] == []
    retriever.search.assert_awaited_once_with(QUESTION, top_k=5)
    assert route.call_count == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(("content", "finish_reason", "refusal"), [
    ('{"answer":"不知道","citation_ids":[]}', "stop", None),
    ('{"answer":"我不知道。","citation_ids":[1]}', "stop", None),
    ("不知道", "stop", None),
    ('{"answer":"有答案","citation_ids":[]}', "stop", None),
    ('{"answer":"有答案","citation_ids":[1,99]}', "stop", None),
    ('{"answer":"有答案","citation_ids":[true]}', "stop", None),
    ('{"answer":"有答案","sources":["fabricated.pdf"]}', "stop", None),
    ('{"answer":"有答案","citation_ids":[1]}', "length", None),
    (None, "stop", "I cannot answer."),
])
async def test_llm_uncertainty_or_invalid_citations_refuse(rag, content, finish_reason, refusal) -> None:
    pipeline, retriever, route = rag
    retriever.search.return_value = [Chunk("可用文档片段", {"source": "retrieved.pdf"})]
    route.respond(200, json=_completion(content, finish_reason, refusal))

    result = await pipeline.answer(QUESTION)

    assert "无法回答" in result["answer"]
    assert result["sources"] == []
    assert route.call_count == 1
