# Open-source evaluation
| Component | Decision | Reason |
|---|---|---|
| FastAPI/httpx/Pydantic | selected | Lightweight local API and validation; follows Podcast Studio convention. |
| SQLite/FTS5 | selected | Present in verified Python 3.13 SQLite 3.50.4 build; portable local storage. |
| LangGraph | deferred optional | Module 4 patterns inform state/conditional routing, but package was not made a runtime dependency before compatibility/install validation. |
| DDGS | optional | Candidate discovery only; results must be archived/verified before claims. |
| Trafilatura/feedparser/pypdf | installed, adapter deferred | Installed and import-verified on Python 3.13.17; production extraction/adapters remain to be implemented and live-tested. |
| APScheduler | installed, execution deferred | Installed and import-verified. Persistent schedule definitions exist, but automatic dispatch is intentionally not enabled yet. |
| GPT Researcher/SearXNG | not integrated | Avoid second orchestration system / server requirement in MVP. |

No copied third-party source code is included. License notices should be finalized from installed distribution metadata before a public release.
