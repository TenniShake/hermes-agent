# 员工版 Windows 离线 EXE

本方案基于 hermes-base-v0.23.4，服务器继续使用完整工程。员工版只面向 Windows x64；安装和本地运行环境不需要下载依赖，模型调用仍需要能访问公司接口。

## 打包范围

- 保留 Electron 自带的 Chromium/Node、编译后的桌面前端、独立 Python、核心 Python 依赖与 MCP extra。
- 保留本地 Agent 循环、文件读写、SQLite 会话存储、Skill/MCP 加载机制。保留 ripgrep 供本地文件搜索使用。
- 不附带 Skills、MCP 服务、可选 MCP/Skill 目录内容。
- 不包含 llama.cpp、本地推理、音视频专用依赖、独立 Chromium/Playwright、桌面自动化驱动，以及 Google/钉钉/飞书等可选集成。
- 不包含独立 Node.js、npm、pnpm、Git、GitHub CLI、uv，也不包含 uv-cache、开发测试依赖或前端源码的 node_modules。
- 从原有锁文件导出 core + mcp 依赖，剔除当前 core 中的 browser-harness。共享基础库保留；不按目录前缀盲删 Python 包。
- PM 的少量管理代码/依赖保留以兼容现有启动路径，但员工环境固定：缺失组件、环境修复或新依赖要求使用新版完整安装包。
- 不改变服务器/开发环境的依赖与完整打包入口。

## 构建命令

在仓库根目录的 PowerShell 中，使用已准备好的 Node 26+ 和项目 Python 构建环境：

```powershell
cd D:\git\hermes-agent
. .\activate.ps1
pnpm install --frozen-lockfile
pnpm --dir apps/desktop run dist:win:employee --version 0.23.4
```

构建机首次准备工具、Python wheels、Electron 和 NSIS 时需要联网；这些是构建依赖，不会要求员工安装时下载。代理需要时设置纯 URL，不能带 Markdown 链接或反斜杠：

```powershell
$env:HTTP_PROXY = "http://127.0.0.1:7890"
$env:HTTPS_PROXY = "http://127.0.0.1:7890"
$env:ELECTRON_GET_USE_PROXY = "1"
$env:GLOBAL_AGENT_HTTP_PROXY = "http://127.0.0.1:7890"
$env:GLOBAL_AGENT_HTTPS_PROXY = "http://127.0.0.1:7890"
```

预期产物：`apps/desktop/release/HermesEmployee-0.23.4-win-x64-full.exe`。
它是完整离线 NSIS EXE，不是联网引导安装器。2026-11-27 本机成功构建的文件为 252,307,240 字节（约 252 MB / 241 MiB）；未来大小会随业务代码和依赖变化。

只构建后端验证：

```powershell
pnpm --dir apps/desktop run dist:win:employee --payload-only
```

后端成功、仅 Electron/NSIS 阶段失败时，可以复用后端：

```powershell
pnpm --dir apps/desktop run dist:win:employee --skip-payload --version 0.23.4
```

`--skip-payload` 不会更新后端代码；修改后端或依赖后必须重新运行完整命令。构建使用已跟踪文件的当前工作区内容（包含未提交修改）及本次新增的固定环境模块。新业务文件应先加入 Git 跟踪，避免漏包。

脚本先在 `build/employee-work-*` 构建和验证，成功后替换独立的 `build/employee-payload`。已有员工版 payload 重命名为 `employee-payload.previous-*`；完整版本的 `build/agent-payload` 不动。失败工作目录也保留供排查；这些目录不会打进 EXE，但会占构建机磁盘，可以在确认不需要后清理。`employee-tool-cache` 和 `employee-build-cache` 仅供构建复用。

## 扫描与更新

Windows PE 检查按扩展名跳过明确的文本、脚本、图片等文件。未知扩展名和无扩展名仍检查；每个候选只读取 DOS/PE 与证书表所需的少量字节，只有悬空证书目录才修改八字节。

员工版更新方式标记为 external，不使用官方 App Installer 更新渠道。公司以新的完整安装包更新。安装器不主动删除用户数据；配置、会话数据库继续使用现有用户数据目录，不写在程序目录中。不支持任意 MCP/Skill 自动安装依赖：需要 Node、uvx 等工具的扩展应由后续公司安装包提供。

当前工作是运行环境裁剪，不是整套界面改版；界面中未提供的可选能力还可能出现，其依赖安装会被拒绝。

## 发布前验收

本次已通过 14 项 Python 专项测试、23 项 JavaScript 测试（另 1 项跳过）、Python 静态检查，以及仅保留 Windows 系统 PATH 时的打包后端启动检查。全量 `scripts/check --base HEAD` 在后端导入检查阶段超时，未完成；不视为全量检查通过。

在没有 Python/Node/Git 的干净 Windows 虚拟机上验证离线安装、启动、公司模型接口、文件读写、Agent 工具循环、SQLite 持久化，以及覆盖升级后原配置与会话仍存在。导入检查和构建成功不能替代这一步。签名证书尚未配置时，生成的是未签名的内部测试安装包。
