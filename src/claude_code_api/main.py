"""
FastAPI 应用入口模块

Business Logic（为什么需要这个模块）:
    作为整个服务的启动入口，组装 FastAPI 应用实例，
    注册路由和中间件，并提供 uvicorn 启动配置。

Code Logic（这个模块做什么）:
    1. 创建 FastAPI app 实例
    2. 注册 CORS 中间件（允许所有来源，方便本地客户端调用）
    3. 包含 API 路由
    4. 提供 __main__ 入口，通过 uvicorn 启动服务
"""

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from claude_code_api.config import get_settings
from claude_code_api.api.routes import router

app: FastAPI = FastAPI(
    title="Claude Code API",
    description="OpenAI 兼容的 Claude Code CLI API",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


if __name__ == "__main__":
    settings = get_settings()
    uvicorn.run(
        "claude_code_api.main:app",
        host=settings.host,
        port=settings.port,
        reload=True,
    )
