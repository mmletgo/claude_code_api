"""流式适配器模块 - 将 Claude Code 的 stream-json 输出转换为 OpenAI SSE 格式"""

import json
import time
from collections.abc import AsyncIterator


async def adapt_stream(
    claude_stream: AsyncIterator[str],
    request_id: str,
    model: str,
) -> AsyncIterator[str]:
    """
    Business Logic（为什么需要这个函数）:
        OpenAI 客户端期望 SSE 格式的流式响应，需要将 Claude Code 的
        stream-json 逐行输出转换为 OpenAI 格式。

    Code Logic（这个函数做什么）:
        Claude Code 使用 --include-partial-messages 后，流式输出格式为：
        - {"type":"system",...} → 系统初始化，跳过
        - {"type":"stream_event","event":{"type":"message_start",...}} → 消息开始
        - {"type":"stream_event","event":{"type":"content_block_delta","delta":{"type":"text_delta","text":"..."}}} → 文本增量
        - {"type":"stream_event","event":{"type":"message_delta","delta":{"stop_reason":"end_turn"}}} → 结束信号
        - {"type":"stream_event","event":{"type":"message_stop"}} → 消息结束
        - {"type":"assistant",...} → 完整消息（忽略，因为已通过 delta 流式发送）
        - {"type":"result",...} → 最终结果

        转换为 OpenAI SSE：data: {chunk_json}\n\n，最后 data: [DONE]\n\n
    """
    sent_role: bool = False

    async for line in claude_stream:
        try:
            data: dict = json.loads(line)
        except (json.JSONDecodeError, ValueError):
            continue

        top_type: str = data.get("type", "")

        # 处理 stream_event 包裹的事件
        if top_type == "stream_event":
            event: dict = data.get("event", {})
            event_type: str = event.get("type", "")

            if event_type == "message_start" and not sent_role:
                # 发送初始 role chunk
                chunk_json: str = _make_chunk_json(
                    request_id=request_id,
                    model=model,
                    content="",
                    role="assistant",
                )
                yield f"data: {chunk_json}\n\n"
                sent_role = True

            elif event_type == "content_block_delta":
                # 文本增量
                delta: dict = event.get("delta", {})
                if delta.get("type") == "text_delta":
                    text: str = delta.get("text", "")
                    if text:
                        chunk_json = _make_chunk_json(
                            request_id=request_id,
                            model=model,
                            content=text,
                        )
                        yield f"data: {chunk_json}\n\n"

            elif event_type == "message_delta":
                # 检查是否有 stop_reason
                delta = event.get("delta", {})
                stop_reason: str | None = delta.get("stop_reason")
                if stop_reason:
                    chunk_json = _make_chunk_json(
                        request_id=request_id,
                        model=model,
                        finish_reason="stop",
                    )
                    yield f"data: {chunk_json}\n\n"

            # content_block_start, content_block_stop, message_stop → 跳过

        elif top_type == "assistant" and not sent_role:
            # 兜底：如果没有 stream_event（无 --include-partial-messages 时的格式）
            # 从完整 assistant 消息中提取内容一次性发送
            chunk_json = _make_chunk_json(
                request_id=request_id,
                model=model,
                content="",
                role="assistant",
            )
            yield f"data: {chunk_json}\n\n"
            sent_role = True

            message: dict = data.get("message", {})
            content_blocks: list = message.get("content", [])
            for block in content_blocks:
                if block.get("type") == "text":
                    text = block.get("text", "")
                    if text:
                        chunk_json = _make_chunk_json(
                            request_id=request_id,
                            model=model,
                            content=text,
                        )
                        yield f"data: {chunk_json}\n\n"

            chunk_json = _make_chunk_json(
                request_id=request_id,
                model=model,
                finish_reason="stop",
            )
            yield f"data: {chunk_json}\n\n"

        # system, result 等类型 → 跳过

    # 流结束标记
    yield "data: [DONE]\n\n"


def _make_chunk_json(
    request_id: str,
    model: str,
    content: str | None = None,
    role: str | None = None,
    finish_reason: str | None = None,
) -> str:
    """
    Business Logic（为什么需要这个函数）:
        OpenAI 流式响应的每个 chunk 都有固定的 JSON 结构，需要按规范构建

    Code Logic（这个函数做什么）:
        构建单个 OpenAI chat completion chunk 的 JSON 字符串。
        结构符合 OpenAI API 的 ChatCompletionChunk 规范。
    """
    delta: dict[str, str] = {}
    if role is not None:
        delta["role"] = role
    if content is not None:
        delta["content"] = content

    choice: dict = {
        "index": 0,
        "delta": delta,
        "finish_reason": finish_reason,
    }

    chunk: dict = {
        "id": request_id,
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": model,
        "choices": [choice],
    }

    return json.dumps(chunk, ensure_ascii=False)
