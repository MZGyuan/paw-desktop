# Test report 鈥?2026-12-14

## Executed command

```powershell
$env:PYTHONPATH='modules\personal-knowledge'
.\.venv\Scripts\python.exe -m pytest -q tests
```

## Actual result

- Exit code: `0`
- Result: `19 passed, 1 warning in 16.82s`

## Coverage exercised

- Stable registration, archive preservation, duplicate detection and SQLite backup.
- Chinese/English and technical-identifier retrieval.
- Authorization filtering before retrieval.
- Changed source content replacing stale chunks.
- Date-range review generation.
- FastAPI asset/index/query/citation flow using an isolated test repository.
- Read-only local HTTP Blog adapter, incremental metadata filtering, no-content enforcement, and non-local URL rejection.
- Observed minimal Research metadata contract: no fabricated update timestamp or incremental cursor when the source does not expose a stable update marker.
- Source metadata snapshot persistence, idempotent hash deduplication, source status persistence, and confirmation that a metadata sync cannot create a PKS searchable knowledge asset.
- Explicit folder registration and sync: initial import, unchanged-file idempotency, changed-file re-indexing, deletion removal from retrieval, file-size enforcement, and API route coverage.
- Folder observability/maintenance: relative-only listing, consistency inspection, pause/resume enforcement, and non-destructive source removal retaining registered assets.
- Background folder jobs: pending/running/completed lifecycle, same-source lock, cooperative cancellation before work begins, API job detail lookup, and cancellation endpoint coverage.
- Startup recovery of interrupted folder jobs to `stale`, explicit retry into a new job, and per-file progress reporting for multi-file sync.
- Retained removed-asset visibility and restore to retrieval.
- Two-stage permanent-removal request creation, impact reporting, invalid confirmation-token rejection, approved PKS-owned deletion, preservation of external source files, and FastAPI endpoint coverage.

## Warning

The installed Starlette TestClient emits an HTTPX-integration deprecation warning. It did not cause test failure. Track it during the next dependency upgrade.