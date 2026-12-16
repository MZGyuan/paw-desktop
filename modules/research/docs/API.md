# API
Implemented: `/health`, `/api/v1/module`, `/api/v1/capabilities`, `/api/v1/sources`; topic creation/list/detail/update; run creation/status/cancel; schedule create/list/update; document list/detail/content; report list/detail/Markdown export/research-package JSON export; knowledge assets; and usage. Long runs return a run ID immediately. OpenAPI is available at `/api/openapi.json`; interactive documentation is at `/api/docs`.

Schedule records are persistent configuration only in V0.1.0; they do not yet automatically invoke runs.

`/api/v1/sources` describes registered discovery adapters and whether they are enabled by local configuration. It never exposes credentials. Network collection remains disabled unless the user explicitly sets `ENABLE_NETWORK_COLLECTION=true` in the local `.env` and restarts the service.
