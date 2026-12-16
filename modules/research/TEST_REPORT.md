# Test report

## Verified
- Python 3.13.17 at `D:\python 3.13\python.exe`; SQLite 3.50.4; FTS5 enabled.
- Project `.venv` and local Git repository created.
- `python -m compileall -q app sdk tests run.py`: passed (`COMPILE_OK`).
- Core fixture tests: passed (`CORE_TESTS_OK`): database initialization, topic creation, byte-level SHA-256 deduplication, FTS query, document/event persistence, report write, and SQLite backup.
- Workflow fixture validation: both initial and incremental runs completed; report versions were `1` and `2`; FTS returned stored content; 9 local events were written; backup succeeded.
- Manifest JSON validation and SDK import passed.
- `pip install -e '.[dev]'` completed successfully in the isolated Python 3.13 virtual environment.
- Installed and import-verified runtime dependencies include FastAPI 0.168.0, Uvicorn 0.56.0, Pydantic 2.14.4, HTTPX 0.29.0, APScheduler 3.11.3, DDGS 9.16.1, Feedparser 6.0.14, Trafilatura 2.4.0, Pypdf 6.21.4, and Pytest 9.2.0.
- Full pytest suite: **3 passed, 1 warning in 4.44s**. The warning is an upstream Starlette TestClient deprecation warning about the installed httpx integration; it does not fail the tests.
- FastAPI application construction verified with 23 routes; OpenAPI paths are `/api/docs` and `/api/openapi.json`.
- A real Uvicorn process bound to `127.0.0.1:7861` and returned HTTP 200 for health, topic creation, run creation/status polling, schedule creation, report listing, research-package export, docs, and OpenAPI. The test process was stopped; port 7861 was confirmed closed afterward.
- Source-adapter fixture suite: **6 passed, 2 warnings in 5.13s**. It uses mocked HTTP responses and verifies OpenAlex/Crossref/arXiv normalization, SSRF rejection before request dispatch, and fixture-based metadata archiving when explicit collection is enabled.

## Not implemented or not externally verified
- OpenAlex, Crossref and arXiv discovery adapters plus RSS/DDGS/web/PDF extension adapters are implemented and fixture-tested. No live external collection test was performed, and RSS/web/PDF retrieval is not yet wired into the default research workflow.
- APScheduler is installed, but only persistent schedule definitions/API are implemented. Automatic schedule dispatch, missed-run policy and overlap prevention are not yet implemented.
- LangGraph is still deferred; the current bounded persistent deterministic workflow is not a compiled LangGraph graph.
- Provider-backed AI planning/synthesis, budget accounting, credential configuration and paid-provider tests are not implemented; AI remains disabled by default.
- The live Podcast Studio consumer contract was not available, so research-package compatibility is mock/schema-level only.
- No paid provider call, LLM call, external network collection, or external transmission was performed.

## Personal Notes authorization hardening regression (2026-12-15)

- `python -m compileall -q app` passed.
- Full pytest suite: **11 passed, 6 warnings in 9.45s**.
- Personal Notes import tests: **2 passed**; the new case rejects a payload whose declared `content_sha256` does not match the received UTF-8 content.
- The Personal Notes client sends a grant only in `Authorization: Bearer`; it does not place the capability credential in URL query parameters.
- Import verifies received-content SHA-256 against both `content_sha256` and Personal Notes asset `content_hash` before archival, then persists `source_content_sha256` in document provenance.
- Warnings are existing dependency/runtime deprecations (Starlette TestClient, FastAPI event hooks, and optional SOCKS support); no test failed.
- The hardened Personal Notes contract passed real localhost HTTP revalidation on 2026-12-15: an owner-token-managed, default-expiring grant was created; query-param grant transport was rejected with 401; Bearer import succeeded; source SHA-256 provenance matched the Personal Notes content and asset hashes; revocation caused both direct reads and repeat imports to return 403.
- During this validation, SHA-256 deduplication exposed an old-metadata path. The repository now merges new non-sensitive provenance on deduplication and removes any legacy `authorization_grant_id`; documents retain only `authorization_grant_present: true`, never the capability value itself.
- Deduplication identity is source-aware: same-content evidence from distinct source URLs/assets is stored as separate documents with independent provenance, while original bytes remain content-addressed by their SHA-256.
