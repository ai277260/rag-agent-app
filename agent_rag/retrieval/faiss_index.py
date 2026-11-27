from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Self

import faiss
import numpy as np
from openai import AsyncOpenAI

from agent_rag.ingestion import Chunk


@dataclass(frozen=True, slots=True)
class FaissRetriever:
    """An in-memory FAISS index that ranks chunks by cosine similarity."""

    _client: AsyncOpenAI
    _model: str
    _chunks: tuple[Chunk, ...]
    _index: faiss.IndexFlatIP | None
    _min_similarity: float

    @classmethod
    async def build(
        cls,
        chunks: Iterable[Chunk],
        *,
        client: AsyncOpenAI,
        model: str = "text-embedding-3-small",
        min_similarity: float = 0.7,
    ) -> Self:
        if not -1.0 <= min_similarity <= 1.0:
            raise ValueError("min_similarity must be between -1 and 1")
        indexed_chunks = tuple(chunks)
        index = None
        for start in range(0, len(indexed_chunks), 64):
            batch = indexed_chunks[start:start + 64]
            vectors = await _embed(client, model, [chunk.text for chunk in batch])
            if index is None:
                index = faiss.IndexFlatIP(vectors.shape[1])
            if vectors.shape[1] != index.d:
                raise ValueError("Embedding dimension changed between batches")
            index.add(vectors)
        return cls(client, model, indexed_chunks, index, min_similarity)

    async def search(self, query: str, top_k: int = 5) -> list[Chunk]:
        """Return up to top_k chunks whose cosine similarity meets the threshold."""
        if top_k < 0:
            raise ValueError("top_k must be nonnegative")
        if not query.strip() or top_k == 0 or self._index is None:
            return []

        vector = await _embed(self._client, self._model, [query])
        if vector.shape[1] != self._index.d:
            raise ValueError("Query embedding dimension does not match the index")
        scores, positions = self._index.search(vector, min(top_k, len(self._chunks)))
        return [
            self._chunks[position]
            for score, position in zip(scores[0], positions[0], strict=True)
            if position >= 0 and score >= self._min_similarity
        ]


async def _embed(client: AsyncOpenAI, model: str, texts: Sequence[str]) -> np.ndarray:
    response = await client.embeddings.create(
        model=model, input=list(texts), encoding_format="float",
    )
    embeddings = sorted(response.data, key=lambda item: item.index)
    if [item.index for item in embeddings] != list(range(len(texts))):
        raise ValueError("OpenAI returned unexpected embedding indices")

    vectors = np.asarray([item.embedding for item in embeddings], dtype=np.float32)
    if vectors.shape[1] == 0 or not np.isfinite(vectors).all() or not vectors.any(axis=1).all():
        raise ValueError("Embedding vectors must be finite and nonzero")
    faiss.normalize_L2(vectors)
    return vectors
