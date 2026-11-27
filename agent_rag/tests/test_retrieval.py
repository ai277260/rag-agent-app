import json
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
import respx
from openai import AsyncOpenAI

from agent_rag.ingestion import Chunk, load_chunks
from agent_rag.retrieval import FaissRetriever


@pytest_asyncio.fixture
async def embedding_api():
    base_url = "https://embedding.example.invalid/v1"
    router = respx.Router(assert_all_mocked=True)
    transport = httpx.MockTransport(router.async_handler)
    async with AsyncOpenAI(
        api_key=uuid4().hex,
        base_url=base_url,
        max_retries=0,
        http_client=httpx.AsyncClient(transport=transport),
    ) as client:
        yield client, router, f"{base_url}/embeddings"


def _embedding_response(vectors: list[tuple[int, list[float]]]) -> dict:
    return {
        "object": "list",
        "model": "test-embedding",
        "usage": {"prompt_tokens": 1, "total_tokens": 1},
        "data": [
            {"object": "embedding", "index": index, "embedding": vector}
            for index, vector in vectors
        ],
    }


@pytest.mark.asyncio
async def test_search_returns_ranked_chunks_with_sources(tmp_path: Path, embedding_api) -> None:
    sources = {
        "gardening.md": "# Tomatoes",
        "recipes.md": "# Tomato soup",
        "astronomy.md": "# Planets",
    }
    chunks = []
    for name, content in sources.items():
        path = tmp_path / name
        path.write_text(content, encoding="utf-8")
        chunks.extend(load_chunks(path))

    client, router, endpoint = embedding_api
    route = router.post(endpoint).respond(
        200, json=_embedding_response([(2, [0, 1]), (0, [1, 0]), (1, [8, 6])]),
    )
    retriever = await FaissRetriever.build(chunks, client=client, model="test-embedding")
    assert json.loads(route.calls.last.request.content) == {
        "input": ["Tomatoes", "Tomato soup", "Planets"],
        "model": "test-embedding",
        "encoding_format": "float",
    }

    route.respond(200, json=_embedding_response([(0, [2, 0])]))
    results = await retriever.search("tomato", top_k=2)
    assert [(chunk.text, chunk.metadata) for chunk in results] == [
        ("Tomatoes", {"source": "gardening.md"}),
        ("Tomato soup", {"source": "recipes.md"}),
    ]
    assert await retriever.search("tomato", top_k=10) == results
    assert json.loads(route.calls.last.request.content)["input"] == ["tomato"]
    assert route.call_count == 3

    assert await retriever.search("tomato", top_k=0) == []
    assert await retriever.search("   ", top_k=2) == []
    assert route.call_count == 3


@pytest.mark.asyncio
async def test_search_returns_empty_when_all_scores_are_below_threshold(embedding_api) -> None:
    client, router, endpoint = embedding_api
    route = router.post(endpoint).respond(200, json=_embedding_response([(0, [1, 0])]))
    chunk = Chunk("Tomatoes", {"source": "gardening.md"})
    retriever = await FaissRetriever.build([chunk], client=client)
    route.respond(200, json=_embedding_response([(0, [3, 4])]))

    assert await retriever.search("unrelated", top_k=1) == []
    assert route.call_count == 2


@pytest.mark.asyncio
async def test_empty_index_skips_embedding_requests(embedding_api) -> None:
    client, router, _ = embedding_api
    retriever = await FaissRetriever.build([], client=client)
    assert await retriever.search("tomato", top_k=5) == []
    assert not router.calls
