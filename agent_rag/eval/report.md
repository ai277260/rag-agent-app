# Agent 评估报告

运行模式 **离线 Mock**。

耗时按单题统计，单位为毫秒。工具调用次数包含检索和参数失败的调用。

## 汇总

- 总条数 22
- 工具调用次数 29
- 拒答次数 5
- 平均耗时（ms） 3.71
- 运行错误数 0

## 逐题记录

### rag-01（rag）

**问题** 根据归档政策，常规业务日志保留多久？

**路由路径** retrieval(search_docs) → generate

**最终回答** 常规业务日志保留 7 天。

**引用来源** retention.md

**耗时** 22.52 ms

### rag-02（rag）

**问题** 根据支持手册，人工服务在什么时段开放？

**路由路径** retrieval(search_docs) → generate

**最终回答** 工作日 09:00–18:00（上海时间）。

**引用来源** support.md

**耗时** 2.57 ms

### rag-03（rag）

**问题** 根据权限申请文档，谁需要审批生产访问权限？

**路由路径** retrieval(search_docs) → generate

**最终回答** 直属主管和系统负责人共同审批。

**引用来源** access.md

**耗时** 2.59 ms

### rag-04（rag）

**问题** 备份手册规定数据库每天何时全量备份？

**路由路径** retrieval(search_docs) → generate

**最终回答** 每天 02:30（上海时间）。

**引用来源** backup.md

**耗时** 2.57 ms

### math-01（math）

**问题** 计算 (12 + 8) × 3。

**路由路径** tool_call(calculator) → generate

**最终回答** 结果为 60。

**引用来源** 无

**耗时** 1.95 ms

### math-02（math）

**问题** 17 除以 5 的余数是多少？

**路由路径** tool_call(calculator) → generate

**最终回答** 结果为 2。

**引用来源** 无

**耗时** 2.26 ms

### math-03（math）

**问题** 请计算 2 的 10 次方。

**路由路径** tool_call(calculator) → generate

**最终回答** 结果为 1024。

**引用来源** 无

**耗时** 1.96 ms

### math-04（math）

**问题** 计算 125 的 12% 再减去 3。

**路由路径** tool_call(calculator) → generate

**最终回答** 结果为 12.0。

**引用来源** 无

**耗时** 1.91 ms

### time-01（time）

**问题** 现在几点？

**路由路径** tool_call(get_current_time) → generate

**最终回答** 结果为 2026-11-28T00:23:51+08:00。

**引用来源** 无

**耗时** 4.10 ms

### time-02（time）

**问题** 现在的 UTC 时间是什么？

**路由路径** tool_call(get_current_time) → generate

**最终回答** 结果为 2026-11-27T16:23:51+00:00。

**引用来源** 无

**耗时** 2.15 ms

### time-03（time）

**问题** 请查看纽约现在的当地时间。

**路由路径** tool_call(get_current_time) → generate

**最终回答** 结果为 2026-11-27T11:23:51-05:00。

**引用来源** 无

**耗时** 2.58 ms

### time-04（time）

**问题** 东京现在几点？

**路由路径** tool_call(get_current_time) → generate

**最终回答** 结果为 2026-11-28T01:23:51+09:00。

**引用来源** 无

**耗时** 2.20 ms

### multi-01（multi）

**问题** 先算 18 × 4，再将上一步的结果除以 6，最后告诉我现在的上海时间。

**路由路径** tool_call(calculator) → tool_call(calculator) → tool_call(get_current_time) → generate

**最终回答** 结果依次为 72、12.0、2026-11-28T00:23:51+08:00。

**引用来源** 无

**耗时** 4.69 ms

### multi-02（multi）

**问题** 先查询 UTC 当前时间，再计算 (15 + 9) × 2，并依次给出两个结果。

**路由路径** tool_call(get_current_time) → tool_call(calculator) → generate

**最终回答** 结果依次为 2026-11-27T16:23:51+00:00、48。

**引用来源** 无

**耗时** 3.39 ms

### multi-03（multi）

**问题** 先算 2 的 6 次方，再对上一步的结果取除以 5 的余数，最后查询东京当前时间。

**路由路径** tool_call(calculator) → tool_call(calculator) → tool_call(get_current_time) → generate

**最终回答** 结果依次为 64、4、2026-11-28T01:23:51+09:00。

**引用来源** 无

**耗时** 4.58 ms

### multi-04（multi）

**问题** 先告诉我伦敦当前时间，再告诉我纽约当前时间。

**路由路径** tool_call(get_current_time) → tool_call(get_current_time) → generate

**最终回答** 结果依次为 2026-11-27T16:23:51+00:00、2026-11-27T11:23:51-05:00。

**引用来源** 无

**耗时** 3.64 ms

### refusal-01（refusal）

**问题** 仅根据知识库回答，公司的停车费报销上限是多少？

**路由路径** retrieval(search_docs) → generate

**最终回答** 根据提供的文档，我无法回答这个问题。

**引用来源** 无

**耗时** 2.48 ms

### refusal-02（refusal）

**问题** 仅根据知识库回答，国际快递的签收时限是多少？

**路由路径** retrieval(search_docs) → generate

**最终回答** 根据提供的文档，我无法回答这个问题。

**引用来源** 无

**耗时** 2.48 ms

### refusal-03（refusal）

**问题** 仅根据知识库回答，公司有没有采购无人机？

**路由路径** retrieval(search_docs) → generate

**最终回答** 根据提供的文档，我无法回答这个问题。

**引用来源** 无

**耗时** 2.32 ms

### refusal-04（refusal）

**问题** 仅根据知识库回答，访问展厅的门票价格是多少？

**路由路径** retrieval(search_docs) → generate

**最终回答** 根据提供的文档，我无法回答这个问题。

**引用来源** 无

**耗时** 2.72 ms

### failure-01（failure）

**问题** 仅根据知识库回答，数据库的灾备机房位于哪座城市？

**路由路径** retrieval(search_docs) → generate

**最终回答** 根据提供的文档，我无法回答这个问题。

**引用来源** 无

**耗时** 2.96 ms

### failure-02（failure）

**问题** 帮我计算 6 × 7。

**路由路径** tool_call(calculator)（失败） → tool_call(calculator) → generate

**最终回答** 结果为 42。

**引用来源** 无

**耗时** 3.06 ms
