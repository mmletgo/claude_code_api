"""
配置管理模块

Business Logic（为什么需要这个模块）:
    服务启动和运行时需要统一管理各类配置项（端口、密钥、超时等），
    并支持通过环境变量和 .env 文件灵活覆盖默认值。

Code Logic（这个模块做什么）:
    基于 pydantic-settings 定义 Settings 类，自动从环境变量（前缀 CLAUDE_API_）
    和 .env 文件读取配置，并提供全局单例访问函数 get_settings()。
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    应用配置类，管理服务运行所需的全部配置项。

    通过环境变量（前缀 CLAUDE_API_）或 .env 文件注入配置值，
    例如 CLAUDE_API_HOST=127.0.0.1 会覆盖 host 的默认值。
    """

    host: str = "0.0.0.0"
    port: int = 8000
    api_key: str = "sk-claude-code"
    claude_cli_path: str = "claude"
    default_model: str = "sonnet"
    max_budget_usd: float | None = None
    anthropic_api_key: str | None = None
    anthropic_base_url: str | None = None
    available_models: list[str] = [
        "claude-sonnet-4-6",
        "claude-opus-4-6",
        "claude-haiku-4-5",
    ]
    session_ttl_seconds: int = 3600
    request_timeout: int = 300
    enable_web_search: bool = True
    allowed_tools: list[str] = ["WebSearch", "WebFetch"]

    model_config = SettingsConfigDict(
        env_prefix="CLAUDE_API_",
        env_file=".env",
        env_file_encoding="utf-8",
    )


@lru_cache
def get_settings() -> Settings:
    """
    Business Logic（为什么需要这个函数）:
        整个应用中多处需要读取配置，使用全局单例避免重复解析环境变量，
        同时保证配置的一致性。

    Code Logic（这个函数做什么）:
        通过 lru_cache 装饰器缓存 Settings 实例，首次调用时创建，
        后续调用直接返回缓存的同一实例。
    """
    return Settings()
