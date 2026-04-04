"""
API 路由模块

Business Logic（为什么需要这个模块）:
    对外暴露 OpenAI 兼容的 HTTP 接口，包括 /v1/chat/completions（对话补全）
    和 /v1/models（模型列表），使客户端可以像调用 OpenAI 一样调用 Claude Code CLI。

Code Logic（这个模块做什么）:
    定义 FastAPI 路由，将 HTTP 请求转换为 SessionManager + ClaudeRunner 的调用，
    支持流式和非流式两种响应模式，并将结果封装为 OpenAI 格式返回。
"""

import time
import logging
from uuid import uuid4

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from claude_code_api.config import get_settings, Settings
from claude_code_api.api.auth import verify_api_key
from claude_code_api.api.models import (
    ChatCompletionRequest,
    ChatCompletionResponse,
    Choice,
    ChoiceMessage,
    ModelInfo,
    ModelListResponse,
    UsageInfo,
)
from claude_code_api.utils.model_mapping import resolve_model
from claude_code_api.core.session_manager import SessionManager, SessionResult
from claude_code_api.core.claude_runner import ClaudeRunner, ClaudeResult, ClaudeRunnerError
from claude_code_api.core.stream_adapter import adapt_stream

logger: logging.Logger = logging.getLogger(__name__)

# ─── 模块级单例 ──────────────────────────────────────────────

_settings: Settings = get_settings()

session_manager: SessionManager = SessionManager(
    ttl_seconds=_settings.session_ttl_seconds,
)

_allowed_tools: list[str] | None = (
    _settings.allowed_tools if _settings.enable_web_search else None
)

claude_runner: ClaudeRunner = ClaudeRunner(
    cli_path=_settings.claude_cli_path,
    timeout=_settings.request_timeout,
    max_budget_usd=_settings.max_budget_usd,
    anthropic_api_key=_settings.anthropic_api_key,
    anthropic_base_url=_settings.anthropic_base_url,
    allowed_tools=_allowed_tools,
)

# ─── 路由 ────────────────────────────────────────────────────

router: APIRouter = APIRouter()


@router.post("/v1/chat/completions", response_model=None)
async def chat_completions(
    request: ChatCompletionRequest,
    _api_key: str = Depends(verify_api_key),
) -> ChatCompletionResponse | StreamingResponse:
    """
    Business Logic（为什么需要这个函数）:
        客户端通过 OpenAI 兼容接口发送对话请求，需要将其转发给 Claude Code CLI
        并将结果以 OpenAI 格式返回，支持流式和非流式两种模式。

    Code Logic（这个函数做什么）:
        1. 用 resolve_model 映射客户端请求的模型名
        2. 用 session_manager.get_or_create 获取或创建会话
        3. stream=False 时调用 claude_runner.run()，构建 ChatCompletionResponse
        4. stream=True 时调用 claude_runner.run_stream()，经 adapt_stream 转换后
           以 SSE StreamingResponse 返回
        5. ClaudeRunnerError 和其他异常统一返回 500
    """
    # 映射模型名
    model: str = resolve_model(request.model, default=_settings.default_model)
    request_model: str = request.model  # 保留原始模型名用于响应

    # 获取或创建会话
    session_result: SessionResult = session_manager.get_or_create(request.messages)

    request_id: str = f"chatcmpl-{uuid4().hex[:12]}"

    if not request.stream:
        # ─── 非流式 ─────────────────────────────────
        try:
            result: ClaudeResult = await claude_runner.run(
                prompt=session_result.prompt,
                session_id=session_result.session_id,
                system_prompt=session_result.system_prompt,
                model=model,
                is_new_session=session_result.is_new,
            )
        except ClaudeRunnerError as e:
            logger.error("ClaudeRunnerError: %s | stderr: %s", e, e.stderr)
            from fastapi import HTTPException
            raise HTTPException(status_code=500, detail=str(e))
        except Exception as e:
            logger.exception("chat_completions 非流式调用异常")
            from fastapi import HTTPException
            raise HTTPException(status_code=500, detail=f"内部错误: {e}")

        response: ChatCompletionResponse = ChatCompletionResponse(
            id=request_id,
            object="chat.completion",
            created=int(time.time()),
            model=request_model,
            choices=[
                Choice(
                    index=0,
                    message=ChoiceMessage(role="assistant", content=result.content),
                    finish_reason="stop",
                ),
            ],
            usage=UsageInfo(
                prompt_tokens=result.input_tokens,
                completion_tokens=result.output_tokens,
                total_tokens=result.input_tokens + result.output_tokens,
            ),
        )
        return response

    else:
        # ─── 流式 ───────────────────────────────────
        try:
            claude_stream = claude_runner.run_stream(
                prompt=session_result.prompt,
                session_id=session_result.session_id,
                system_prompt=session_result.system_prompt,
                model=model,
                is_new_session=session_result.is_new,
            )
            sse_stream = adapt_stream(
                claude_stream=claude_stream,
                request_id=request_id,
                model=request_model,
            )
        except ClaudeRunnerError as e:
            logger.error("ClaudeRunnerError (stream): %s | stderr: %s", e, e.stderr)
            from fastapi import HTTPException
            raise HTTPException(status_code=500, detail=str(e))
        except Exception as e:
            logger.exception("chat_completions 流式调用异常")
            from fastapi import HTTPException
            raise HTTPException(status_code=500, detail=f"内部错误: {e}")

        return StreamingResponse(
            content=sse_stream,
            media_type="text/event-stream",
        )


@router.get("/v1/models")
async def list_models(
    _api_key: str = Depends(verify_api_key),
) -> ModelListResponse:
    """
    Business Logic（为什么需要这个函数）:
        客户端需要查询当前服务支持哪些模型，以便在 UI 或代码中选择合适的模型。

    Code Logic（这个函数做什么）:
        遍历 AVAILABLE_MODELS 列表，为每个模型构建 ModelInfo 对象，
        返回 OpenAI 格式的 ModelListResponse。
    """
    created_timestamp: int = 1700000000  # 固定时间戳

    models: list[ModelInfo] = [
        ModelInfo(
            id=m,
            object="model",
            created=created_timestamp,
            owned_by="anthropic",
        )
        for m in _settings.available_models
    ]

    return ModelListResponse(object="list", data=models)
