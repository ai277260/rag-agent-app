from openai.types.chat import ChatCompletionToolParam


TOOL_DEFINITIONS: tuple[ChatCompletionToolParam, ...] = (
    {
        "type": "function",
        "function": {
            "name": "calculator",
            "description": "计算数学表达式，支持括号、正负号、+、-、*、/、//、% 和 **。",
            "parameters": {
                "type": "object",
                "properties": {"expression": {"type": "string", "maxLength": 256}},
                "required": ["expression"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_current_time",
            "description": "返回指定 IANA 时区的当前时间，默认使用 Asia/Shanghai。",
            "parameters": {
                "type": "object",
                "properties": {
                    "timezone": {"type": "string", "default": "Asia/Shanghai", "maxLength": 128},
                },
                "required": [],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_docs",
            "description": "检索本地知识库，返回支持文档问答的原文片段及来源。",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string", "minLength": 1}},
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
)
