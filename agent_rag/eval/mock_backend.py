import json
from collections.abc import Callable

import httpx


_TOPICS = ("归档政策", "支持手册", "权限申请", "备份手册")


def create_mock_backend(cases: list[dict]) -> Callable[[httpx.Request], httpx.Response]:
    """Simulate the OpenAI transport while running FAISS and local tools as usual."""
    by_question = {case["question"]: case for case in cases}

    def respond(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        if request.url.path == "/v1/embeddings":
            return httpx.Response(200, json={
                "object": "list",
                "model": payload["model"],
                "usage": {"prompt_tokens": 0, "total_tokens": 0},
                "data": [
                    {"object": "embedding", "index": index, "embedding": _vector(text)}
                    for index, text in enumerate(payload["input"])
                ],
            })
        if request.url.path == "/v1/chat/completions":
            messages = payload["messages"]
            case = by_question[messages[1]["content"]]
            results = [json.loads(msg["content"]) for msg in messages if msg["role"] == "tool"]
            return _chat_response(payload["model"], case, results)
        return httpx.Response(404)

    return respond


def _vector(text: str) -> list[float]:
    topic = next((index for index, label in enumerate(_TOPICS) if label in text), len(_TOPICS))
    return [float(index == topic) for index in range(len(_TOPICS) + 1)]


def _chat_response(model: str, case: dict, results: list[dict]) -> httpx.Response:
    message: dict = {"role": "assistant"}
    step = len(results)
    if step < len(case["calls"]):
        call = case["calls"][step]
        raw_arguments = call.get("raw_arguments")
        if raw_arguments is None:
            arguments = dict(call["arguments"])
            expression = arguments.get("expression", "")
            if "{previous}" in expression:
                arguments["expression"] = expression.format(previous=results[-1]["result"])
            raw_arguments = json.dumps(arguments, ensure_ascii=False)
        message["tool_calls"] = [{
            "id": f'{case["id"]}-{step + 1}',
            "type": "function",
            "function": {"name": call["name"], "arguments": raw_arguments},
        }]
        finish_reason = "tool_calls"
    else:
        message["content"] = _final_content(case, results)
        finish_reason = "stop"
    return httpx.Response(200, json={
        "id": f'eval-{case["id"]}-{step}',
        "object": "chat.completion",
        "model": model,
        "created": 0,
        "choices": [{"index": 0, "finish_reason": finish_reason, "message": message}],
    })


def _final_content(case: dict, results: list[dict]) -> str:
    if any(call["name"] == "search_docs" for call in case["calls"]):
        citation_id = case.get("invalid_citation")
        if citation_id is None:
            citation_id = next(
                (chunk["id"] for result in results for chunk in result.get("chunks", [])
                 if chunk["source"] == case.get("source")),
                None,
            )
        response = (
            {"answer": case["answer"], "citation_ids": [citation_id]} if citation_id is not None
            else {"answer": "不知道", "citation_ids": []}
        )
        return json.dumps(response, ensure_ascii=False)

    values = [str(result["result"]) for result in results if "result" in result]
    if not values:
        return "工具未能生成结果。"
    return "结果依次为 " + "、".join(values) + "。" if len(values) > 1 else f"结果为 {values[0]}。"
