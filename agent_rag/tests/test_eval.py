from collections import Counter
from pathlib import Path

import pytest

from agent_rag.eval.run_eval import run_evaluation, summarize


@pytest.mark.asyncio
async def test_offline_eval_runs_all_cases_and_writes_report(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    report_path = tmp_path / "report.md"

    rows = await run_evaluation(report_path=report_path)

    assert Counter(row.category for row in rows) == {
        "rag": 4, "math": 4, "time": 4, "multi": 4, "refusal": 4, "failure": 2,
    }
    by_id = {row.case_id: row for row in rows}
    assert len(by_id) == len(rows)
    stats = summarize(rows)
    assert stats["总条数"] == 22
    assert stats["工具调用次数"] > 0
    assert stats["拒答次数"] > 0
    assert stats["平均耗时（ms）"] > 0
    assert stats["运行错误数"] == 0

    rag = by_id["rag-01"]
    assert rag.route == ["retrieval(search_docs)", "generate"]
    assert rag.sources == ["retention.md"]
    assert "7 天" in rag.answer

    multi = by_id["multi-01"]
    assert multi.route == [
        "tool_call(calculator)", "tool_call(calculator)", "tool_call(get_current_time)", "generate",
    ]
    assert "72、12.0" in multi.answer
    assert "+08:00" in multi.answer
    assert "无法回答" in by_id["refusal-04"].answer
    assert "无法回答" in by_id["failure-01"].answer
    assert by_id["failure-01"].sources == []

    recovered = by_id["failure-02"]
    assert recovered.route == ["tool_call(calculator)（失败）", "tool_call(calculator)", "generate"]
    assert recovered.answer == "结果为 42。"

    report = report_path.read_text(encoding="utf-8")
    assert "离线 Mock" in report
    assert f'工具调用次数 {stats["工具调用次数"]}' in report
    assert f'拒答次数 {stats["拒答次数"]}' in report
    for row in rows:
        assert f"### {row.case_id}" in report
        assert f"**问题** {row.question}" in report
        assert f"**路由路径** {' → '.join(row.route)}" in report
        assert f"**最终回答** {row.answer}" in report
