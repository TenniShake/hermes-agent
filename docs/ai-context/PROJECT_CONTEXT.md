# PROJECT CONTEXT

## 1. 项目类型

Hermes Agent 是一个多入口个人 AI Agent / 自动化平台。它将同一套 Agent 核心复用于 CLI、TUI、消息网关、Web Dashboard、Electron Desktop、定时任务和批处理场景，核心能力包括模型调用、工具调用、记忆、技能、插件、子代理、终端/浏览器控制与跨平台消息收发。

## 2. 技术栈（推测）

- 后端：Python 3.11+，OpenAI SDK，FastAPI/Uvicorn，Rich，prompt_toolkit，Pydantic，HTTPX，PyYAML
- 前端：TypeScript，React，Vite，Electron，Ink TUI，xterm.js，nanostores / assistant-ui 相关组件
- 存储：SQLite（会话与搜索），本地 YAML/ENV 配置，文件系统技能/插件/日志目录
- 中间件：消息平台网关（Telegram/Discord/Slack 等），JSON-RPC/stdio/WebSocket，Cron 调度器，MCP 客户端/服务，终端后端（local/Docker/SSH/Modal/Daytona 等）

## 3. 项目结构（高层）

```text
hermes-agent/
├── run_agent.py              # AIAgent 核心会话循环
├── cli.py                    # 经典交互式 CLI
├── model_tools.py            # 工具发现与函数调用分发
├── toolsets.py               # 工具集定义与平台工具组合
├── hermes_state.py           # SQLite 会话状态与搜索
├── hermes_cli/               # CLI 子命令、配置、Dashboard、模型/插件/技能管理
├── agent/                    # 模型适配、记忆、提示构建、压缩、学习与运行时辅助
├── tools/                    # Agent 可调用工具实现与注册表
│   └── environments/         # 终端/执行环境后端
├── gateway/                  # 多平台消息网关与会话桥接
│   └── platforms/            # Telegram/Discord/Slack/WhatsApp 等平台适配器
├── cron/                     # 定时任务、计划任务与建议
├── tui_gateway/              # TUI/桌面共享的 Python JSON-RPC 后端
├── ui-tui/                   # Ink TypeScript TUI 前端
├── apps/
│   ├── desktop/              # Electron + React 桌面客户端
│   └── shared/               # 前端共享传输/工具包
├── web/                      # Web Dashboard 前端
├── plugins/                  # 内置/示例插件体系
├── skills/                   # 内置技能
├── optional-skills/          # 可选技能
├── providers/                # 模型/服务提供方相关扩展
├── tests/                    # Pytest 等测试
└── website/                  # Docusaurus 文档站点
```

## 4. 核心模块划分

- Agent 核心（`run_agent.py`, `agent/`）：负责构建提示、管理会话循环、调用模型、处理上下文压缩、记忆、技能与预算。
- 工具系统（`model_tools.py`, `toolsets.py`, `tools/`）：负责发现工具、按平台/配置选择工具集，并将模型 tool call 分发到具体实现。
- CLI 与配置（`cli.py`, `hermes_cli/`）：提供交互式命令行、安装/设置流程、模型切换、插件/技能/日志/项目管理和 Dashboard 服务端。
- 消息网关（`gateway/`）：将 Telegram、Discord、Slack、WhatsApp 等外部平台消息转换为统一会话事件，并复用 Agent 核心响应。
- TUI / Desktop / Web（`ui-tui/`, `apps/desktop/`, `web/`, `tui_gateway/`）：提供不同 UI 表面，通过 JSON-RPC、WebSocket 或 PTY 与 Python 后端交互。
- 调度系统（`cron/`, `tools/cronjob_tools.py`）：支持自然语言计划任务、周期任务执行和跨平台投递。
- 状态与记忆（`hermes_state.py`, `agent/memory_*`, `tools/memory_tool.py`）：保存会话、搜索历史、用户记忆和外部记忆提供方集成。
- 插件与技能（`plugins/`, `skills/`, `optional-skills/`）：将新能力放在核心之外，以技能、插件、MCP 或服务门控工具扩展系统。

## 5. 主要业务流程

1. 用户从 CLI、TUI、Desktop、Dashboard、消息平台、Cron 或批处理入口提交请求。
2. 入口层读取配置、会话状态和平台上下文，创建或复用 `AIAgent`。
3. Agent 构建稳定系统提示、历史消息、记忆/技能上下文和可用工具 schema，调用模型接口。
4. 如果模型返回 tool call，`model_tools.handle_function_call()` 根据工具名分发到 `tools/`、MCP、终端、浏览器、记忆或平台投递工具。
5. 工具结果追加回会话，Agent 继续迭代，直到模型输出最终回答或达到预算/中断条件。
6. 最终响应写入会话状态，并由对应入口渲染到终端、桌面、Web 或消息平台；Cron/网关还可将结果投递到外部渠道。

## 6. 系统角色关系

- 用户入口：CLI、TUI、Desktop、Dashboard、Gateway、Cron、Batch Runner。
- Agent Orchestrator：`AIAgent` 统一负责编排模型请求、工具调用、记忆、技能、压缩与中断。
- Model Providers：OpenAI 兼容接口、Nous/OpenRouter/Anthropic/Gemini/Bedrock 等适配层或插件。
- Tool Runtime：`tools/registry.py` 注册工具，`model_tools.py` 分发调用，`tools/environments/` 提供实际执行环境。
- State / Memory：SQLite 会话库、本地配置、技能目录、记忆 provider、日志目录。
- Delivery / Platform：消息网关和平台 adapter 负责收发外部消息，Dashboard/Desktop/TUI 负责本地交互体验。
- Scheduler / Worker：Cron 调度任务，子代理和批处理模块承担并行或后台工作。

## 7. 关键入口文件

- `run_agent.py`：`AIAgent` 主类与核心对话接口。
- `cli.py`：经典 Hermes CLI 主编排器。
- `hermes_cli/main.py`：命令行入口与子命令路由。
- `model_tools.py`：工具调用处理入口。
- `toolsets.py`：核心/平台工具集定义。
- `tools/registry.py`：工具注册基础设施。
- `gateway/run.py`：消息网关主运行入口。
- `gateway/session.py`：网关会话管理。
- `cron/scheduler.py`：定时任务调度入口。
- `tui_gateway/server.py`：TUI/Desktop 共享 JSON-RPC 后端。
- `ui-tui/src/entry.tsx`：Ink TUI 前端入口。
- `apps/desktop/src/`：Electron Desktop React 渲染端。
- `hermes_cli/web_server.py`：Dashboard / serve 后端服务。
- `batch_runner.py`：批量任务运行入口。
- `mcp_serve.py`：MCP 服务相关入口。

## 8. 总体理解（总结）

Hermes Agent 的核心是一个可复用的 Python Agent 编排器，外围通过 CLI、TUI、Desktop、Web、Gateway 和 Cron 暴露不同使用方式。项目设计重点是保持核心工具面窄，把新能力尽量放到技能、插件、MCP、平台 adapter 或服务门控工具中。模型调用、工具分发、会话状态、记忆和技能构成主链路。前端与消息平台大多是入口和展示层，最终都汇入同一套 Agent/工具运行时。整体架构是“核心窄腰 + 边缘扩展”的个人 AI 自动化系统。
