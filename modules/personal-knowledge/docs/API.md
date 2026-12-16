# API

Run `scripts/run.ps1`, then open `http://127.0.0.1:7864/api/docs`.

Implemented: health/module/capabilities, asset registration/list/detail/content, synchronous indexing job records, keyword/vector/hybrid search, retrieval-only or mock-RAG query, citations, review, and SQLite backup.

`GET /api/v1/sources`, `GET /api/v1/sources/{id}/status`, and `POST /api/v1/sources/{id}/sync` persist local source health and **metadata-only snapshots**. A snapshot stores metadata JSON, hash, discovery count and source cursor when available; it never creates PKS knowledge assets, chunks, embeddings, or original-file copies. Content ingestion remains blocked until the authoritative module exposes a separately verified export/content contract.

## Personal Notes explicit authorized import

`POST /api/v1/imports/personal-notes` accepts JSON `{ "asset_id": "...", "grant_id": "..." }`. PKS sends the grant only as an in-memory Bearer header to Personal Notes' existing authorization endpoint, fixed to `consumer_module=knowledge` and `scope=content`. PKS verifies the returned asset identity and SHA-256 before creating an archival copy and index. The grant is never written to PKS SQLite data, provenance, events, logs, URLs, or exports. This endpoint imports one explicitly selected asset only; it does not enumerate or automatically synchronize Personal Notes.

Grant revocation blocks future imports because Personal Notes rejects revoked grants. Existing imports are excluded through the reconciliation endpoint below; PAW nevertheless remains disabled until automated scheduling/notification, full export coverage, and end-to-end deployment validation are complete.

`POST /api/v1/imports/personal-notes/reconcile` checks every active Personal Notes import using its status-only revocation handle. `revoked`, `expired`, `unknown`, malformed, or unreachable status responses fail closed: PKS deletes its owned original and derived files, chunks/FTS entries, citations, and reviews containing the asset, then retains only non-content audit metadata with an `authorization_*` source status.

`POST /api/v1/maintenance/runs` creates a PKS-owned SQLite backup. Backup records include the active Personal Notes asset IDs covered at creation. Personal Notes reconciliation deletes tracked backups containing a quarantined asset and also removes legacy or malformed PKS backup SQLite files that cannot prove the asset is absent. The backup record remains only as invalidation audit metadata.

Folder ingestion is separate and explicitly authorized through `POST /api/v1/sources/folders`, `GET /api/v1/sources/folders`, and `POST /api/v1/sources/folders/{folder_id}/sync`. Folder sync now returns a persistent `job_id` immediately. Registered folder roots are scanned under configured recursion, extension, count, and size limits. Changed files are re-indexed; files absent from a later scan are removed from current retrieval without deleting retained archival copies.

Jobs: `GET /api/v1/index/jobs`, `GET /api/v1/index/jobs/{job_id}`, `POST /api/v1/index/jobs/{job_id}/cancel`, and `POST /api/v1/index/jobs/{job_id}/retry`. Folder jobs are serialized per folder source; a second sync request returns HTTP 409 while a pending/running job exists. Cancellation is cooperative and checked at safe synchronization boundaries; it never terminates an active file/database write. On application restart, unfinished folder jobs become `stale` and require explicit retry; PKS never silently resumes them.

Folder observability and maintenance: `GET /api/v1/sources/folders/{folder_id}/files`, `GET /api/v1/sources/folders/{folder_id}/check`, `POST /api/v1/sources/folders/{folder_id}/pause`, `POST /api/v1/sources/folders/{folder_id}/resume`, and `DELETE /api/v1/sources/folders/{folder_id}`. File listings expose only stored relative paths, hashes, sizes, mapping state and asset identifiers. Deleting a source removes its configuration and mappings only; it never deletes retained assets or originals.

## Retention and permanent removal

`GET /api/v1/assets` exposes only assets currently eligible for retrieval. `GET /api/v1/assets/removed` exposes retained `removed` and `pending_removal` assets for the requesting principal, including whether the archival copy is still present. `POST /api/v1/assets/{asset_id}/restore` returns a `removed` asset to active retrieval and restores any removed folder mapping.

Before permanent removal, inspect `GET /api/v1/assets/{asset_id}/removal-impact`. The report lists affected chunks, citations, folder mappings, reviews whose immutable historical coverage mentions the asset, and whether PKS owns an archival or derived file. Create a request with `POST /api/v1/assets/{asset_id}/removal-requests`; this changes the asset to `pending_removal` and returns the one-time confirmation token in that response only. Approve with `POST /api/v1/removal-requests/{request_id}/approve` and JSON `{ "confirmation_token": "..." }`. Invalid tokens return HTTP 403. Pending requests can be reverted with `POST /api/v1/removal-requests/{request_id}/cancel`; inspect stored audit state with `GET /api/v1/removal-requests/{request_id}`.

Approval completes the deletion synchronously: PKS deletes its asset metadata, chunks/FTS entries, citations, folder mappings, derived text and only an archival original located under PKS `data/originals`. It never deletes an external source path or edits historical review records.