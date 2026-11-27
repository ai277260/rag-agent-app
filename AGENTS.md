# RAG + Tool Calling Agent 项目约定

## 技术栈

- Python 3.11+ 和 FastAPI。
- LLM SDK 以 `openai` 为主。使用原生代码手写 RAG 和 Agent 循环，禁止使用 LangChain、LlamaIndex 等重型黑盒框架。
- 文档解析使用 `pypdf`（PDF）和 `markdown`（MD）。
- 向量检索使用本地 `faiss-cpu` 或 `chromadb`，不依赖外部服务器。
- 测试使用 `pytest`、`pytest-asyncio` 和 `respx`，严禁测试发起真实网络请求。

## 目录结构

```text
agent_rag/
├── ingestion/      # 文档解析、切分
├── retrieval/      # Embedding、向量库封装
├── tools/          # 工具定义与执行逻辑
├── core/           # Agent 主循环、路由逻辑、RAG 拼装
├── eval/           # 评估脚本与测试集
├── api/            # FastAPI 路由
├── tests/          # pytest 测试
└── README.md
```

## 硬约束

1. 严禁硬编码 API Key。
2. 文档切分必须支持 overlap（重叠），防止上下文断裂。
3. RAG 回答必须返回引用的文档 ID 或片段。检索不到相关内容时，必须明确拒绝回答（“根据提供的文档，我无法回答...”）。
4. Agent 必须记录步骤 Trace。每一步都要记录该步是检索、调用工具还是直接生成，以及对应的 latency（耗时）。
5. 工具定义必须符合 OpenAI Tool Calling 规范。
6. 每轮任务必须附带 pytest 测试，测试全绿才算完成。

## Skill 路由规则

当用户查找与电商、跨境电商相关的技能（涉及 Amazon、Shopee、TikTok Shop、eBay、Walmart、Temu、Shopify、速卖通、Lazada 等平台，或选品、广告、物流、关键词、竞品分析、Listing 优化、评论分析等电商领域），必须使用 /e-commerce-find-skills，不要使用 /find-skills。
仅当 /e-commerce-find-skills 搜索无结果时，才回退到 /find-skills。
