# 🤖 RAG + Tool Calling Agent (Production Ready)

本项目是一个从 0 到 1 原生构建的（不依赖 LangChain 等重型黑盒框架）RAG + Agent 应用。基于 FastAPI 暴露标准 HTTP 服务，能够读取本地 Markdown/PDF 文档，通过 FAISS 进行向量检索，并支持自主路由调用工具（计算器、时间查询等）回答问题。

## ✨ 核心特性 (Features)

- **🔍 企业级 RAG 检索**：实现带 `overlap` 的滑动窗口切分，使用 `FAISS` 进行向量化检索。
- **🛡️ 防幻觉与安全兜底**：引入 **相似度阈值（0.7）** 剔除低质召回；配合强约束 Prompt 实现“检索不到强制拒答”，杜绝大模型胡编乱造。
- **🧠 多步推理 Agent Loop**：原生实现 OpenAI Tool Calling 循环，支持自主决定“查文档”、“调工具”或“直接回答”，内置 5 步防死循环限制。
- **🔒 安全工具执行**：自研 `AST` 白名单计算器，彻底杜绝 `eval()` 引发的任意代码执行漏洞；支持 Windows 兼容的时区查询。
- **🧪 严苛的自动化测试与评估**：**50 个 Pytest 全绿**（基于 `respx` 全网络 Mock），包含 22 道题的真实场景自动化评估集（覆盖拒答、多步工具串联等长尾 Case）。

## 🚀 快速启动 (Quick Start)

```bash
# 1. 安装依赖
pip install -r requirements.txt # 或 pip install .

# 2. 运行测试集（无需真实 API Key，全 Mock）
python -m pytest tests/ -q

# 3. 运行自动化评估（离线模拟评估报告）
python eval/run_eval.py

# 4. 启动 API 服务
uvicorn agent_rag.api.main:app --reload --port 8000
