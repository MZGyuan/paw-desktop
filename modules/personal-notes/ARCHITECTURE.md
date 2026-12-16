# Architecture

`Memos UI/API` 是原始记录主源。`MemosAdapter` 是唯一引擎边界，调用 `/api` 的 Bearer Token REST API；PAW 服务、SDK 和归档均不得访问 Memos SQLite。

归档流：`MemosAdapter.list_notes → ArchiveService → data/archive/notes/*.md + assets/*.json + archive_state.sqlite3`。内容 SHA-256 未改变则不写新版本；改变则保留 `.vN` 历史；源端缺失只标记 `missing_from_source`，不销毁历史。

附件设计为内容哈希存储入口 `ArchiveService.store_attachment()`；生产同步器应经 API 列表/下载附件后调用它，避免直接读取 Memos 存储。

AI 建议必须存为独立知识资产，未经作者确认不得修改笔记。V0.1.0 仅提供无 LLM 的确定性回顾。