# api/ - HTTP 接口层

## 模块职责

| 文件 | 职责 |
|------|------|
| `routes.py` | API 路由定义：POST /v1/chat/completions, GET /v1/models |
| `models.py` | OpenAI 格式 Pydantic v2 请求/响应模型（11个类） |
| `auth.py` | Bearer Token 认证依赖（verify_api_key） |

## 关键数据结构

- `ChatMessage`: role (system/user/assistant) + content
- `ChatCompletionRequest`: model, messages, stream, temperature, max_tokens 等
- `ChatCompletionResponse`: 非流式完整响应
- `ChatCompletionChunk`: 流式 SSE chunk
- `ModelListResponse`: 模型列表

## 路由处理流程

1. verify_api_key 认证检查
2. resolve_model 映射模型名
3. session_manager.get_or_create 获取/创建会话
4. claude_runner.run / run_stream 调用 CLI
5. 非流式 → ChatCompletionResponse / 流式 → StreamingResponse(SSE)
