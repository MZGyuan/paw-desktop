# PAW V0.1.1 Alpha Desktop

本项目是 PAW 的本地中文桌面控制台与最小 Shared Integration Core。

## 日常启动

首次安装：运行 `scripts\setup.ps1`，再运行 `scripts\create-desktop-shortcut.ps1`。

以后直接双击桌面上的 **PAW V0.1 Alpha**。若安装 PyWebView，会显示独立窗口；当前 Windows fallback 会优先以 Microsoft Edge `--app` 模式显示独立应用窗口。两种模式都不需要 VS Code 或终端进行日常使用。重复双击快捷方式会复用已健康的 PAW Hub，不会再次绑定 `7870`。

## 数据边界

- 桌面数据：`E:\Productivity\PAW_Desktop_Data`。
- Personal Notes/Memos、Research 和其他模块保留各自原数据目录。
- Desktop 不保存 owner token 或 capability grant；它们仅在当前授权请求中转发给既有 Personal Notes/Research 安全契约。
- Grant 撤销阻止未来访问；不自动删除已获授权导入的 Research 历史副本。Alpha 禁止自动将这些历史副本加入 RAG/导出路径。

## Recovery

发布前恢复快照位于 `E:\Productivity\PAW_Recovery\pre_alpha_20261215_101405`，包含 SHA-256 清单和 `RECOVERY.md`。

## 当前实际功能

- 打开 Memos、个人记录、专题研究、Blog、Podcast 的本地界面；按需启动 Personal Notes、Research、Blog、Podcast（仅停止 PAW 自己启动的进程）。
- 模块启动按模块串行化：重复点击、Research 并行请求或并发打开不会重复创建同一个模块进程。若端口由其他进程占用，PAW 不会停止该进程，而会报告失败和启动日志位置。
- 工作台刷新只读取模块、资产和反馈状态；Research 会在进入“专题研究”页面或执行研究操作时按需连接/启动。
- 同步 Personal Notes 资产元数据，创建/撤销既有 Personal Notes authority 的 Research grant，并把单一资产导入 Research。
- 反馈 Inbox、Markdown/JSON 导出、Desktop SQLite 备份、真实模块健康状态。
- Personal Knowledge Studio 因端口/授权边界尚未完成而不自动启动；日常任务模块未实现。

## 诊断

- Desktop 启动日志：`E:\Productivity\PAW_Desktop_Data\logs\desktop-startup.log`。
- 模块启动日志：`E:\Productivity\PAW_Desktop_Data\logs\module-<module_id>-startup.log`。
- 模块启动失败时，界面会显示中文原因和日志路径；日志不会记录 owner token 或 capability grant。
