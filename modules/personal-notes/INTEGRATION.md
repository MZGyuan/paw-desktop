# PAW Integration

模块 ID：`personal_notes`；默认地址：`http://127.0.0.1:7863`。

| 能力 | API |
|---|---|
| 健康检查 | `GET /health` |
| 创建/列出/读取笔记 | `POST /api/v1/notes`、`GET /api/v1/notes`、`GET /api/v1/notes/{id}` |
| 单向归档 | `POST /api/v1/archive/sync` |
| 导出资产 | `GET /api/v1/knowledge-assets` |
| 确定性周报 | `POST /api/v1/reviews/weekly` |
| 维护状态/备份 | `GET /api/v1/maintenance/status`、`POST /api/v1/maintenance/backup` |

跨模块只能使用这些记录化接口或 `sdk.PersonalNotesClient`。Research/Blog/Podcast/Task 模块只有在用户明确授权特定资产时才能读取；本模块不发布、不上传、不自动创建任务。

## V0.1 受控资产授权

- 仅可为一个 `asset_id` 创建 `metadata` 或 `content` grant；内容 grant 默认 15 分钟有效，且受 `PNS_GRANT_MAX_TTL_SECONDS` 上限约束。
- 创建、撤销和审计接口要求本机配置的 `X-PAW-Owner-Token`。缺少 `PNS_OWNER_TOKEN` 时这些管理接口会安全拒绝请求。
- 已授权读取使用 `GET /api/v1/integration/assets/{asset_id}?consumer_module=research&scope=content`，并且必须通过 `Authorization: Bearer <grant_id>` 提交能力凭据；不接受 URL 中的 `grant_id`。
- 内容响应包含 `content_sha256`，且必须与资产的 `content_hash` 一致。消费者应在持久化前验证该哈希。
- grant 是秘密能力凭据：只在创建响应中返回一次，不写入审计正文，也不应记录到 URL、日志或版本库。