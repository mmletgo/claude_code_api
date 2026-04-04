"""Claude CLI 运行器模块 - 封装 Claude Code CLI 子进程调用"""

import asyncio
import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from collections.abc import AsyncIterator

_NEUTRAL_CWD: str = str(Path.home())


@dataclass
class ClaudeResult:
    """
    非流式调用 Claude Code CLI 的返回结果。
    """

    content: str
    """响应文本"""

    input_tokens: int
    """输入 token 数"""

    output_tokens: int
    """输出 token 数"""

    total_cost_usd: float
    """总费用"""

    session_id: str
    """会话 ID"""

    duration_ms: int
    """耗时（毫秒）"""


class ClaudeRunnerError(Exception):
    """Claude CLI 运行时错误"""

    def __init__(self, message: str, stderr: str = "") -> None:
        """
        Business Logic（为什么需要这个函数）:
            CLI 调用可能失败，需要将错误信息传递给调用方

        Code Logic（这个函数做什么）:
            封装错误消息和 stderr 输出
        """
        super().__init__(message)
        self.stderr: str = stderr


class ClaudeRunner:
    """
    Business Logic:
        需要通过 CLI 子进程调用 Claude Code，支持流式和非流式两种模式。

    Code Logic:
        使用 asyncio.create_subprocess_exec 异步调用 claude -p 命令，
        prompt 通过 stdin 传递（避免命令行长度限制和转义问题）。
    """

    def __init__(
        self,
        cli_path: str = "claude",
        timeout: int = 300,
        max_budget_usd: float | None = None,
        anthropic_api_key: str | None = None,
        anthropic_base_url: str | None = None,
        allowed_tools: list[str] | None = None,
    ) -> None:
        """
        Business Logic（为什么需要这个函数）:
            初始化 CLI 运行器，配置可执行路径、超时、预算限制以及 Anthropic API 连接参数

        Code Logic（这个函数做什么）:
            存储配置参数供后续调用使用，构建子进程环境变量（注入 API key 和 base URL）
        """
        self._cli_path: str = cli_path
        self._timeout: int = timeout
        self._max_budget_usd: float | None = max_budget_usd
        self._allowed_tools: list[str] | None = allowed_tools
        self._env: dict[str, str] | None = self._build_env(
            anthropic_api_key, anthropic_base_url
        )

    @staticmethod
    def _build_env(
        api_key: str | None,
        base_url: str | None,
    ) -> dict[str, str] | None:
        """
        Business Logic（为什么需要这个函数）:
            Claude CLI 通过环境变量 ANTHROPIC_API_KEY / ANTHROPIC_BASE_URL 读取连接配置，
            需要在子进程中注入这些变量以支持自定义 API 端点和密钥

        Code Logic（这个函数做什么）:
            如果配置了 api_key 或 base_url，则复制当前环境变量并覆盖对应项；
            否则返回 None（子进程继承父进程环境）
        """
        if not api_key and not base_url:
            return None
        env: dict[str, str] = os.environ.copy()
        if api_key:
            env["ANTHROPIC_API_KEY"] = api_key
        if base_url:
            env["ANTHROPIC_BASE_URL"] = base_url
        return env

    def _build_args(
        self,
        session_id: str,
        system_prompt: str | None,
        model: str,
        is_new_session: bool,
        stream: bool,
    ) -> list[str]:
        """
        Business Logic（为什么需要这个函数）:
            根据请求参数构建 CLI 命令参数列表

        Code Logic（这个函数做什么）:
            构建参数列表，prompt 不在参数中（通过 stdin 传入）。
            基础参数: [cli_path, "-p", "--session-id", session_id,
                       "--model", model, "--permission-mode", "auto", "--bare"]
            非流式: 加 --output-format json
            流式: 加 --output-format stream-json --verbose
            新会话: 加 --system-prompt "..."
            工具禁用: 加 --allowedTools ""
            预算: 加 --max-budget-usd
        """
        args: list[str] = [
            self._cli_path,
            "-p",
            "--session-id",
            session_id,
            "--model",
            model,
            "--permission-mode",
            "auto",
            "--bare",
        ]

        # 输出格式
        if stream:
            args.extend([
                "--output-format", "stream-json",
                "--verbose",
                "--include-partial-messages",
            ])
        else:
            args.extend(["--output-format", "json"])

        # 新会话时设置 system prompt
        if is_new_session and system_prompt:
            args.extend(["--system-prompt", system_prompt])

        # 工具控制
        if self._allowed_tools:
            args.extend(["--allowedTools", ",".join(self._allowed_tools)])
        else:
            args.extend(["--allowedTools", ""])

        # 预算限制
        if self._max_budget_usd is not None:
            args.extend(["--max-budget-usd", str(self._max_budget_usd)])

        return args

    async def run(
        self,
        prompt: str,
        session_id: str,
        system_prompt: str | None,
        model: str,
        is_new_session: bool,
    ) -> ClaudeResult:
        """
        Business Logic（为什么需要这个函数）:
            非流式调用 Claude Code CLI，等待完整响应返回

        Code Logic（这个函数做什么）:
            1. 构建参数（stream=False）
            2. create_subprocess_exec 执行，通过 stdin 传入 prompt
            3. 等待完成（带超时）
            4. 解析 JSON 输出
            5. 构建 ClaudeResult 返回
        """
        args: list[str] = self._build_args(
            session_id=session_id,
            system_prompt=system_prompt,
            model=model,
            is_new_session=is_new_session,
            stream=False,
        )

        process: asyncio.subprocess.Process = (
            await asyncio.create_subprocess_exec(
                *args,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=self._env,
                cwd=_NEUTRAL_CWD,
            )
        )

        try:
            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                process.communicate(input=prompt.encode("utf-8")),
                timeout=self._timeout,
            )
        except asyncio.TimeoutError:
            process.kill()
            await process.wait()
            raise ClaudeRunnerError(
                f"Claude CLI 调用超时（{self._timeout}秒）"
            )

        stdout_str: str = stdout_bytes.decode("utf-8", errors="replace")
        stderr_str: str = stderr_bytes.decode("utf-8", errors="replace")

        if process.returncode != 0:
            raise ClaudeRunnerError(
                f"Claude CLI 返回非零退出码: {process.returncode}",
                stderr=stderr_str,
            )

        # 解析 JSON 输出
        try:
            data: dict = json.loads(stdout_str)
        except json.JSONDecodeError as e:
            raise ClaudeRunnerError(
                f"无法解析 Claude CLI 的 JSON 输出: {e}",
                stderr=stderr_str,
            )

        # 提取字段，兼容不同输出格式
        result_text: str = data.get("result", "")
        usage: dict = data.get("usage", {})

        return ClaudeResult(
            content=result_text,
            input_tokens=usage.get("input_tokens", 0),
            output_tokens=usage.get("output_tokens", 0),
            total_cost_usd=data.get("total_cost_usd", 0.0),
            session_id=data.get("session_id", session_id),
            duration_ms=data.get("duration_ms", 0),
        )

    async def run_stream(
        self,
        prompt: str,
        session_id: str,
        system_prompt: str | None,
        model: str,
        is_new_session: bool,
    ) -> AsyncIterator[str]:
        """
        Business Logic（为什么需要这个函数）:
            流式调用 Claude Code CLI，逐行返回 stream-json 输出

        Code Logic（这个函数做什么）:
            1. 构建参数（stream=True）
            2. create_subprocess_exec 执行，通过 stdin 传入 prompt
            3. 逐行读取 stdout
            4. yield 每一行 JSON 字符串
            5. 进程结束后检查返回码
        """
        args: list[str] = self._build_args(
            session_id=session_id,
            system_prompt=system_prompt,
            model=model,
            is_new_session=is_new_session,
            stream=True,
        )

        process: asyncio.subprocess.Process = (
            await asyncio.create_subprocess_exec(
                *args,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=self._env,
                cwd=_NEUTRAL_CWD,
            )
        )

        # 通过 stdin 写入 prompt 然后关闭 stdin
        assert process.stdin is not None
        process.stdin.write(prompt.encode("utf-8"))
        await process.stdin.drain()
        process.stdin.close()
        await process.stdin.wait_closed()

        # 逐行读取 stdout 并 yield
        assert process.stdout is not None
        try:
            async for raw_line in process.stdout:
                line: str = raw_line.decode("utf-8", errors="replace").strip()
                if line:
                    yield line
        finally:
            # 等待进程结束
            await process.wait()

            if process.returncode != 0:
                stderr_bytes: bytes = (
                    await process.stderr.read() if process.stderr else b""
                )
                stderr_str: str = stderr_bytes.decode("utf-8", errors="replace")
                # 流式模式下不抛异常（HTTP 头已发送，抛异常会导致 ASGI 崩溃），
                # 仅记录日志，让流自然结束
                logging.getLogger(__name__).error(
                    "Claude CLI 流式调用返回非零退出码: %d, stderr: %s",
                    process.returncode,
                    stderr_str,
                )
