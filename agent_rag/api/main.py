import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Request
from openai import AsyncOpenAI
from pydantic import BaseModel, StringConstraints

from agent_rag.core import AgentLoop
from agent_rag.ingestion import load_chunks
from agent_rag.retrieval import FaissRetriever


class ChatRequest(BaseModel):
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class ChatResponse(BaseModel):
    answer: str
    sources: list[str]


def create_app(agent: AgentLoop | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if agent is not None:
            app.state.agent = agent
            yield
            return

        model = os.environ.get("OPENAI_CHAT_MODEL")
        if not model:
            raise RuntimeError("OPENAI_CHAT_MODEL must be set")
        docs = []
        if directory := os.environ.get("RAG_DOCUMENTS_DIR"):
            path = Path(directory)
            if not path.is_dir():
                raise ValueError("RAG_DOCUMENTS_DIR must be an existing directory")
            docs = sorted(
                item for item in path.rglob("*")
                if item.is_file() and item.suffix.lower() in {".md", ".markdown", ".pdf"}
            )

        async with AsyncOpenAI() as client:
            retriever = await FaissRetriever.build(
                (chunk for doc in docs for chunk in load_chunks(doc)), client=client,
            )
            app.state.agent = AgentLoop(client=client, model=model, retriever=retriever)
            yield

    app = FastAPI(title="RAG + Tool Calling Agent", lifespan=lifespan)

    @app.post("/chat")
    async def chat(payload: ChatRequest, request: Request) -> ChatResponse:
        active_agent: AgentLoop = request.app.state.agent
        return ChatResponse(**await active_agent.run(payload.query))

    return app


app = create_app()
