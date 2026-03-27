"""
OpenAI Chat Completions 兼容的请求/响应 Pydantic v2 模型

Business Logic（为什么需要这个模块）:
    本服务对外暴露 OpenAI Chat Completions 格式的 API，需要严格定义
    请求体和响应体的数据结构，确保与 OpenAI SDK 客户端兼容。

Code Logic（这个模块做什么）:
    使用 Pydantic v2 定义全部请求/响应模型，包括普通响应和流式 (SSE) 响应
    所需的 Chunk 结构，以及 /v1/models 端点的模型列表结构。
"""

from typing import Literal

from pydantic import BaseModel


# ─── 请求模型 ───────────────────────────────────────────────


class ChatMessage(BaseModel):
    """单条聊天消息，包含角色和内容。"""

    role: Literal["system", "user", "assistant"]
    content: str


class ChatCompletionRequest(BaseModel):
    """
    OpenAI Chat Completions 请求体。

    Business Logic（为什么需要这个类）:
        客户端使用 OpenAI SDK 发送的请求需要被正确解析，
        字段名和类型与 OpenAI API 保持一致。

    Code Logic（这个类做什么）:
        定义 model、messages 等必填/可选字段，stream 默认 False。
    """

    model: str
    messages: list[ChatMessage]
    stream: bool = False
    temperature: float | None = None
    max_tokens: int | None = None
    top_p: float | None = None
    stop: str | list[str] | None = None


# ─── 非流式响应模型 ─────────────────────────────────────────


class ChoiceMessage(BaseModel):
    """响应中单个 choice 包含的消息。"""

    role: str
    content: str


class Choice(BaseModel):
    """响应中的单个选项。"""

    index: int
    message: ChoiceMessage
    finish_reason: str


class UsageInfo(BaseModel):
    """Token 使用量统计。"""

    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


class ChatCompletionResponse(BaseModel):
    """
    非流式 Chat Completion 完整响应。

    Business Logic（为什么需要这个类）:
        客户端期望收到标准 OpenAI 格式的 JSON 响应，
        包含 id、choices、usage 等字段。

    Code Logic（这个类做什么）:
        定义完整响应结构，object 字段固定为 "chat.completion"。
    """

    id: str
    object: Literal["chat.completion"]
    created: int
    model: str
    choices: list[Choice]
    usage: UsageInfo


# ─── 流式响应模型 ─────────────────────────────────────────


class DeltaMessage(BaseModel):
    """流式响应中的增量消息片段。"""

    role: str | None = None
    content: str | None = None


class ChunkChoice(BaseModel):
    """流式响应中的单个选项。"""

    index: int
    delta: DeltaMessage
    finish_reason: str | None = None


class ChatCompletionChunk(BaseModel):
    """
    流式 (SSE) Chat Completion 单个 chunk。

    Business Logic（为什么需要这个类）:
        流式模式下客户端逐块接收响应，每个 chunk 需符合
        OpenAI SSE 格式规范。

    Code Logic（这个类做什么）:
        定义单个 chunk 结构，object 字段固定为 "chat.completion.chunk"。
    """

    id: str
    object: Literal["chat.completion.chunk"]
    created: int
    model: str
    choices: list[ChunkChoice]


# ─── 模型列表响应 ─────────────────────────────────────────


class ModelInfo(BaseModel):
    """单个模型的信息。"""

    id: str
    object: Literal["model"]
    created: int
    owned_by: str


class ModelListResponse(BaseModel):
    """
    /v1/models 端点的响应。

    Business Logic（为什么需要这个类）:
        客户端通过 /v1/models 查询可用模型列表，
        需要返回与 OpenAI 格式兼容的响应。

    Code Logic（这个类做什么）:
        定义模型列表结构，object 字段固定为 "list"。
    """

    object: Literal["list"]
    data: list[ModelInfo]
