## 最核心的react规划执行反思再规划执行逻辑，就在那个5000多行的run_agent.py里面吗？不是全都在 `run_agent.py` 里了。现在的结构更像是：

```
- [run_agent.py](D:/git/hermes-agent/run_agent.py:5441)：`AIAgent` 主类、初始化、
    大量兼容 wrapper/helper。`run_conversation()` 只是一个转发器。

- [agent/conversation_loop.py](D:/git/hermes-agent/agent/conversation_loop.py:1)：真正的一轮
     agent 主循环主体。文件头注释明确说它是从 `run_agent.py` 抽出来的约 3900 行 `run_conversation`，
     负责 model call、tool dispatch、retry、fallback、compression、post-turn hooks、memory/skill 
     review nudges。

- [agent/tool_executor.py](D:/git/hermes-agent/agent/tool_executor.py:1)：工具调用执行逻辑，
     包括顺序/并发 tool call dispatch。

- [model_tools.py](D:/git/hermes-agent/model_tools.py:904)：更底层的 `handle_function_call()`，
    按工具名分发到具体工具实现。

- [agent/turn_context.py](D:/git/hermes-agent/agent/turn_context.py:1)、`turn_retry_state.py`、
    `turn_finalizer.py` 等：把单轮上下文、重试状态、收尾逻辑拆出去。

所以如果你说的是 ReAct 那种“模型思考/规划 → 发 tool call → 执行工具 → 把 observation 塞回 messages →
     再调模型 → 直到 final answer”的核心循环，**主战场在 `agent/conversation_loop.py`，
     不是 `run_agent.py` 的 5000 多行主体里**。不过 `run_agent.py` 仍然是理解入口，因为 `AIAgent` 
     的状态、配置、回调、记忆、工具表面都挂在那里。
```

## debug调试主流程
```
D:\git\hermes-agent\hermes_cli\main.py:main
D:\git\hermes-agent\cli.py:HermesCLI.__init__
D:\git\hermes-agent\cli.py:HermesCLI.run / start 相关方法
D:\git\hermes-agent\run_agent.py:AIAgent.__init__
D:\git\hermes-agent\agent\conversation_loop.py
D:\git\hermes-agent\agent\prompt_builder.py
D:\git\hermes-agent\model_tools.py

hermes_cli/main.py:main
  负责入口、参数、模式分流、配置准备

cli.py:HermesCLI
  负责交互式 CLI、读取用户输入、展示输出、会话控制

run_agent.py:AIAgent.__init__
  负责把模型、provider、toolsets、memory、session、callbacks 等 agent 运行态组装起来

agent/conversation_loop.py
  负责一轮对话循环：构建 messages、调用模型、处理 tool_calls、多轮迭代、重试、压缩、退出条件

agent/prompt_builder.py
  负责 system prompt / AGENTS.md / memory / skills / 项目上下文等注入

model_tools.py
  负责工具 schema 发现、工具调用分发、tool result 回填


```

## 关键代码位置
```
main.py的2619行，走到cli.py的main方法
cli.py的15654行，真正创建 CLI 实例的，cli = HermesCLI(...)
cli.py的16021行，cli.run() 运行方法
cli.py的14907行，run方法的process_loop方法，是个不断循环的方法
        15088行，开启一个后台线程去运行process_loop
        15018行，真正调用到chat方法

cli.py的11961行，运行局部方法run_agent
        12085行，后台线程运行  run_agent 方法
        12024行，调用了run_agent.py的run_conversation方法    
run_agent.py的6371行，调用了conversation_loop.py的run_conversation方法，
conversation_loop.py的715行，循环react loop

以上就是整个核心流程


```

## web启动
```
npm install --workspace web
npm run build -w web
uv run python -m hermes_cli.main dashboard --host 127.0.0.1 --port 9119
```

## 前端挂载的流程
```
hermes_cli/main.py
  cmd_dashboard(...)
    -> _build_web_ui(PROJECT_ROOT / "web")
    -> from hermes_cli.web_server import start_server
    -> start_server(...)

hermes_cli/web_server.py
  app = FastAPI(...)
  mount_spa(app)
    -> application.mount("/assets", StaticFiles(...))
    -> @application.get("/{full_path:path}") serve_spa(...)

关键位置
构建前端：[hermes_cli/main.py (line 5055)](D:/git/hermes-agent/hermes_cli/main.py:5055) 的 _build_web_ui(...)
dashboard 启动时调用构建：[hermes_cli/main.py (line 12642)](D:/git/hermes-agent/hermes_cli/main.py:12642)
导入 web server：[hermes_cli/main.py (line 12713)](D:/git/hermes-agent/hermes_cli/main.py:12713)
启动 server：[hermes_cli/main.py (line 12725)](D:/git/hermes-agent/hermes_cli/main.py:12725)
静态文件目录：[hermes_cli/web_server.py (line 128)](D:/git/hermes-agent/hermes_cli/web_server.py:128)
挂载 SPA：[hermes_cli/web_server.py (line 17808)](D:/git/hermes-agent/hermes_cli/web_server.py:17808)
真正调用挂载：[hermes_cli/web_server.py (line 18986)](D:/git/hermes-agent/hermes_cli/web_server.py:18986)
启动 uvicorn 的入口：[hermes_cli/web_server.py (line 19084)](D:/git/hermes-agent/hermes_cli/web_server.py:19084)

```

## 工具调用
```
agent/conversation_loop.py run_conversation
  -> 模型返回 assistant_message
  -> if assistant_message.tool_calls
  -> 校验 tool name / JSON args / 去重 / delegate 限制
  -> messages.append(assistant tool_calls message)
  -> agent._execute_tool_calls(...)

run_agent.py AIAgent._execute_tool_calls
  -> 单个工具：_execute_tool_calls_sequential
  -> 全并发安全批次：_execute_tool_calls_concurrent
  -> 混合批次：agent.tool_executor.execute_tool_calls_segmented

agent/tool_executor.py
  -> execute_tool_calls_sequential / concurrent / segmented
  -> 解析参数、Tool Search unwrap、middleware、plugin block、guardrail、checkpoint、callback、interrupt
  -> agent._invoke_tool(...) 或内联 agent-runtime 工具
  -> 普通工具最终进入 model_tools.handle_function_call(...)
  -> tools.registry.dispatch(...)
  -> append tool role message back to messages
  -> 下一轮 conversation_loop 再把工具结果发给模型

  普通工具最后会调用 run_agent.handle_function_call，也就是 re-export 的 [model_tools.handle_function_call (line 1025)](D:/git/hermes-agent/model_tools.py:1025)
附近才是真正 registry dispatch：registry.dispatch(...)


registry.dispatch 可以先按“电话总机”理解：它拿到工具名 name 和参数 args，去注册表里找到这个工具对应的 Python 函数，然后调用它。588行
调用是在631行 entry.handler(args, **kwargs)
那 entry.handler 是哪里来的？来自各个工具文件启动时的注册。比如 [tools/file_tools.py (line 2104)](D:/git/hermes-agent/tools/file_tools.py:2104)：

最短理解版：
tool_executor.py：管工具调用生命周期
model_tools.handle_function_call：管通用工具分派前后的 hook/middleware
registry.dispatch：按名字调用具体工具 handler
tools/*.py：具体工具实现

所以 registry.dispatch 本身很薄，不复杂；复杂的是它调用的 handler 是运行时由 registry.register(...) 收集起来的。

```

## 提示词
```
[agent/prompt_builder.py](D:/git/hermes-agent/agent/prompt_builder.py) 
  不是类，而是“提示词素材工厂”。它本身不负责把完整 system prompt 拼出来，真正总装在 
[agent/system_prompt.py (line 147)] (D:/git/hermes-agent/agent/system_prompt.py:147)。

整体链路如下：
 AIAgent.run_conversation()---------------------------------------------6371行
  -> agent/conversation_loop.py
  -> build_turn_context()-----------------------------------------------641行
  -> agent/turn_context.py 如果 agent._cached_system_prompt 为空---------525行
       -> _restore_or_build_system_prompt()-----------------------------526行
       -> agent._build_system_prompt(system_message)----------agent/conversation_loop.py----384行
       -> agent/run_agent.py的_build_system_prompt(system_message)--------------------------3815行
       -> agent/system_prompt.py:build_system_prompt()------------------527行
       -> agent/system_prompt.py:build_system_prompt_parts()------------147行
       -> 调用 agent/prompt_builder.py 里的各种素材函数---------各个预定义的变量
  -> 每次真正请求模型前
       -> 把 cached system prompt 放到 api_messages[0]--------agent/conversation_loop.py----956行

```

## 长期记忆，用户画像沉淀
```
Hermes 的长期记忆大体分成两套并行机制：
内置文件记忆：MEMORY.md + USER.md
外部 memory provider 插件：Honcho、Mem0、Hindsight 等。

```

## 合并后
```
建议先按调用链设置下面这些断点。Gateway 和 Bridge 是两个独立进程，所以需要同时以 Debug 模式启动 Debug Hermes Gateway 和 Debug FastAnswer Bridge。
最关键的第一组断点：
请求是否进入 /api/ask2
[api.py (line 90)](D:/git/hermes-agent/plugins/fastanswer_bridge/api.py:90)
在 Ask2CompatibilityService.handle() 第一行打断点。
如果这里不命中，问题还在请求地址、鉴权或路由注册。

请求参数是否解析成功
[api.py (line 92)](D:/git/hermes-agent/plugins/fastanswer_bridge/api.py:92)
检查：
payload
session_id
query
files

意图识别是否完成
api.py的prepared = await coordinator.prepare_turn*() 触发意图识别
[session.py (line 168)](D:/git/hermes-agent/plugins/fastanswer_bridge/session.py:168)
decision = await self.bridge.decide(request) 获取es检索结果
执行完这行后重点观察 decision：
decision.mode
decision.target_id
decision.target_name
decision.candidates

循环
api.py的agent_task = asyncio.create_task(api_server.run_plugin_agent())创建循环

Hermes 是否开始调用模型
[api_server.py (line 4765)](D:/git/hermes-agent/gateway/platforms/api_server.py:4765)
如果这里命中但长时间不继续，通常是模型接口没有返回，重点看 agent.run_conversation()。

Hermes 最终返回了什么
[api.py (line 142)](D:/git/hermes-agent/plugins/fastanswer_bridge/api.py:142)
单步执行到 150 行，观察：
result
result["final_response"]
text

如果意图识别阶段卡住，再看 Bridge 进程：
Bridge 是否收到意图识别请求
[legacy_edge.py (line 184)](D:/git/hermes-agent/plugins/fastanswer_bridge/legacy_edge.py:184)
重点观察 196 行的 result。这是 FastAnswer 原来的 PermissionToolSearchService 输出。

Hermes 是否决定调用 FastAnswer 工具
[runtime.py (line 177)](D:/git/hermes-agent/plugins/fastanswer_bridge/runtime.py:177)
如果这里完全不命中，说明模型没有调用 fastanswer_invoke。可以查看模型收到的意图上下文，以及 decision.candidates 是否为空。

Bridge 是否收到业务工具调用
[legacy_edge.py (line 313)](D:/git/hermes-agent/plugins/fastanswer_bridge/legacy_edge.py:313)
重点观察：
tool_id
query
agent_name
function
最后 413 行返回的 text

我建议第一次只设置这四个断点，最容易定位：
[api.py (line 90)](D:/git/hermes-agent/plugins/fastanswer_bridge/api.py:90)
[session.py (line 168)](D:/git/hermes-agent/plugins/fastanswer_bridge/session.py:168)
[api_server.py (line 4765)](D:/git/hermes-agent/gateway/platforms/api_server.py:4765)
[legacy_edge.py (line 313)](D:/git/hermes-agent/plugins/fastanswer_bridge/legacy_edge.py:313)
另外要注意：当前 /api/ask2 返回的是 SSE，不是普通 JSON，响应格式类似：


```
## api.py 449行借用shadow.py去请求run_agent，目的何在
因为这一层还承担了 “将主模型请求复制一份，异步发送给另一个垂类模型接口” 的功能，并非单纯转发调用。

[shadow.py (line 35)](D:/git/hermes-agent/plugins/fastanswer_bridge/shadow.py:35) 的核心代码是：
async def run_agent(self, api_server, *, diagnostic=False, **kwargs):
    if diagnostic:
        return await api_server.run_plugin_agent(**kwargs)
    with self.turn(kwargs["session_id"]):
        return await api_server.run_plugin_agent(**kwargs)
两种情况：
- 诊断模式：直接调用 run_plugin_agent()，不复制请求。
- 正常模式：先登记当前会话，再调用 Agent；执行结束后撤销登记。
登记期间，通过插件注册的三个钩子配合工作：
钩子	处理
pre_api_request	主模型请求发出前，复制 messages、`tools` 等请求内容
post_api_request	主模型请求成功后，后台发送副本到垂类模型接口
api_request_error	主模型请求失败，丢弃对应副本


执行关系大致是：
api.py
  → shadow_sync.run_agent()
      → 登记本轮会话
      → api_server.run_plugin_agent()
          → 主模型调用，正常执行工具并返回回答
          → 钩子触发：异步发送请求副本到垂类模型
      → 撤销本轮登记
副本接口的回答不会参与当前业务流程，也不会返回前端；发送失败只记日志。 一轮 Agent 如果多次调用主模型，可能发送多份副本，并不是只复制用户最初的问题。

所以，回答你“为什么要借用它”：为了在不修改 api_server.py 通用执行逻辑的情况下，给 FastAnswer 的本轮执行加上请求复制功能。 如果不需要这个功能，技术上可以直接调用 api_server.run_plugin_agent()；正常 Agent 执行本身并不依赖这层代理。