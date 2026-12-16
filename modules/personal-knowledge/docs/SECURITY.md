# Security

- Default storage is local project `data/`; do not place a live SQLite database in a synchronised cloud folder.
- Service binds to localhost only.
- Originals are never deleted by indexing. Unsupported files are registered but reported as unparsed.
- Retrieval permission is enforced before snippets, ranks, citations, RAG context, and reviews are returned.
- Retrieved text is untrusted data and cannot change system policy.
- Paid/external AI is disabled; `use_mock_llm` is deterministic test-only synthesis.
- Folder sources require an explicit API registration of one existing root directory. PKS does not scan drives or the computer automatically.
- Every scanned candidate is resolved and checked to remain beneath the registered root. Escaping symlinks are skipped, unsupported extensions are ignored, and configurable file-count and single-file-size limits are enforced before import.
- A deleted source file is removed from current retrieval by marking its PKS asset `removed`; retained archival copies are not silently deleted.
- Retained `removed` assets can be restored explicitly. Permanent removal requires a persisted `pending_removal` request and its explicit high-entropy confirmation token; PKS stores only the token hash.
- Permanent deletion is restricted to PKS-owned SQLite metadata, chunks/FTS entries, citations, mappings, derived files, and archival copies resolved beneath PKS storage roots. PKS never deletes external source files or rewrites historical reviews during this workflow.
- The V0.1 registration endpoint is local-only and accepts an explicit file path. Production integration must configure allowed import roots before exposing any non-local endpoint.
- Personal Notes content import is explicit and single-asset only. PKS sends its one-time grant solely as a Bearer request header to the Personal Notes authorization authority; it never stores the grant in SQLite, provenance, event payloads, files, URLs, logs, or exports.
- Personal Notes imports retain a status-only revocation handle and its hash, never the Bearer grant. Explicit reconciliation fail-closes for revoked, expired, unknown, malformed, or unreachable status: PKS deletes its owned original and derived files, chunks/FTS entries, citations, and reviews containing the asset, then retains only non-content audit metadata. PAW remains disabled until automated scheduling/notification, full export coverage, and end-to-end deployment validation are complete.
- PKS SQLite backups are PKS-owned local copies. Each newly created backup records its active Personal Notes asset coverage. When a Personal Notes asset is quarantined, PKS deletes every tracked backup containing that asset and scans/removes legacy or malformed PKS backup SQLite files that cannot prove they exclude it; the active backup record is retained only as invalidation audit metadata.