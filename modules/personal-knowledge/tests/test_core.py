from pathlib import Path
import threading
import time
from app.core import KnowledgeRepository

def test_register_index_search_permissions_and_backup(tmp_path: Path):
    source = tmp_path / 'note.md'
    source.write_text('# 检索实验\n\nPersonal Knowledge Studio 使用 SQLite FTS5 和混合检索。\n\nEnglish identifier: PKS-2026-ALPHA.', encoding='utf-8')
    repo = KnowledgeRepository(tmp_path / 'store')
    asset = repo.register_file(source, title='双语检索笔记', permissions=['owner'])
    first_job = repo.index(asset)
    assert repo.get_asset(asset)['index_status'] == 'indexed'
    assert repo.search('PKS-2026-ALPHA', mode='hybrid')[0]['asset_id'] == asset
    assert repo.search('混合检索', mode='hybrid')[0]['asset_id'] == asset
    assert repo.search('检索', principal='guest') == []
    assert repo.register_file(source, title='双语检索笔记', permissions=['owner']) == asset
    assert repo.backup().exists()
    assert first_job

def test_update_replaces_stale_chunks_and_review(tmp_path: Path):
    source = tmp_path / 'update.txt'
    source.write_text('obsolete-token only', encoding='utf-8')
    repo = KnowledgeRepository(tmp_path / 'store')
    asset = repo.register_file(source, source_asset_id='fixture:update')
    repo.index(asset)
    assert repo.search('obsolete-token')
    source.write_text('fresh-token weekly reflection', encoding='utf-8')
    assert repo.register_file(source, source_asset_id='fixture:update') == asset
    repo.index(asset)
    assert not repo.search('obsolete-token')
    assert repo.search('fresh-token')
    report = repo.review('2000-01-01T00:00:00+00:00', '2100-01-01T00:00:00+00:00')
    assert asset in report['coverage']


def test_source_metadata_snapshots_are_deduplicated_and_never_create_assets(tmp_path: Path):
    repo = KnowledgeRepository(tmp_path / 'store')
    metadata = [{'asset_id': 'source-a', 'title': 'Only metadata', 'updated_at': None}]
    first = repo.record_source_snapshot('research', 'http://127.0.0.1:7861', metadata, None)
    second = repo.record_source_snapshot('research', 'http://127.0.0.1:7861', metadata, None)
    assert first['new_snapshot'] is True
    assert second['new_snapshot'] is False
    assert first['snapshot_id'] == second['snapshot_id']
    assert repo.get_source_status('research')['asset_count'] == 1
    assert repo.list_assets() == []


def test_folder_source_import_update_delete_and_boundaries(tmp_path: Path):
    root = tmp_path / 'approved'
    root.mkdir()
    note = root / 'note.md'
    note.write_text('# 原始笔记\n\nfolder-token first value', encoding='utf-8')
    (root / 'too-large.txt').write_bytes(b'x' * 256)
    outside = tmp_path / 'outside.txt'
    outside.write_text('must not import', encoding='utf-8')
    repo = KnowledgeRepository(tmp_path / 'store')
    config = repo.register_folder_source(root, max_file_size_bytes=128)
    first = repo.sync_folder_source(config['folder_id'])
    assert first['imported'] == 1
    assert first['skipped'][0]['reason'] == 'file_too_large'
    assert repo.search('folder-token')[0]['title'] == 'note'
    assert repo.sync_folder_source(config['folder_id'])['unchanged'] == 1
    note.write_text('# 原始笔记\n\nfolder-token changed value', encoding='utf-8')
    assert repo.sync_folder_source(config['folder_id'])['updated'] == 1
    assert repo.search('changed value')
    note.unlink()
    assert repo.sync_folder_source(config['folder_id'])['removed'] == 1
    assert not repo.search('folder-token')
    with __import__('pytest').raises(ValueError):
        repo.register_folder_source(outside)


def test_folder_source_observability_pause_remove_and_consistency(tmp_path: Path):
    root = tmp_path / 'approved'
    root.mkdir()
    (root / 'note.txt').write_text('maintainable folder record', encoding='utf-8')
    repo = KnowledgeRepository(tmp_path / 'store')
    folder = repo.register_folder_source(root)
    folder_id = folder['folder_id']
    repo.sync_folder_source(folder_id)
    files = repo.list_folder_source_files(folder_id)
    assert files[0]['relative_path'] == 'note.txt'
    assert 'root_path' not in files[0]
    assert repo.check_folder_source(folder_id)['issue_count'] == 0
    repo.set_folder_source_state(folder_id, 'pause')
    with __import__('pytest').raises(ValueError):
        repo.sync_folder_source(folder_id)
    repo.set_folder_source_state(folder_id, 'resume')
    asset_id = files[0]['asset_id']
    repo.remove_folder_source(folder_id)
    assert repo.get_folder_source(folder_id) is None
    assert repo.get_asset(asset_id) is not None


def test_folder_sync_job_lifecycle_and_source_lock(tmp_path: Path, monkeypatch):
    root = tmp_path / 'approved'
    root.mkdir()
    (root / 'job.md').write_text('background folder job', encoding='utf-8')
    repo = KnowledgeRepository(tmp_path / 'store')
    folder_id = repo.register_folder_source(root)['folder_id']
    original = repo.sync_folder_source
    def delayed(folder: str, job_id: str | None = None):
        time.sleep(0.15)
        return original(folder, job_id=job_id)
    monkeypatch.setattr(repo, 'sync_folder_source', delayed)
    job = repo.start_folder_sync_job(folder_id)
    assert job['status'] in {'pending', 'running'}
    with __import__('pytest').raises(RuntimeError):
        repo.start_folder_sync_job(folder_id)
    for _ in range(50):
        current = repo.get_job(job['job_id'])
        if current and current['status'] in {'completed', 'failed', 'cancelled'}:
            break
        time.sleep(0.03)
    assert repo.get_job(job['job_id'])['status'] == 'completed'
    assert repo.search('background folder job')


def test_folder_sync_job_cancelled_before_start(tmp_path: Path, monkeypatch):
    root = tmp_path / 'approved'
    root.mkdir()
    (root / 'job.txt').write_text('cancel token', encoding='utf-8')
    repo = KnowledgeRepository(tmp_path / 'store')
    folder_id = repo.register_folder_source(root)['folder_id']
    gate = threading.Event()
    original = repo._run_folder_sync_job
    def blocked(job_id: str, source_id: str):
        gate.wait(1)
        original(job_id, source_id)
    monkeypatch.setattr(repo, '_run_folder_sync_job', blocked)
    job = repo.start_folder_sync_job(folder_id)
    assert repo.request_job_cancel(job['job_id'])['cancel_requested'] == 1
    gate.set()
    for _ in range(50):
        if repo.get_job(job['job_id'])['status'] == 'cancelled':
            break
        time.sleep(0.03)
    assert repo.get_job(job['job_id'])['status'] == 'cancelled'


def test_interrupted_folder_jobs_become_stale_and_can_retry(tmp_path: Path):
    root = tmp_path / 'approved'
    root.mkdir()
    (root / 'retry.md').write_text('retryable folder job', encoding='utf-8')
    data_dir = tmp_path / 'store'
    first = KnowledgeRepository(data_dir)
    folder_id = first.register_folder_source(root)['folder_id']
    with first.connect() as con:
        con.execute("""INSERT INTO jobs(job_id,kind,status,created_at,updated_at,detail,source_key,progress_done,progress_total,result_json,error,cancel_requested)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                    ('interrupted', 'folder_sync', 'running', '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00+00:00', 'old', f'folder:{folder_id}', 1, 2, '{}', None, 0))
    restarted = KnowledgeRepository(data_dir)
    stale = restarted.get_job('interrupted')
    assert stale['status'] == 'stale'
    assert stale['error'] == 'interrupted_job_requires_manual_retry'
    retried = restarted.retry_job('interrupted')
    assert retried['job_id'] != 'interrupted'
    for _ in range(50):
        status = restarted.get_job(retried['job_id'])['status']
        if status in {'completed', 'failed', 'cancelled'}:
            break
        time.sleep(0.03)
    assert restarted.get_job(retried['job_id'])['status'] == 'completed'


def test_folder_sync_job_reports_file_progress(tmp_path: Path, monkeypatch):
    root = tmp_path / 'approved'
    root.mkdir()
    (root / 'one.txt').write_text('one', encoding='utf-8')
    (root / 'two.txt').write_text('two', encoding='utf-8')
    repo = KnowledgeRepository(tmp_path / 'store')
    folder_id = repo.register_folder_source(root)['folder_id']
    observed: list[tuple[int, int]] = []
    original = repo.update_job_progress
    def observe(job_id, done, total, detail):
        observed.append((done, total))
        original(job_id, done, total, detail)
    monkeypatch.setattr(repo, 'update_job_progress', observe)
    job = repo.start_folder_sync_job(folder_id)
    for _ in range(50):
        if repo.get_job(job['job_id'])['status'] == 'completed':
            break
        time.sleep(0.03)
    result = repo.get_job(job['job_id'])
    assert result['status'] == 'completed'
    assert result['progress_done'] == result['progress_total'] == 2
    assert any(done == 1 and total == 2 for done, total in observed)


def test_removed_asset_restore_and_retention_removal_workflow(tmp_path: Path):
    root = tmp_path / 'approved'
    root.mkdir()
    source = root / 'retain.md'
    source.write_text('retention workflow evidence token', encoding='utf-8')
    repo = KnowledgeRepository(tmp_path / 'store')
    folder_id = repo.register_folder_source(root)['folder_id']
    repo.sync_folder_source(folder_id)
    asset_id = repo.list_folder_source_files(folder_id)[0]['asset_id']
    result = repo.search('workflow evidence token')[0]
    repo.citation(result)
    review = repo.review('2000-01-01T00:00:00+00:00', '2100-01-01T00:00:00+00:00')
    original = Path(repo.get_asset(asset_id)['original_file_uri'])
    assert original.is_file()
    source.unlink()
    assert repo.sync_folder_source(folder_id)['removed'] == 1
    assert repo.list_removed_assets()[0]['asset_id'] == asset_id
    impact = repo.removal_impact(asset_id)
    assert impact['chunk_count'] == 1
    assert impact['citation_count'] == 1
    assert review['review_id'] in impact['review_ids_with_historical_coverage']
    assert impact['folder_mappings'][0]['state'] == 'removed'
    assert impact['archival_copy'] == {'owned_by_pks': True, 'will_delete': True, 'exists': True}
    restored = repo.restore_removed_asset(asset_id)
    assert restored['source_status'] == 'active'
    assert repo.search('workflow evidence token')[0]['asset_id'] == asset_id
    assert repo.sync_folder_source(folder_id)['removed'] == 1
    pending = repo.create_removal_request(asset_id)
    assert pending['status'] == 'pending_removal'
    assert repo.get_asset(asset_id)['source_status'] == 'pending_removal'
    assert repo.list_removed_assets()[0]['asset_id'] == asset_id
    with __import__('pytest').raises(PermissionError):
        repo.approve_removal_request(pending['request_id'], 'incorrect-token')
    assert repo.get_asset(asset_id) is not None
    completed = repo.approve_removal_request(pending['request_id'], pending['confirmation_token'])
    assert completed['status'] == 'completed'
    assert repo.get_asset(asset_id) is None
    assert not original.exists()
    assert repo.get_removal_request(pending['request_id'])['confirmation_token_hash'] != pending['confirmation_token']


def test_permanent_removal_never_deletes_external_source_file(tmp_path: Path):
    source = tmp_path / 'external.txt'
    source.write_text('external source must survive', encoding='utf-8')
    repo = KnowledgeRepository(tmp_path / 'store')
    asset_id = repo.register_file(source, archive_copy=False)
    repo.index(asset_id)
    with repo.connect() as con:
        con.execute("UPDATE assets SET source_status='removed' WHERE asset_id=?", (asset_id,))
    request = repo.create_removal_request(asset_id)
    impact = request['impact']
    assert impact['archival_copy']['owned_by_pks'] is False
    assert impact['external_source_will_not_be_deleted'] is True
    repo.approve_removal_request(request['request_id'], request['confirmation_token'])
    assert source.is_file()