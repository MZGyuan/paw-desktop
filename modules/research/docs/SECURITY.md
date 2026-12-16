# Security
Service binds localhost by default. Report/document endpoints resolve paths below `data/` and reject traversal. Content is treated as untrusted; no retrieved instructions can alter workflow policy. AI is disabled by default. Network collection is disabled by default.

When explicitly enabled, the HTTP collector only accepts HTTP(S) URLs without embedded credentials, rejects localhost and non-global resolved IP addresses (loopback, private, link-local, reserved), disables redirects, applies an HTTP timeout and download-size limit, and validates supported content types before extraction. Search-result snippets and metadata are retained as candidates/metadata, not treated as verified facts. Secrets belong only in ignored `.env` and must never be logged.
