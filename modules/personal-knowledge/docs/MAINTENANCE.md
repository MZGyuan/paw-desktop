# Maintenance

## Folder sources

Use the folder-source check endpoint before and after a filesystem migration. It reports unavailable roots, missing mapped assets, active/missing-state mismatches, missing archival copies, and assets whose index is not current.

Pause a source before a long manual filesystem operation. A paused source rejects sync requests. Resume it when ready, then perform an explicit sync.

## Background jobs

Folder synchronization returns a job identifier and runs in a local daemon thread. Inspect it with the index-job endpoints. Only one pending/running folder-sync job may exist for one folder source. Cancellation is cooperative: it is recorded immediately and takes effect before work begins or after the current safe synchronization boundary, rather than abruptly terminating an active SQLite or archival write.

On startup, unfinished folder jobs from a prior PKS process are marked `stale`, not resumed. Inspect their stored result/error and explicitly invoke the retry endpoint when the source folder is ready. This preserves a clear audit trail and avoids hidden reprocessing after shutdown, sleep, or a crash.

Removing a source only removes the scan configuration and its relative-path mappings. It deliberately retains PKS assets and original archival copies; deletion of knowledge requires a separately reviewed retention/removal workflow.

## Retention and removal

When a folder sync marks a missing file `removed`, it disappears from retrieval but remains available through the removed-assets endpoint and keeps its archival copy. Restore it when needed; this returns the asset and its mapping to active retrieval without requiring the original filesystem file to reappear.

For irreversible deletion, first inspect the impact report and create a removal request. The asset enters `pending_removal`, remains unavailable for retrieval, and the request response returns an explicit confirmation token. Store that token only long enough to approve the request: the database records only its digest. Approval deletes only PKS-owned asset data and archival/derived files. Cancel a pending request to return the asset to `removed`. Reviews are historical artifacts and are reported as affected but not mutated.

## Backup

Use `POST /api/v1/maintenance/runs` to create a SQLite backup. Stop PKS before copying a complete `data/` directory manually.