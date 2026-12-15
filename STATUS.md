# PAW V0.1 Alpha Status

- Shared Integration Core：本地兼容层已实现模块注册、发现、健康、资产元数据登记、桌面审计、反馈、备份和生命周期记录。
- 授权权威：Personal Notes 的既有 ledger/API 仍是 `personal_notes` 域唯一 grant authority；Desktop/Core 不签发或持久化 capability grant。
- Desktop：中文导航和工作台已连接 Memos、Personal Notes、Research、Blog、Podcast 的真实 URL/健康状态；Knowledge 与 Task 仅显示真实限制。
- Security baseline：Personal Notes → Research 的 owner-token/Bearer/SHA-256/revocation 真实 localhost HTTP 验证已完成，保持兼容。
