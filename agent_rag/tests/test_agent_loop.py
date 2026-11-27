import json
import logging
from datetime import datetime, timedelta, timezone
from unittest.mock import create_autospec
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
import respx
from openai import AsyncOpenAI

from agent_rag.core import AgentLoop
from agent_rag.core.rag_pipeline import Retriever
from agent_rag.ingestion import Chunk


@pytest_asyncio.fixture
async def agent():
    base_url = "https://chat.example.invalid/v1"
    router = respx.Router(assert_all_mocked=True)
    route = router.post(f"{base_url}/chat/completions")
    retriever = create_autospec(Retriever, instance=True)
    transport = httpx.MockTransport(router.async_handler)
    async with AsyncOpenAI(
        api_key=uuid4().hex,
        base_url=base_url,
        max_retries=0,
        http_client=httpx.AsyncClient(transport=transport),
    ) as client:
        yield AgentLoop(client=client, model="test-chat", retriever=retriever), retriever, route


def _call(name: str, arguments: dict, call_id: str = "call-1") -> dict:
    return {
        "id": call_id,
        "type": "function",
        "function": {"name": name, "arguments": json.dumps(arguments, ensure_ascii=False)},
    }


def _completion(content: str | None = None, calls: list[dict] | None = None) -> httpx.Response:
    return httpx.Response(200, json={
        "id": "chat-test",
        "object": "chat.completion",
        "model": "test-chat",
        "created": 0,
        "choices": [{
            "index": 0,
            "finish_reason": "tool_calls" if calls else "stop",
            "message": {"role": "assistant", "content": content, "tool_calls": calls},
        }],
    })


def _tool_messages(route, request_index: int = 1) -> list[dict]:
    request = json.loads(route.calls[request_index].request.content)
    return [message for message in request["messages"] if message["role"] == "tool"]


@pytest.mark.asyncio
async def test_calculator_executes_and_returns_result_with_call_id(agent, caplog) -> None:
    loop, retriever, route = agent
    call = _call("calculator", {"expression": "(2 + 3) ** 2"})
    route.side_effect = [_completion(calls=[call]), _completion("结果是 25。")]

    with caplog.at_level(logging.INFO, logger="agent_rag.core.agent_loop"):
        assert await loop.run("请计算 (2 + 3) 的平方") == {"answer": "结果是 25。", "sources": []}

    request = json.loads(route.calls[0].request.content)
    assert request["messages"][0]["role"] == "system"
    assert request["tool_choice"] == "auto"
    assert {tool["function"]["name"] for tool in request["tools"]} == {
        "calculator", "get_current_time", "search_docs",
    }
    next_request = json.loads(route.calls[1].request.content)
    assert next_request["messages"][-2]["tool_calls"] == [call]
    message, = _tool_messages(route)
    assert message["tool_call_id"] == "call-1"
    assert json.loads(message["content"]) == {"result": 25}
    retriever.search.assert_not_awaited()
    assert "[Step 1] action=tool_call tool=calculator call_id=call-1 status=ok latency_ms=" in caplog.text
    assert "[Step 2] action=generate status=stop latency_ms=" in caplog.text


@pytest.mark.asyncio
async def test_current_time_uses_shanghai_default_without_retrieval(agent) -> None:
    loop, retriever, route = agent
    route.side_effect = [
        _completion(calls=[_call("get_current_time", {})]),
        _completion("已查询上海时间。"),
    ]
    started = datetime.now(timezone.utc).replace(microsecond=0)
    assert await loop.run("现在几点？") == {"answer": "已查询上海时间。", "sources": []}

    message, = _tool_messages(route)
    timestamp = datetime.fromisoformat(json.loads(message["content"])["result"])
    assert timestamp.utcoffset() == timedelta(hours=8)
    assert started <= timestamp <= datetime.now(timezone.utc)
    retriever.search.assert_not_awaited()


@pytest.mark.asyncio
async def test_agent_stops_after_five_tool_rounds(agent, caplog) -> None:
    loop, retriever, route = agent
    route.side_effect = [
        _completion(calls=[_call("calculator", {"expression": "40 + 2"}, f"call-{i}")])
        for i in range(1, 7)
    ]

    with caplog.at_level(logging.INFO, logger="agent_rag.core.agent_loop"):
        result = await loop.run("请计算 40 + 2")

    assert result == {"answer": "已达到 5 轮调用上限，无法完成回答。", "sources": []}
    assert route.call_count == 5
    assert caplog.text.count("action=tool_call tool=calculator") == 5
    assert "[Step 5] status=round_limit" in caplog.text
    retriever.search.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("has_matches", [True, False])
async def test_document_route_preserves_citations_or_refuses(agent, caplog, has_matches) -> None:
    loop, retriever, route = agent
    retriever.search.return_value = [
        Chunk("留存七天。", {"source": "guide.pdf"}),
        Chunk("无关片段。", {"source": "unused.md"}),
    ] if has_matches else []
    route.side_effect = [
        _completion(calls=[_call("search_docs", {"query": "留存期限"})]),
        _completion('{"answer":"留存七天。","citation_ids":[1]}'),
    ]

    with caplog.at_level(logging.INFO, logger="agent_rag.core.agent_loop"):
        result = await loop.run("知识库规定留存多久？")

    retriever.search.assert_awaited_once_with("留存期限")
    message, = _tool_messages(route)
    if has_matches:
        assert result == {"answer": "留存七天。", "sources": ["guide.pdf"]}
        assert json.loads(message["content"])["chunks"][0] == {
            "id": 1, "source": "guide.pdf", "text": "留存七天。",
        }
    else:
        assert "无法回答" in result["answer"]
        assert result["sources"] == []
        assert json.loads(message["content"]) == {"chunks": []}
    assert "[Step 1] action=retrieval tool=search_docs call_id=call-1 status=ok latency_ms=" in caplog.text


@pytest.mark.asyncio
async def test_direct_answer_skips_tools_and_retrieval(agent) -> None:
    loop, retriever, route = agent
    route.side_effect = [_completion("你好！")]

    assert await loop.run("你好") == {"answer": "你好！", "sources": []}
    assert route.call_count == 1
    retriever.search.assert_not_awaited()


@pytest.mark.asyncio
async def test_invalid_calculator_input_returns_tool_error(agent) -> None:
    loop, _, route = agent
    route.side_effect = [
        _completion(calls=[_call("calculator", {"expression": "1 / 0"})]),
        _completion("除数不能为零。"),
    ]

    assert (await loop.run("计算 1 / 0"))["answer"] == "除数不能为零。"
    message, = _tool_messages(route)
    assert message["tool_call_id"] == "call-1"
    assert json.loads(message["content"]) == {"error": "invalid arithmetic expression"}
