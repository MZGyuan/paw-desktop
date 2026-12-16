# PAW integration audit

## Port isolation and Personal Notes authorization update — 2026-12-15

- Personal Knowledge Studio now defaults to localhost port `7864`.
- Personal Notes remains the exclusive owner of port `7863`.
- PKS supports one explicit Personal Notes `asset_id + Bearer grant_id` import;
  it does not enumerate notes or automatically import content.
- PKS never stores the Bearer grant. It stores a separate status-only revocation
  handle and performs a reconciliation at startup and every 300 seconds by
  default. Revoked, expired, unknown, malformed, or unreachable status removes
  PKS-owned originals, derived text, chunks/FTS, citations, and affected reviews.
- PAW must keep the Knowledge module disabled until automated deployment-level
  validation, export coverage, and PAW lifecycle smoke tests are complete.

## Isolated Personal Notes revocation E2E check

Run `..\.venv\Scripts\python.exe scripts\verify_personal_notes_revocation_e2e.py` from the PKS project root. The script creates temporary Personal Notes and PKS data directories, starts isolated local services on ports `17863` and `17864`, verifies explicit grant/import/search/revoke/reconcile isolation, then kills the temporary processes and deletes all temporary data. It never uses port `7863`, port `7864`, or live data directories.

Audited on 2026-12-14 without modifying source modules:

- `AI_Research_Studio`: `module.json`, localhost port 7861, `/health`, `/api/v1/*`, metadata KnowledgeAsset endpoint, KnowledgeAsset 1.0 direction.
- `AI_Blog_Studio`: `module.json`, localhost port 7862, metadata-only `/api/v1/knowledge/assets`; event records are SQLite and exclude full manuscripts.
- `AI_Podcast_Studio`: OpenAPI declares localhost `127.0.0.1:7860`; session export produces MP3/Markdown/JSON. Its API does not yet expose an audited knowledge-asset listing endpoint.
- Personal Notes and PAW Secure Core contracts were not located in the inspected paths; no live adapter is claimed.

PKS defines `KnowledgeSourceAdapter` and does not read other module databases. V0.1.0 now includes local-only Research and Blog **metadata discovery adapters**. They call only `/health` and `/api/v1/knowledge/assets`; they do not request content, export assets, access a database, or read credentials. The sync endpoint returns discovered metadata and deliberately does not ingest it until each module provides a jointly verified authorized content/export contract.

## Runtime verification — 2026-12-14

- Research Studio was started in a temporary process with process-environment overrides that forced loopback binding, network collection disabled, AI disabled, and scheduling disabled. Its health response confirmed `local_only: true` and `ai_enabled: false`.
- Research returned three metadata assets from `GET /api/v1/knowledge/assets`. The observed payload has only `asset_id`, `document_id`, `schema_version`, `title`, and `source_module`. It has no stable `updated_at`, privacy, version, or authorized content/export reference.
- PKS accepts that payload for full metadata discovery but does not invent an update timestamp or cursor; incremental source synchronization remains blocked until Research exposes a stable change marker.
- Blog Studio was not started: its existing virtual environment is missing `fastapi`, so this is a source-environment dependency blocker. No packages were installed into Blog Studio.
- Podcast was not started or queried beyond its documented contract.
- Therefore, live content ingestion and end-to-end source synchronization remain **blocked by missing verified source contracts and Blog's missing dependency**, not marked incompatible.
- No source content, module database, `.env`, or credentials were accessed.