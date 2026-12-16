# Open-source evaluation

| Component | Decision | Reason |
|---|---|---|
| FastAPI / Pydantic | Selected | Existing PAW modules use the same local REST pattern; Python 3.13 compatible. |
| pypdf / python-docx | Selected | Lightweight baseline parsers; parser failures and OCR-required PDFs are explicit. |
| SQLite FTS5 | Selected when runtime available | No server/Docker; structured metadata and exact identifiers remain searchable. |
| FastEmbed + multilingual-e5-small | Deferred optional enhancement | Needs a verified runtime/model download and Chinese/English evaluation before activation. |
| Qdrant Local | Deferred optional enhancement | Desired persistent vector backend, but not made a mandatory dependency before compatibility testing. |
| LangChain / LangGraph | Deferred | P0 deterministic pipeline does not need another orchestration layer. |
| Docling / LlamaIndex / RAGFlow / LightRAG | Not selected for P0 | Higher installation/resource/operational cost than baseline requirements. |

No paid model or external embedding API is used by default.