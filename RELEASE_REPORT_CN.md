# PAW V0.1.1 Alpha 维护发布报告

发布日期：2026-12-15（Windows 本机）

## 应用位置与启动

- 应用源码：`C:\Users\MZG\.cline\data\workspaces\chat\paw-v0.1-alpha`
- 桌面快捷方式：`C:\Users\MZG\Desktop\PAW V0.1 Alpha.lnk`
- 日常启动：双击桌面快捷方式。
- 图形窗口：优先使用 PyWebView；当前环境未安装 PyWebView，使用 Microsoft Edge `--app` 独立应用窗口 fallback。日常使用不需要 VS Code、Cline、CMD 或 PowerShell。
- 本地 Hub 地址：`http://127.0.0.1:7870`（仅供程序内部/故障排查使用）。

## 实际可用功能

- 中文导航：工作台、专题研究、个人记录、个人知识库、Blog、Podcast、周期总结、日常任务、使用反馈、系统设置。
- 从工作台显示真实模块状态：可用、已停止、不可用、失败；不会把未完成模块伪装为可用。
- 打开 Memos；Memos 是个人笔记的日常创建、编辑与保存界面。
- 按需启动并打开 Personal Notes、Research、Blog、Podcast 的现有本地 Web UI；停止操作仅针对 PAW Desktop 自己启动并记录的进程。
- 每个模块的启动操作串行化；并发点击、重复打开或并发 Research 请求不会重复创建子进程。若模块端口由非 PAW 进程占用，PAW 会安全失败，绝不按端口停止该进程。
- Desktop 启动前检测既有健康 PAW Hub，并用 Windows named mutex 避免重复双击快捷方式导致 `7870` 重复绑定。
- 工作台不再隐式请求或启动 Research；仅进入“专题研究”页面或执行创建/导入操作时才连接/启动 Research。
- 模块启动错误返回模块名称、可重试状态和启动日志路径的中文诊断；不包含 owner token 或 grant。
- 同步 Personal Notes 的资产**元数据**到 Shared Integration Core；不自动读取正文。
- 通过既有 Personal Notes authority 创建/撤销单资产 Research grant；Desktop 不签发也不保存 capability。
- 通过既有 Research API 使用 `asset_id + grant_id` 导入已明确授权的个人记录；内容 SHA-256 与溯源由既有安全契约验证。
- 查看 Research topic / 已授权个人记录证据列表；打开原模块界面查看完整报告与原始证据。
- Feedback Inbox：Bug、易用性、新需求、AI 输出质量、性能问题；支持 Markdown/JSON 导出。
- Desktop SQLite 备份入口。

## 当前不可用或部分可用

- Personal Knowledge Studio：未自动启动。其历史端口与 Personal Notes 冲突，且撤销后的 RAG 访问治理未完成；Alpha 显式禁用该路径。
- 日常任务：尚无实际模块，界面明确显示未实现。
- 高级 AI、Supervisor Agent、自动化 RAG、自动化维护：未作为 Alpha 发布条件。
- Podcast 的实际录音/AI Provider 可用性依赖其独立本地配置；Desktop 只报告和打开真实模块，不伪造 Provider 可用。

## Shared Integration Core 状态

最小 Shared Integration Core 位于 Desktop Hub 中，具备：模块注册/发现、健康聚合、资产元数据登记、跨模块审计、反馈、生命周期记录、Desktop 备份和共享配置。

授权迁移原则：`personal_notes` 授权域仍以 `E:\Productivity\Personal_Notes_Studio\data\integration_authorization.sqlite3` 的既有 ledger/API 为唯一权威来源。Core 不创建第二套 grant 账本，不会签发冲突权限。

## 安全与撤销语义

- 真实 HTTP 安全验证已完成：owner token、短时 expiry、Bearer grant、query grant 拒绝、内容 SHA-256、审计、撤销后跨模块拒绝。
- grant、owner token 不写入 Desktop 数据库、桌面审计、资产 metadata 或 URL。
- **撤销是未来访问撤销，不是历史副本删除。** 已经在授权有效期内导入 Research 的内容会保留为历史证据，避免静默改写研究记录。
- Alpha 不会自动将这些历史授权副本写入 Knowledge/RAG、缓存、导出或派生报告。若将来启用 RAG/导出，必须增加显式当前授权检查和用户确认。
- 相同正文但来源资产不同，会保留独立 Research document/provenance；原始字节仍按内容 SHA-256 去重复用。

## 用户数据、备份与恢复

- Desktop 数据：`E:\Productivity\PAW_Desktop_Data\paw_desktop.sqlite3`
- Desktop 备份：`E:\Productivity\PAW_Desktop_Data\backups\`
- 个人记录与 Memos：`E:\Productivity\Personal_Notes_Studio\data\`（含 `memos`）
- Research 数据：`E:\Productivity\AI_Research_Studio\data\`
- 发布前恢复快照：`E:\Productivity\PAW_Recovery\pre_alpha_20261215_101405`
- 快照完整性：`SHA256_MANIFEST.json`；恢复说明：`RECOVERY.md`。

恢复步骤：先停止需要恢复的 PAW API；先复制当前数据目录作为新的保护副本；再按 `RECOVERY.md` 将目标模块的 snapshot data 拷回原数据目录；最后启动并检查 `/health`。不要覆盖 Memos、Personal Notes 或 Research 数据前跳过当前数据备份。

## 实际验收结果

- Desktop Hub：HTTP health `ok`。
- 维护回归：`python -m compileall -q app tests` 通过；`pytest -q -ra` 为 **13 passed**；`git diff --check` 通过。
- 中文图形界面：已验证。
- 桌面快捷方式：已创建。
- Personal Notes / Research：通过 Desktop 按需启动并均健康。
- Personal Notes 元数据资产同步：已验证 1 条。
- 反馈提交/持久化：已验证。
- Desktop 备份：已验证生成。
- 生命周期恢复/安全停止：已验证 Hub 重启后能够停止其已记录且命令行匹配的 Personal Notes/Research；Memos 5230 保持运行。
- Existing security contract：真实 HTTP 验证结果已保留，且新增跨来源去重回归通过。

## 已知问题

见 `KNOWN_ISSUES.md`。当时正在运行的 PAW Hub 是维护前启动的 `0.1.0-alpha` 进程；请通过桌面快捷方式的下一次启动加载本维护版。后续开发将以 Feedback Inbox 的真实日常使用反馈为优先级输入，不会根据单条反馈自动修改生产代码。