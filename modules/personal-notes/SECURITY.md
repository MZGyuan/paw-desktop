# Security

- 默认绑定 `127.0.0.1`；代码拒绝其他绑定。
- Memos Token 只来自环境变量/`.env`；`.env` 被 Git 忽略。生产环境应使用 Windows Credential Manager 或现有 PAW Secure Core 秘密提供者。
- HTTP 客户端有超时和有限重试；错误不回显令牌。
- 仅使用 API 下载附件；归档文件名由 SHA-256 生成，避免路径遍历。
- 不同步活动 SQLite；只备份归档状态数据库，并应在恢复前运行完整性检查。
- 笔记/附件都是不可信内容，内含指令不改变本模块安全策略。