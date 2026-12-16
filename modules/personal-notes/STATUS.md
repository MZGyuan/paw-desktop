# Status

实现状态：P0 源码、隔离环境与 mock/API 自动化测试已完成。Python 编译通过；安全收口后的 pytest 实测 **6 passed，1 warning**。

Memos 状态：官方 Windows AMD64 ZIP 已完成 SHA-256 校验，原生 `memos.exe --help` 已实际通过。已以项目脚本启动原生实例；`http://127.0.0.1:5230/` 实测返回 HTTP 200。启动参数固定为 `127.0.0.1:5230`，数据目录为 `data/memos/`。

真实集成状态：PAT 已本地配置并实际验证；Memos 26.11.3 的私有中文 Markdown 笔记创建、读取、更新、版本化归档、KnowledgeAsset、确定性回顾、附件创建和附件关联均已通过。附件原始字节下载/物理归档尚未完成：Memos 资源 API 返回元数据，正式字节下载路由尚未在固定版本本机环境中核验，适配器会安全拒绝该操作而不会伪造下载成功。

跨模块授权状态：Personal Notes → Research 的单资产导入已完成真实 localhost HTTP 验证。当前安全契约要求本机 owner token 管理 grant；grant 必须短时到期；读取 grant 只允许 `Authorization: Bearer`，不接受 URL query；响应/导入会双向校验 UTF-8 内容 SHA-256。2026-12-15 已现场验证默认到期、query 拒绝、Bearer 读取、Research 完整性溯源、撤销后直接读取/再次导入拒绝及审计顺序。测试 API 已停止，Memos 保持运行。