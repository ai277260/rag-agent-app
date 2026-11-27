# RAG + Tool Calling Agent

项目使用 Python 3.11+ 和原生 OpenAI SDK。它可以在本地文档上做带引用的问答，也可以由模型发起计算、查时间和知识库检索。

## 启动 HTTP API

安装项目依赖后，在环境中设置 `OPENAI_API_KEY` 和 `OPENAI_CHAT_MODEL`。可选的 `RAG_DOCUMENTS_DIR` 指向待索引的 Markdown 或 PDF 目录。索引在应用启动时构建，未配置目录时使用空索引。

```sh
python -m uvicorn agent_rag.api.main:app
```

向 `POST /chat` 发送 `{"query":"现在几点？"}`，接口返回 `{"answer":"...","sources":[]}`。文档问答的 `sources` 包含实际引用的文件名。

## 运行评估

在仓库根目录安装项目和测试依赖，然后进入 `agent_rag/`。

```sh
python -m pip install -e ".[test]"
cd agent_rag
python -m pytest tests/ -q
python eval/run_eval.py
```

评估默认使用离线 Mock，也可显式传入 `--mock`。题集位于 [eval/questions.json](eval/questions.json)，知识库位于 [eval/documents/](eval/documents/)，逐题结果写入 [eval/report.md](eval/report.md)。模拟层提供预设的模型路由和答案，以及用于本地 FAISS 检索的固定向量。Agent 循环、FAISS 搜索、计算器、时区查询、引用校验和日志统计均实际执行。离线结果用于验证链路行为，模型的真实路由准确率和生成质量需要用真实模型测量。

显式传入 `--live` 时，脚本读取环境变量 `OPENAI_API_KEY` 和 `OPENAI_CHAT_MODEL`，向配置的 OpenAI 服务发送文档文本和问题，并更新同一份报告。平均耗时按单题计入 Agent 运行时间，索引构建在计时前完成。工具调用次数包含检索及失败的工具调用。

## RAG 完整链路

`Document → Chunk → Embed → Retrieve → Prompt → LLM`

1. **Document**。Markdown 经 Python-Markdown 提取纯文本，带文本层的 PDF 由 pypdf 逐页提取。
2. **Chunk**。按字符滑动切分，使用 `chunk_size` 和 `overlap` 保留相邻片段的重叠内容。每个片段保存来源文件名。
3. **Embed**。调用 OpenAI Embeddings 批量向量化片段，归一化后写入本地内存 FAISS 索引。
4. **Retrieve**。使用同一个 Embedding 模型向量化问题，按余弦相似度取前 `top_k` 个片段，并移除低于阈值的候选。阈值默认是 `0.7`，可通过 `FaissRetriever.build(min_similarity=...)` 调整。
5. **Prompt**。把问题和带片段 ID 的检索上下文交给 LLM。系统提示要求仅根据上下文作答，证据不足时回答不知道。Agent 路径通过 `search_docs` 将上下文作为工具消息交回模型。
6. **LLM**。模型返回答案和支持它的片段 ID。应用校验 ID，映射为来源文件名并按引用顺序去重，最终返回 `{"answer": "...", "sources": [...]}`。召回为空、模型表示不知道或返回无效引用时，应用返回拒答和空来源列表。

## 工具调用和普通函数调用的区别

普通函数调用由代码预先指定要执行的函数，并直接传入参数。Tool Calling 中，代码给模型提供工具名称、用途和 JSON Schema，**LLM 是调用意图的发起者**。模型选择工具并返回 `tool_calls`，应用校验参数、执行本地函数，再用对应的 `tool_call_id` 把结果交回模型。

模型可以根据第一次结果发起下一次调用。例如 `multi-01` 用第一次计算结果构造第二次表达式，随后查上海时间。Agent 记录路由和耗时，最多运行 5 轮。

## 失败 Case 分析

| 用例 | 观察到的行为 | 剩余风险与改进方向 |
| --- | --- | --- |
| `refusal-04` 多义词和主题错配 | “访问展厅”查询被模拟成权限主题，生产系统权限文档被召回，但上下文没有票价，最终拒答。 | 相似度排序可能把术语相同、主题不同的片段排在前面。可用人工标注的相关片段验证重排、查询消歧或相似度阈值。 |
| `failure-01` 模型编造结论 | 模拟模型给出了资料中没有的机房城市，并引用不存在的片段 ID。应用拒答并清空来源。 | 有效 ID 只能证明片段被召回。模型仍可能把一个有效片段用于不受支持的结论。可用人工标注的答案与证据对验证这类错误。 |
| `failure-02` 工具参数解析失败 | 第一次计算返回截断的参数 JSON。Agent 把解析错误按原调用 ID 回传，第二次参数合法，得到 42。 | 模型可能重复提交无效参数。日志可定位失败轮次，5 轮上限结束重复调用。 |
