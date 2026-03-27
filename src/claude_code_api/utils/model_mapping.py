"""
模型名映射模块

Business Logic（为什么需要这个模块）:
    客户端可能使用 OpenAI 模型名（如 gpt-4o）或 Claude 原生名称发起请求，
    需要统一映射为 Claude Code CLI 可接受的模型参数（sonnet/opus/haiku）。

Code Logic（这个模块做什么）:
    维护 OpenAI → Claude CLI 的模型名映射表，提供 resolve_model 函数
    将任意模型名解析为 CLI 参数，未知模型名回退到默认值。
    同时提供 AVAILABLE_MODELS 列表用于 /v1/models 端点响应。
"""

# OpenAI 模型名 → Claude Code CLI 模型参数
MODEL_MAP: dict[str, str] = {
    # OpenAI 模型名映射
    "gpt-4o": "sonnet",
    "gpt-4": "opus",
    "gpt-4-turbo": "opus",
    "gpt-3.5-turbo": "haiku",
    "gpt-4o-mini": "haiku",
    # Claude 原生名直通
    "claude-opus-4-6": "opus",
    "claude-sonnet-4-6": "sonnet",
    "claude-haiku-4-5": "haiku",
    "sonnet": "sonnet",
    "opus": "opus",
    "haiku": "haiku",
}

# 可用模型列表（用于 /v1/models 端点）
AVAILABLE_MODELS: list[dict[str, str]] = [
    {"id": "claude-opus-4-6", "name": "Claude Opus 4.6"},
    {"id": "claude-sonnet-4-6", "name": "Claude Sonnet 4.6"},
    {"id": "claude-haiku-4-5", "name": "Claude Haiku 4.5"},
]


def resolve_model(model_name: str, default: str = "sonnet") -> str:
    """
    Business Logic（为什么需要这个函数）:
        客户端请求中的模型名称多种多样，需要统一转换为
        Claude Code CLI 能识别的模型参数。

    Code Logic（这个函数做什么）:
        在 MODEL_MAP 中查找 model_name，找到则返回对应的 CLI 模型参数，
        未找到则返回 default 参数指定的默认值。
    """
    return MODEL_MAP.get(model_name, default)
