import argparse
import asyncio
import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from statistics import mean
from time import perf_counter
from uuid import uuid4

import httpx
from openai import AsyncOpenAI

from agent_rag.core import AgentLoop
from agent_rag.core.rag_pipeline import _REFUSAL
from agent_rag.eval.mock_backend import create_mock_backend
from agent_rag.ingestion import load_chunks
from agent_rag.retrieval import FaissRetriever


EVAL_DIR = Path(__file__).resolve().parent
REPORT_PATH = EVAL_DIR / "report.md"


class _TraceHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.route: list[str] = []
        self.tool_calls = 0

    def emit(self, record: logging.LogRecord) -> None:
        action = getattr(record, "agent_action", None)
        if action in {"tool_call", "retrieval"}:
            self.tool_calls += 1
            status = "（失败）" if record.agent_status == "error" else ""
            self.route.append(f"{action}({record.agent_tool}){status}")
        elif action == "generate":
            self.route.append("generate")


@dataclass
class EvaluationRow:
    case_id: str
    category: str
    question: str
    route: list[str]
    answer: str
    sources: list[str]
    tool_calls: int
    latency_ms: float
    error: bool


def summarize(rows: list[EvaluationRow]) -> dict[str, int | float]:
    return {
        "总条数": len(rows),
        "工具调用次数": sum(row.tool_calls for row in rows),
        "拒答次数": sum(row.answer == _REFUSAL for row in rows),
        "平均耗时（ms）": mean(row.latency_ms for row in rows) if rows else 0.0,
        "运行错误数": sum(row.error for row in rows),
    }


def _stat_lines(rows: list[EvaluationRow]) -> list[str]:
    return [
        f"{name} {value:.2f}" if isinstance(value, float) else f"{name} {value}"
        for name, value in summarize(rows).items()
    ]


async def run_evaluation(
    *, mock: bool = True, report_path: Path = REPORT_PATH,
) -> list[EvaluationRow]:
    cases = json.loads((EVAL_DIR / "questions.json").read_text(encoding="utf-8"))
    if mock:
        model = "eval-mock"
        transport = httpx.MockTransport(create_mock_backend(cases))
        client = AsyncOpenAI(
            api_key=uuid4().hex,
            base_url="https://eval.example.invalid/v1",
            http_client=httpx.AsyncClient(transport=transport),
            max_retries=0,
        )
    else:
        model = os.environ["OPENAI_CHAT_MODEL"]
        client = AsyncOpenAI(timeout=20, max_retries=0)

    async with client:
        docs = sorted((EVAL_DIR / "documents").glob("*.md"))
        retriever = await FaissRetriever.build(
            (chunk for path in docs for chunk in load_chunks(path)), client=client,
        )
        agent = AgentLoop(client=client, model=model, retriever=retriever)
        rows = [await _run_question(agent, case) for case in cases]

    _write_report(report_path, rows, mock=mock)
    return rows


async def _run_question(agent: AgentLoop, case: dict) -> EvaluationRow:
    logger = logging.getLogger("agent_rag.core.agent_loop")
    previous_level = logger.level
    trace = _TraceHandler()
    logger.addHandler(trace)
    logger.setLevel(logging.INFO)
    started = perf_counter()
    error = False
    try:
        result = await agent.run(case["question"])
    except Exception as exc:
        result = {"answer": f"评估运行错误（{type(exc).__name__}）。", "sources": []}
        error = True
    finally:
        latency_ms = (perf_counter() - started) * 1000
        logger.removeHandler(trace)
        logger.setLevel(previous_level)
    return EvaluationRow(
        case_id=case["id"], category=case["category"], question=case["question"],
        route=trace.route, answer=result["answer"], sources=result["sources"],
        tool_calls=trace.tool_calls, latency_ms=latency_ms, error=error,
    )


def _write_report(path: Path, rows: list[EvaluationRow], *, mock: bool) -> None:
    mode = "离线 Mock" if mock else "真实 OpenAI"
    lines = [
        "# Agent 评估报告", "", f"运行模式 **{mode}**。", "",
        "耗时按单题统计，单位为毫秒。工具调用次数包含检索和参数失败的调用。", "",
        "## 汇总", "", *(f"- {line}" for line in _stat_lines(rows)), "", "## 逐题记录",
    ]
    for row in rows:
        route = " → ".join(row.route) or "无"
        sources = "、".join(row.sources) or "无"
        lines.extend([
            "", f"### {row.case_id}（{row.category}）", "", f"**问题** {row.question}",
            "", f"**路由路径** {route}", "", f"**最终回答** {row.answer}",
            "", f"**引用来源** {sources}", "", f"**耗时** {row.latency_ms:.2f} ms",
        ])
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="评估 Agent 的工具与文档路由。")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--mock", action="store_true", help="使用离线模拟（默认）。")
    modes.add_argument("--live", action="store_true", help="显式启用真实 OpenAI 请求。")
    args = parser.parse_args()
    if args.live and not all(os.environ.get(key) for key in ("OPENAI_API_KEY", "OPENAI_CHAT_MODEL")):
        parser.error("--live 需要设置 OPENAI_API_KEY 和 OPENAI_CHAT_MODEL。")

    rows = asyncio.run(run_evaluation(mock=not args.live))
    print("运行模式 " + ("真实 OpenAI" if args.live else "离线 Mock"))
    print("\n".join(_stat_lines(rows)))
    print(f"详细报告 {REPORT_PATH}")
    return int(any(row.error for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
