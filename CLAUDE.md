# Claude Code API - OpenAI 兼容的 Claude Code CLI API 封装服务

## 项目概述

将本地 Claude Code CLI 封装为 OpenAI 格式的对话 API，支持 ChatBox、Open WebUI、LobeChat 等客户端以及 OpenAI SDK 直接调用。

## 技术栈

- Python 3.12+ / FastAPI / Pydantic v2 / uvicorn
- Claude Code CLI (v2.1.81) 作为后端

## 项目结构

| 目录/文件 | 职责 |
|-----------|------|
| `src/claude_code_api/config.py` | 配置管理（环境变量 + .env），全局 Settings 单例 |
| `src/claude_code_api/main.py` | FastAPI 应用入口，CORS 中间件，uvicorn 启动 |
| `src/claude_code_api/api/` | HTTP 层：路由、数据模型、认证 |
| `src/claude_code_api/core/` | 核心逻辑：CLI 调用、会话管理、流式适配 |
| `src/claude_code_api/utils/` | 工具函数：模型名映射 |

## API 端点

| 端点 | 方法 | 说明 |
|------|------|------|
| `/v1/chat/completions` | POST | 对话补全（支持 stream=true/false） |
| `/v1/models` | GET | 可用模型列表 |

## 核心机制

### 会话管理（SessionManager）
- 根据 system_prompt + 首条 user 消息计算 SHA256 指纹
- 自动检测多轮对话续接，复用 Claude Code 的 --session-id 节省 token
- 如果历史消息被修改，自动创建新会话

### CLI 调用（ClaudeRunner）
- 非流式：`claude -p --output-format json --bare --permission-mode auto --allowedTools WebSearch,WebFetch`
- 流式：加 `--output-format stream-json --verbose --include-partial-messages`
- prompt 通过 stdin 传入避免命令行长度限制
- 默认启用 WebSearch/WebFetch 工具，模型自行判断是否搜索

### 流式适配（stream_adapter）
- Claude Code 的 `stream_event` 包裹格式 → OpenAI SSE 格式
- 处理 message_start / content_block_delta / message_delta 事件

## 配置项

环境变量前缀 `CLAUDE_API_`，也支持 `.env` 文件：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `CLAUDE_API_HOST` | 0.0.0.0 | 监听地址 |
| `CLAUDE_API_PORT` | 8000 | 监听端口 |
| `CLAUDE_API_API_KEY` | sk-claude-code | 客户端认证 key |
| `CLAUDE_API_CLAUDE_CLI_PATH` | claude | CLI 路径 |
| `CLAUDE_API_DEFAULT_MODEL` | sonnet | 默认模型 |
| `CLAUDE_API_SESSION_TTL_SECONDS` | 3600 | 会话过期时间 |
| `CLAUDE_API_REQUEST_TIMEOUT` | 300 | 请求超时(秒) |
| `CLAUDE_API_AVAILABLE_MODELS` | claude-sonnet-4-6,claude-opus-4-6,claude-haiku-4-5 | 逗号分隔的模型列表，决定 /v1/models 返回内容 |
| `CLAUDE_API_ANTHROPIC_API_KEY` | None | Anthropic API Key（传递给 CLI） |
| `CLAUDE_API_ANTHROPIC_BASE_URL` | None | Anthropic API Base URL（代理/中转地址） |
| `CLAUDE_API_ENABLE_WEB_SEARCH` | true | 是否启用网络搜索工具 |
| `CLAUDE_API_ALLOWED_TOOLS` | WebSearch,WebFetch | 允许的工具列表 |

## 快速启动

```bash
pip install -e .
python -m claude_code_api.main
# 服务运行在 http://localhost:8000
```

## 客户端配置

- API Base URL: `http://localhost:8000/v1`
- API Key: `sk-claude-code`
- Model: `sonnet` / `opus` / `haiku`
