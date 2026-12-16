# Status — 2026-12-14

## Implemented and locally compiled

- Independent PKS 0.1.0 project, localhost FastAPI service, module manifest, Python SDK.
- SQLite metadata, SQLite FTS5 schema, originals/derived/backups separation.
- Stable source identity registration, archival copies, content hashes, parser warnings, Markdown/TXT/JSON/HTML/PDF/DOCX baseline parsing.
- Structure-aware chunks, deterministic offline hash-vector baseline, keyword/vector/hybrid retrieval, pre-retrieval permission filtering, citations, retrieval-only fallback, mock-RAG, date-range review, events and SQLite backup.
- Unit/API tests and contract schema.

## Verified environment

- Python 3.13.17 at `D:\python 3.13\python.exe`.
- PKS virtual environment created at `.venv`.
- Installed: FastAPI 0.168.0, Uvicorn 0.56.0, Pydantic 2.14.4, HTTPX 0.29.0, pytest 9.2.0, pypdf 6.21.4, python-docx 1.2.0.
- `compileall` passed for `app` and `sdk`.
- Automated test verification completed: `19 passed, 1 warning in 16.82s`, exit code `0`. The warning is an upstream Starlette TestClient deprecation notice concerning its current HTTPX integration.

## Not claimed as complete

- Full FastEmbed multilingual model and Qdrant Local evaluation/persistence are deferred: no model download was authorized or validated.
- Research/Blog metadata-only local HTTP discovery adapters are implemented and contract-tested. Podcast, Personal Notes, Secure Core, authorized content ingestion, async scheduler/cancellation, rich five-page web UI, evaluation metrics, and all requested documentation are not complete in this initial increment.
- The current automated suite passes; broader end-to-end testing against live PAW modules remains unverified because their services were not started or modified during this phase.
- FastEmbed, Qdrant Client, and ONNX Runtime are not installed in the PKS virtual environment. No embedding-model download, vector-store initialization, or paid/external AI call was performed.
- Live Research metadata contract verification succeeded with forced safe runtime flags: three minimal metadata assets were discovered. Blog live verification is blocked because its existing virtual environment lacks FastAPI; PKS did not modify it.
- Source metadata snapshots are now persisted independently from knowledge assets. Repeated identical discovery results are deduplicated by canonical metadata hash and generate a non-content `knowledge.source.synced` event.
- Explicit local folder sources are implemented with recursion, extension, count, size, resolved-path boundary checks, hash-based incremental indexing, and removal from current retrieval. They are tested only with temporary fixture directories; no user folder was registered or scanned.
- Folder sources now expose relative-path file mappings, last-sync statistics, pause/resume, non-destructive configuration removal, and deterministic consistency checks for roots, mappings, archival copies, and index state.
- Folder sync is now submitted as a persistent local background job with per-source serialization, job status inspection, and cooperative cancellation at safe synchronization boundaries.
- Interrupted pending/running folder jobs are conservatively marked `stale` on PKS startup; explicit retry creates a new job. Folder jobs now report safe per-file progress and stop additional work at cancellation boundaries.
- Removed folder assets now have explicit retained visibility and restoration. Permanent removal is a token-confirmed, persisted two-stage workflow with impact reports for chunks, citations, reviews, mappings, and PKS-owned archival/derived files; it never deletes external source paths or rewrites historical reviews.