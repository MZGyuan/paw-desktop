# Knowledge Schema

模式位于 `contracts/knowledge_asset.schema.json`。每个 Markdown 历史版本对应一个 JSON `KnowledgeAsset`，保留 `asset_id`、`source_note_id`、`document_id`、时间、标签、语言、内容哈希、隐私等级、版本和溯源。

`author_type=human` 的原始笔记与 `author_type=ai` 的建议/分析必须分离。`original_file_path` 为相对 `data/` 的路径，便于迁移。`index_status=pending` 是未来 RAG 服务的交接点；本版不实现向量库。