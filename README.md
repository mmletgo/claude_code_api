# Claude Code API

将本地 Claude Code CLI 封装成一个 **OpenAI 兼容的 API 服务**，让你可以在 ChatBox、Open WebUI、LobeChat、Cherry Studio 等任意支持 OpenAI 格式的 AI 客户端中使用 Claude，也可以通过 OpenAI SDK 直接调用。

---

## 它是怎么工作的？

```
你的客户端（ChatBox 等）
       ↓  发送 OpenAI 格式的请求
  本项目（API 服务）
       ↓  调用
  本地 Claude Code CLI
       ↓  返回结果
  本项目（API 服务）
       ↓  转换为 OpenAI 格式返回
你的客户端（ChatBox 等）
```

简单说：**你的电脑上装了 Claude Code CLI，本项目把它变成一个可以被各种 AI 客户端调用的 API 接口。**

---

## 前提条件

在开始之前，请确保你已经：

1. **安装了 Node.js**（用来安装 Claude Code CLI）
   - 下载地址：https://nodejs.org/
   - 安装后在终端输入 `node -v` 能看到版本号即成功

2. **安装了 Claude Code CLI**
   ```bash
   npm install -g @anthropic-ai/claude-code
   ```
   安装后输入 `claude --version` 能看到版本号即成功

3. **登录了 Claude Code**（或者你有 Anthropic API Key）
   - 方式一：`claude` 命令会引导你用浏览器登录 Anthropic 账号
   - 方式二：准备好你的 `ANTHROPIC_API_KEY`

4. **安装了 Python 3.12 或更新版本**
   - 下载地址：https://www.python.org/downloads/
   - 安装后输入 `python --version` 或 `python3 --version` 能看到版本号即成功

---

## 安装步骤

### 第一步：下载项目

```bash
git clone https://github.com/your-repo/claude-code-api.git
cd claude-code-api
```

或者直接下载 ZIP 压缩包解压也可以。

### 第二步：安装依赖

```bash
pip install -e .
```

如果你用的是 Python 3，可能需要：

```bash
pip3 install -e .
```

### 第三步：创建配置文件

复制模板并修改配置：

```bash
cp .env.template .env
```

用文本编辑器打开 `.env` 文件，按需修改（大多数情况下默认配置就够用，不需要改）。

**常用配置说明：**

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `CLAUDE_API_PORT` | `8000` | 服务运行的端口号 |
| `CLAUDE_API_API_KEY` | `sk-claude-code` | 客户端连接本服务时用的密钥（可以随便改一个） |
| `CLAUDE_API_DEFAULT_MODEL` | `sonnet` | 默认使用的模型 |
| `CLAUDE_API_ANTHROPIC_API_KEY` | 空 | 如果你用 API Key 方式，填在这里 |
| `CLAUDE_API_ANTHROPIC_BASE_URL` | 空 | 如果你用中转代理，填代理地址 |

---

## 启动服务

```bash
python -m claude_code_api.main
```

看到类似下面的输出说明启动成功：

```
INFO:     Started server process [12345]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
```

**服务地址：** `http://localhost:8000`

按 `Ctrl+C` 可以停止服务。

---

## 在客户端中使用

启动服务后，在你的 AI 客户端中填写以下信息：

| 字段 | 填写内容 |
|------|---------|
| API 地址 / Base URL | `http://localhost:8000/v1` |
| API Key | `sk-claude-code`（即你在 `.env` 中设置的值） |
| 模型 | `sonnet` 或 `opus` 或 `haiku` |

### ChatBox

1. 打开 ChatBox → 设置 → 模型
2. 选择 **OpenAI API**
3. API Domain 填 `http://localhost:8000`
4. API Key 填 `sk-claude-code`
5. 模型填 `sonnet`

### Open WebUI

1. 进入管理员设置 → 连接 → OpenAI API
2. URL 填 `http://localhost:8000/v1`
3. Key 填 `sk-claude-code`
4. 保存后刷新模型列表

### Cherry Studio / LobeChat

在 AI 提供商设置中选择 **OpenAI**，填入上方表格中的信息即可。

### OpenAI Python SDK

```python
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:8000/v1",
    api_key="sk-claude-code",
)

response = client.chat.completions.create(
    model="sonnet",
    messages=[
        {"role": "user", "content": "你好！"}
    ]
)

print(response.choices[0].message.content)
```

---

## 可用模型

默认提供以下三个模型：

| 模型名 | 说明 |
|--------|------|
| `claude-sonnet-4-6` | 推荐，速度和质量均衡（默认） |
| `claude-opus-4-6` | 最强，速度较慢 |
| `claude-haiku-4-5` | 最快，适合简单任务 |

### 自定义模型列表

你可以在 `.env` 中通过 `CLAUDE_API_AVAILABLE_MODELS` 添加任意模型，**逗号分隔**，无需重新安装，重启服务即生效：

```ini
# 示例：添加新版本模型
CLAUDE_API_AVAILABLE_MODELS=["claude-sonnet-4-6","claude-opus-4-6","claude-haiku-4-5","claude-sonnet-4-7"]
```

填写的模型名会直接传递给 Claude Code CLI，只要 CLI 支持该模型即可使用。

---

## 常见问题

**Q: 启动时报错 `claude: command not found`**

Claude Code CLI 没有安装或不在系统 PATH 中。请先安装：
```bash
npm install -g @anthropic-ai/claude-code
```

**Q: 报错 `Authentication failed` 或 `API Key 无效`**

- 如果你用账号登录方式：先在终端运行 `claude` 完成登录
- 如果你用 API Key 方式：检查 `.env` 中的 `CLAUDE_API_ANTHROPIC_API_KEY` 是否填写正确

**Q: 客户端显示连接失败**

确认本服务正在运行，并检查：
1. 端口号是否正确（默认 8000）
2. API 地址末尾是否加了 `/v1`
3. 防火墙是否阻止了本地端口

**Q: 如何在后台运行服务？**

```bash
# macOS / Linux
nohup python -m claude_code_api.main > claude_api.log 2>&1 &

# 查看日志
tail -f claude_api.log
```

---

## 配置文件完整说明

`.env` 文件中所有可配置项：

```ini
# 服务监听地址（0.0.0.0 表示允许局域网访问，127.0.0.1 表示只允许本机访问）
CLAUDE_API_HOST=0.0.0.0

# 服务端口
CLAUDE_API_PORT=8000

# 客户端连接本服务的密钥（自己设置，记住就行）
CLAUDE_API_API_KEY=sk-claude-code

# claude 命令的路径（如果 claude 在 PATH 中，保持默认即可）
CLAUDE_API_CLAUDE_CLI_PATH=claude

# 默认模型
CLAUDE_API_DEFAULT_MODEL=sonnet

# 会话过期时间（秒），超过这个时间不活动的对话会话会被清除
CLAUDE_API_SESSION_TTL_SECONDS=3600

# 请求超时时间（秒）
CLAUDE_API_REQUEST_TIMEOUT=300

# Anthropic API Key（如果你用 API Key 方式而不是账号登录，填在这里）
# CLAUDE_API_ANTHROPIC_API_KEY=sk-ant-xxx

# API 中转代理地址（如果你使用第三方代理服务，填代理的地址）
# CLAUDE_API_ANTHROPIC_BASE_URL=https://your-proxy.example.com
```
