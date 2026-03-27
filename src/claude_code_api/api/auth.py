"""
Bearer Token 认证依赖模块

Business Logic（为什么需要这个模块）:
    API 需要防止未授权访问，客户端必须携带正确的 Bearer Token
    才能调用接口，token 与配置中的 api_key 进行比对。

Code Logic（这个模块做什么）:
    提供 FastAPI 依赖函数 verify_api_key，从请求 Header 中提取
    Bearer Token 并与 Settings.api_key 比对，不匹配则返回 401。
"""

from fastapi import HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from claude_code_api.config import get_settings

_security = HTTPBearer()


async def verify_api_key(
    credentials: HTTPAuthorizationCredentials = Security(_security),
) -> str:
    """
    Business Logic（为什么需要这个函数）:
        每个 API 请求都需要验证客户端身份，确保只有持有正确
        API key 的客户端才能访问服务。

    Code Logic（这个函数做什么）:
        从 HTTP Authorization Header 中提取 Bearer Token，
        与配置的 api_key 进行常量时间比较，匹配则返回 token，
        不匹配则抛出 401 HTTPException。
    """
    settings = get_settings()
    if credentials.credentials != settings.api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
        )
    return credentials.credentials
