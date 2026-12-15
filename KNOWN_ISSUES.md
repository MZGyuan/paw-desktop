# Known Issues

- 当前环境未安装 PyWebView；启动脚本会优先使用 Microsoft Edge 的 `--app` 独立应用窗口作为可靠图形 fallback。安装 `pywebview` 后会自动使用 PyWebView 原生窗口；若系统没有 Edge，才回退到默认浏览器。
- 当前模块启动日志为模块级追加文件，尚未实现按日期或文件大小的日志轮转；后续版本可在不影响诊断连续性的前提下增加轮转策略。
- Personal Knowledge Studio 的历史默认端口与 Personal Notes 冲突；Alpha 禁用其自动启动，避免破坏已验证服务。
- 关闭浏览器/桌面窗口不会自动停止 PAW 启动的后台模块；可在系统设置停止 PAW 所有进程，或关闭 PAW 服务以安全停止其所拥有模块。
- 撤销 Personal Notes grant 阻止未来读取，不自动删除此前已授权导入的 Research 历史证据。Alpha 不会自动把这些内容写入 RAG、导出或派生报告。
