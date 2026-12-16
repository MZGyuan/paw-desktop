# Test Report

## 实际执行结果（2026-12-15，Windows 本机，0.1.1 Alpha maintenance）

- Desktop 环境：`C:\Users\MZG\.cline\data\workspaces\chat\paw-v0.1-alpha\.venv`；FastAPI、HTTPX、Uvicorn、dotenv、pytest 实际安装并可导入。
- 编译：`python -m compileall -q app` 通过。
- PAW Desktop 回归测试：**13 passed in 1.66s**；包括本地代理绕过、pythonw/Uvicorn 启动、模块无窗口启动、模块禁用保护、模块并发启动互斥、端口归属保护、既有 Hub 身份检查，以及 Research 页面懒加载。
- Research Personal Notes 导入回归：**3 passed in 1.61s**，覆盖正常授权导入、篡改 hash 拒绝，以及相同正文但不同 asset/source 的独立 document/provenance。
- Desktop 实际 localhost 验收：Hub `GET /health` 返回 `ok`；中文导航包含“工作台/个人记录/使用反馈”；通过 Hub 按需启动 Personal Notes 和 Research，二者均报告 `available`；Personal Notes 资产元数据实际登记 1 条；反馈实际保存；Desktop SQLite 备份实际生成。
- 生命周期恢复/停止验收：Hub 重启后，只有持久化 PID 且 Windows 命令行匹配已配置 `run.py` 的 Personal Notes/Research 进程可被停止；实际确认 7863 与 7861 已关闭，既有 Memos 5230 仍返回 HTTP 200。
- 快捷方式：已创建 `C:\Users\MZG\Desktop\PAW V0.1 Alpha.lnk`。
- PyWebView：当前环境未安装；实现已验证为 Edge `--app` 图形窗口 fallback，不依赖终端进行日常启动。
- 维护版运行态检查：Memos `5230`、Podcast `7860`、Research `7861`、Blog `7862`、Personal Notes `7863`、PAW `7870` 均返回 HTTP 200；本轮修改尚未重启当时已运行的 `0.1.0-alpha` PAW Hub，需通过桌面快捷方式的下一次启动加载 `0.1.1-alpha`。

## 安全基线

- Personal Notes → Research 的 owner-token 管理、Bearer capability、默认到期、SHA-256、撤销、审计的真实 HTTP 验证已在模块测试报告中完成并保持兼容。
- Desktop/Core 不签发、不持久化 capability grant；仅把它转发给既有 Personal Notes / Research 契约。
- Grant 撤销只阻断未来从 Personal Notes 读取；此前授权导入的 Research 历史副本不会自动删除。Alpha 不会自动把该类副本注册到 Knowledge/RAG、缓存、导出或派生报告。
