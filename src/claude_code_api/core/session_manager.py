"""会话管理模块 - 管理 OpenAI 请求与 Claude Code session-id 的映射"""

import hashlib
import uuid
import time
from dataclasses import dataclass, field

from claude_code_api.api.models import ChatMessage


@dataclass
class SessionState:
    """
    存储一个 Claude Code 会话的状态信息，用于判断后续请求是否可以复用该会话。
    """

    claude_session_id: str
    """Claude Code 的 session UUID"""

    system_prompt: str
    """首次的系统提示"""

    message_count: int
    """已处理的 messages 数量"""

    last_active: float
    """最后活跃时间戳"""

    message_hashes: list[str] = field(default_factory=list)
    """每条消息的哈希，用于检测历史修改"""


@dataclass
class SessionResult:
    """
    get_or_create 的返回结果，包含调用 CLI 所需的全部信息。
    """

    session_id: str
    """Claude Code session-id"""

    prompt: str
    """要发送给 CLI 的 prompt"""

    system_prompt: str | None
    """仅新会话时有值"""

    is_new: bool
    """是否新会话"""


class SessionManager:
    """
    Business Logic:
        OpenAI API 无状态（每次发完整 messages），但 Claude Code 的 --session-id
        可以维持会话状态。本模块智能检测多轮对话，复用 session 节省 token。

    Code Logic:
        通过消息指纹匹配已有 session，判断消息是追加还是修改，
        决定发送完整历史还是仅新消息。
    """

    def __init__(self, ttl_seconds: int = 3600) -> None:
        """
        Business Logic（为什么需要这个函数）:
            初始化会话管理器，设定 session 过期时间

        Code Logic（这个函数做什么）:
            创建内部存储字典和过期时间配置
        """
        self._sessions: dict[str, SessionState] = {}  # fingerprint → state
        self._ttl: int = ttl_seconds

    def get_or_create(self, messages: list[ChatMessage]) -> SessionResult:
        """
        Business Logic（为什么需要这个函数）:
            客户端发来完整的 messages 数组，需要判断是新对话还是旧对话的延续，
            以决定如何调用 Claude Code CLI。

        Code Logic（这个函数做什么）:
            1. 清理过期 session
            2. 分离 system prompt 和对话消息
            3. 计算会话指纹（system_prompt + 第一条 user 消息）
            4. 查找匹配的 session
            5. 如果是续接（消息哈希匹配且有新消息追加），仅返回新的 user 消息
            6. 如果是新会话或历史被修改，创建新 session，返回完整拼接的 prompt
            返回: SessionResult(session_id, prompt, system_prompt, is_new)
        """
        # 每次调用时清理过期会话
        self.cleanup_expired()

        # 分离 system prompt 和对话消息
        system_prompt: str = ""
        conversation_messages: list[ChatMessage] = []

        for msg in messages:
            if msg.role == "system":
                system_prompt = msg.content
            else:
                conversation_messages.append(msg)

        # 如果没有对话消息，返回空 prompt 的新会话
        if not conversation_messages:
            new_session_id: str = str(uuid.uuid4())
            return SessionResult(
                session_id=new_session_id,
                prompt="",
                system_prompt=system_prompt if system_prompt else None,
                is_new=True,
            )

        # 找到第一条 user 消息用于指纹计算
        first_user_msg: str = ""
        for msg in conversation_messages:
            if msg.role == "user":
                first_user_msg = msg.content
                break

        # 计算会话指纹
        fingerprint: str = self._compute_fingerprint(system_prompt, first_user_msg)

        # 计算当前所有消息的哈希
        current_hashes: list[str] = [
            self._hash_message(msg) for msg in conversation_messages
        ]

        # 查找已有 session
        existing_state: SessionState | None = self._sessions.get(fingerprint)

        if existing_state is not None:
            stored_hashes: list[str] = existing_state.message_hashes
            stored_count: int = len(stored_hashes)
            current_count: int = len(current_hashes)

            # 判断是否是续接：已有 session 的 message_hashes 是当前 messages 的前缀
            is_continuation: bool = (
                current_count > stored_count
                and current_hashes[:stored_count] == stored_hashes
            )

            if is_continuation:
                # 续接：仅提取新增的消息
                new_messages: list[ChatMessage] = conversation_messages[stored_count:]
                prompt: str = self._format_messages_as_prompt(new_messages)

                # 更新状态
                existing_state.message_count = current_count
                existing_state.last_active = time.time()
                existing_state.message_hashes = current_hashes

                return SessionResult(
                    session_id=existing_state.claude_session_id,
                    prompt=prompt,
                    system_prompt=None,
                    is_new=False,
                )

        # 新会话或历史被修改 → 创建新 session
        new_session_id = str(uuid.uuid4())
        new_state = SessionState(
            claude_session_id=new_session_id,
            system_prompt=system_prompt,
            message_count=len(current_hashes),
            last_active=time.time(),
            message_hashes=current_hashes,
        )
        self._sessions[fingerprint] = new_state

        full_prompt: str = self._format_messages_as_prompt(conversation_messages)

        return SessionResult(
            session_id=new_session_id,
            prompt=full_prompt,
            system_prompt=system_prompt if system_prompt else None,
            is_new=True,
        )

    def _compute_fingerprint(self, system_prompt: str, first_user_msg: str) -> str:
        """
        Business Logic（为什么需要这个函数）:
            需要一个稳定的标识来关联同一对话的多次请求

        Code Logic（这个函数做什么）:
            用 SHA256 哈希计算会话指纹，输入为 system_prompt + "|" + first_user_message
        """
        raw: str = f"{system_prompt}|{first_user_msg}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _hash_message(self, msg: ChatMessage) -> str:
        """
        Business Logic（为什么需要这个函数）:
            需要检测消息历史是否被修改，通过逐条消息哈希比对

        Code Logic（这个函数做什么）:
            计算单条消息的 SHA256 哈希，输入为 role + "|" + content
        """
        raw: str = f"{msg.role}|{msg.content}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _format_messages_as_prompt(self, messages: list[ChatMessage]) -> str:
        """
        Business Logic（为什么需要这个函数）:
            Claude Code CLI 接受单个 prompt 字符串，需要将多条消息拼接为一个 prompt

        Code Logic（这个函数做什么）:
            将多条消息拼接为单个 prompt 字符串。
            格式：
            User: xxx
            Assistant: xxx
            User: xxx

            最后一条必须是 user 消息。非 system 消息按 "User: xxx\\nAssistant: xxx" 格式拼接。
            如果只有一条 user 消息，直接返回其内容（不加前缀）。
        """
        if not messages:
            return ""

        # 如果只有一条 user 消息，直接返回内容
        if len(messages) == 1 and messages[0].role == "user":
            return messages[0].content

        parts: list[str] = []
        for msg in messages:
            if msg.role == "user":
                parts.append(f"User: {msg.content}")
            elif msg.role == "assistant":
                parts.append(f"Assistant: {msg.content}")
            # system 消息在这里被跳过（已在上层分离）

        return "\n".join(parts)

    def cleanup_expired(self) -> None:
        """
        Business Logic（为什么需要这个函数）:
            防止内存泄漏，需要定期清理不再活跃的 session

        Code Logic（这个函数做什么）:
            遍历所有 session，移除最后活跃时间超过 TTL 的条目
        """
        now: float = time.time()
        expired_keys: list[str] = [
            key
            for key, state in self._sessions.items()
            if now - state.last_active > self._ttl
        ]
        for key in expired_keys:
            del self._sessions[key]
