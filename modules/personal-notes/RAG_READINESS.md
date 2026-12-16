# RAG Readiness

未来索引器应读取 `GET /api/v1/knowledge-assets` 或 `data/archive/assets/*.json`，并且按 `privacy_level`、`access_permissions`、`author_type` 和来源资产 ID 执行过滤。返回内容必须引用 `source_note_id` 与 `asset_id`。禁止把 RAG 结果反向同步成 Memos 原文，禁止忽略私密级别。