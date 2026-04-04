# core/ - 核心业务逻辑

## 模块职责

| 文件 | 职责 |
|------|------|
| `session_manager.py` | 会话指纹计算、session-id 映射、续接检测、过期清理 |
| `claude_runner.py` | Claude Code CLI 异步子进程调用（流式/非流式） |
| `stream_adapter.py` | Claude stream-json → OpenAI SSE 格式转换 |

## 会话管理机制

SessionManager 通过 SHA256(system_prompt + first_user_msg) 计算会话指纹，
匹配已有 session 后检查消息哈希前缀判断是否续接：
- 续接：仅发送新增 user 消息 + 复用 session-id
- 新会话/历史修改：创建新 session-id + 发送完整 prompt

## CLI 调用参数

关键参数：`-p`(非交互) `--bare`(跳过钩子) `--permission-mode auto`(自动批准)
工具参数：`--allowedTools WebSearch,WebFetch`（默认启用，模型自行判断是否使用搜索）
可通过 `enable_web_search=False` 配置回退为 `--allowedTools ""`（禁用全部工具）

流式额外参数：`--output-format stream-json --verbose --include-partial-messages`

## 流式事件格式

Claude Code 输出被包裹在 `{"type":"stream_event","event":{...}}` 中，
关键事件类型：message_start / content_block_delta(text_delta) / message_delta(stop_reason) / message_stop
