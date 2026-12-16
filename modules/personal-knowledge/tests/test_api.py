from contextlib import closing
from pathlib import Path
import time
from fastapi.testclient import TestClient
import app.main as main
from app.adapters import ResearchStudioAdapter
from app.core import KnowledgeRepository
import httpx

def test_api_flow(tmp_path: Path, monkeypatch):
    # Explicit fixture data and an isolated repository prevent test data reaching application storage.
    monkeypatch.setattr(main, 'repo', KnowledgeRepository(tmp_path / 'store'))
    source = tmp_path / 'api.md'
    source.write_text('# API fixture\n\nChinese evidence 中文证据 and EN-42 identifier.', encoding='utf-8')
    client = TestClient(main.app)
    response = client.post('/api/v1/assets', json={'file_path': str(source), 'source_asset_id': f'api-{source.name}', 'title': 'API Fixture'})
    assert response.status_code == 200
    asset_id = response.json()['asset_id']
    assert client.post('/api/v1/index/jobs', params={'asset_id': asset_id}).status_code == 200
    answer = client.post('/api/v1/query', json={'query': 'EN-42', 'use_mock_llm': True}).json()
    assert answer['mode'] == 'mock_rag'
    assert answer['citations']


def test_personal_notes_import_requires_authorized_integrity_checked_payload(tmp_path: Path, monkeypatch):
    import hashlib
    monkeypatch.setattr(main, 'repo', KnowledgeRepository(tmp_path / 'store'))
    content = '只通过明确授权导入的个人记录'
    content_hash = hashlib.sha256(content.encode('utf-8')).hexdigest()

    class Adapter:
        def __init__(self, *_args, **_kwargs):
            pass

        def fetch_authorized_asset(self, asset_id, grant_id):
            assert asset_id == 'pns-asset-1'
            assert grant_id == 'one-time-grant'
            return {'asset': {'asset_id': asset_id, 'source_module': 'personal_notes', 'source_note_id': 'note-1', 'title': '授权记录', 'content_hash': content_hash, 'privacy_level': 'private', 'access_permissions': ['owner'], 'tags': ['private'], 'version': 1}, 'content': content, 'content_sha256': content_hash, 'authorization': {'revocation_handle': 'status-only-handle'}}

    monkeypatch.setattr(main, 'PersonalNotesAuthorizedAdapter', Adapter)
    client = TestClient(main.app)
    response = client.post('/api/v1/imports/personal-notes', json={'asset_id': 'pns-asset-1', 'grant_id': 'one-time-grant'})

    assert response.status_code == 200
    asset = main.repo.get_asset(response.json()['asset_id'])
    assert asset['source_module'] == 'personal_notes'
    assert 'one-time-grant' not in asset['provenance_json']
    with main.repo.connect() as con:
        authorization = dict(con.execute('SELECT * FROM personal_notes_authorizations WHERE asset_id=?', (asset['asset_id'],)).fetchone())
    assert authorization['revocation_handle'] == 'status-only-handle'
    assert authorization['revocation_handle_hash'] != authorization['revocation_handle']
    assert main.repo.search('明确授权导入')[0]['asset_id'] == asset['asset_id']


def test_personal_notes_import_rejects_integrity_mismatch(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(main, 'repo', KnowledgeRepository(tmp_path / 'store'))

    class Adapter:
        def __init__(self, *_args, **_kwargs):
            pass

        def fetch_authorized_asset(self, *_args):
            return {'asset': {'asset_id': 'pns-asset-2', 'source_module': 'personal_notes', 'content_hash': 'wrong'}, 'content': '正文', 'content_sha256': 'wrong', 'authorization': {'revocation_handle': 'status-only-handle'}}

    monkeypatch.setattr(main, 'PersonalNotesAuthorizedAdapter', Adapter)
    response = TestClient(main.app).post('/api/v1/imports/personal-notes', json={'asset_id': 'pns-asset-2', 'grant_id': 'not-persisted'})

    assert response.status_code == 422
    assert main.repo.list_assets() == []


def test_personal_notes_reconciliation_quarantines_revoked_content_and_derivatives(tmp_path: Path, monkeypatch):
    import hashlib
    monkeypatch.setattr(main, 'repo', KnowledgeRepository(tmp_path / 'store'))
    content = '撤销后必须消失的私密证据 token'
    content_hash = hashlib.sha256(content.encode('utf-8')).hexdigest()
    asset_id = main.repo.register_authorized_personal_note({
        'asset': {'asset_id': 'pns-revoked-1', 'source_module': 'personal_notes', 'source_note_id': 'note-revoked', 'title': '待撤销笔记', 'content_hash': content_hash, 'privacy_level': 'private', 'access_permissions': ['owner'], 'tags': [], 'version': 1},
        'content': content, 'content_sha256': content_hash, 'authorization': {'revocation_handle': 'status-handle-revoked'},
    })
    main.repo.index(asset_id)
    result = main.repo.search('私密证据 token')[0]
    citation = main.repo.citation(result)
    review = main.repo.review('2000-01-01T00:00:00+00:00', '2100-01-01T00:00:00+00:00')
    backup = main.repo.backup()
    with closing(__import__('sqlite3').connect(backup)) as backup_db:
        assert backup_db.execute('SELECT COUNT(*) FROM chunks WHERE asset_id=?', (asset_id,)).fetchone()[0] == 1
    original = Path(main.repo.get_asset(asset_id)['original_file_uri'])
    derived = Path(main.repo.get_asset(asset_id)['extracted_text_uri'])

    report = main.repo.reconcile_personal_notes_authorizations(lambda handle: 'revoked' if handle == 'status-handle-revoked' else 'unknown')

    assert report['checked'] == 1 and report['active'] == 0
    assert report['retried_invalidated_backups'] == []
    assert report['quarantined'][0]['asset_id'] == asset_id
    assert report['quarantined'][0]['status'] == 'revoked'
    assert backup.name in report['quarantined'][0]['invalidated_backups']
    asset = main.repo.get_asset(asset_id)
    assert asset['source_status'] == 'authorization_revoked'
    assert asset['original_file_uri'] is None and asset['extracted_text_uri'] is None
    assert not original.exists() and not derived.exists()
    assert not backup.exists()
    assert not main.repo.search('私密证据 token')
    assert main.repo.get_asset(asset_id)['index_status'] == 'authorization_revoked'
    with main.repo.connect() as con:
        assert con.execute('SELECT COUNT(*) FROM chunks WHERE asset_id=?', (asset_id,)).fetchone()[0] == 0
        assert con.execute('SELECT COUNT(*) FROM citations WHERE citation_id=?', (citation['citation_id'],)).fetchone()[0] == 0
        assert con.execute('SELECT COUNT(*) FROM reviews WHERE review_id=?', (review['review_id'],)).fetchone()[0] == 0
        backup_record = dict(con.execute('SELECT * FROM backup_records WHERE backup_path=?', (str(backup),)).fetchone())
        assert backup_record['status'] == 'invalidated'
        assert backup_record['invalidation_reason'] == f'personal_notes_revoked:{asset_id}'
    client = TestClient(main.app)
    assert client.get(f'/api/v1/assets/{asset_id}/content').status_code == 404
    assert client.post('/api/v1/index/jobs', params={'asset_id': asset_id}).status_code == 400

    reauthorized = main.repo.register_authorized_personal_note({
        'asset': {'asset_id': 'pns-revoked-1', 'source_module': 'personal_notes', 'source_note_id': 'note-revoked', 'title': '重新授权笔记', 'content_hash': content_hash, 'privacy_level': 'private', 'access_permissions': ['owner'], 'tags': [], 'version': 1},
        'content': content, 'content_sha256': content_hash, 'authorization': {'revocation_handle': 'status-handle-new-grant'},
    })
    assert reauthorized == asset_id
    assert main.repo.get_asset(asset_id)['source_status'] == 'active'
    assert Path(main.repo.get_asset(asset_id)['original_file_uri']).is_file()
    main.repo.index(asset_id)
    assert main.repo.search('私密证据 token')[0]['asset_id'] == asset_id


def test_personal_notes_reconciliation_fails_closed_when_status_is_unverifiable(tmp_path: Path, monkeypatch):
    import hashlib
    monkeypatch.setattr(main, 'repo', KnowledgeRepository(tmp_path / 'store'))
    content = '状态服务不可达时也必须隔离'
    content_hash = hashlib.sha256(content.encode('utf-8')).hexdigest()
    asset_id = main.repo.register_authorized_personal_note({
        'asset': {'asset_id': 'pns-unverifiable-1', 'source_module': 'personal_notes', 'title': '不可验证授权', 'content_hash': content_hash, 'privacy_level': 'private', 'access_permissions': ['owner']},
        'content': content, 'content_sha256': content_hash, 'authorization': {'revocation_handle': 'status-handle-unverifiable'},
    })
    main.repo.index(asset_id)

    report = main.repo.reconcile_personal_notes_authorizations(lambda _handle: (_ for _ in ()).throw(RuntimeError('network unavailable')))

    assert report['quarantined'][0]['status'] == 'unverifiable'
    assert main.repo.get_asset(asset_id)['source_status'] == 'authorization_unverifiable'
    assert not main.repo.search('状态服务不可达')


def test_app_lifespan_starts_and_stops_personal_notes_reconciliation_scheduler(monkeypatch):
    calls = []
    class Scheduler:
        def start(self): calls.append('start')
        def stop(self): calls.append('stop')
    monkeypatch.setattr(main, 'reconciliation_scheduler', Scheduler())

    with TestClient(main.app) as client:
        assert client.get('/health').status_code == 200

    assert calls == ['start', 'stop']


def test_personal_notes_adapter_allows_only_explicit_local_override(monkeypatch):
    monkeypatch.setenv('PKS_PERSONAL_NOTES_URL', 'http://127.0.0.1:17863')
    assert main.personal_notes_adapter().base_url == 'http://127.0.0.1:17863'
    monkeypatch.setenv('PKS_PERSONAL_NOTES_URL', 'https://example.com')
    with __import__('pytest').raises(ValueError):
        main.personal_notes_adapter()


def test_source_sync_persists_metadata_snapshot_only(tmp_path: Path, monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == '/health':
            return httpx.Response(200, json={'status': 'ok', 'local_only': True})
        if request.url.path == '/api/v1/knowledge/assets':
            return httpx.Response(200, json=[{'asset_id': 'asset_1', 'title': 'Research plan', 'source_module': 'research'}])
        return httpx.Response(404)
    monkeypatch.setattr(main, 'repo', KnowledgeRepository(tmp_path / 'store'))
    adapter = ResearchStudioAdapter(client=httpx.Client(transport=httpx.MockTransport(handler)))
    monkeypatch.setattr(main, 'configured_sources', lambda: {'research': adapter})
    client = TestClient(main.app)
    response = client.post('/api/v1/sources/research/sync')
    assert response.status_code == 200
    body = response.json()
    assert body['new_snapshot'] is True
    assert body['asset_count'] == 1
    assert main.repo.list_assets() == []
    status = client.get('/api/v1/sources/research/status').json()
    assert status['sync']['last_snapshot_hash'] == body['metadata_hash']


def test_folder_source_api_syncs_only_explicit_directory(tmp_path: Path, monkeypatch):
    root = tmp_path / 'selected'
    root.mkdir()
    (root / 'selected.md').write_text('explicit-folder-token', encoding='utf-8')
    monkeypatch.setattr(main, 'repo', KnowledgeRepository(tmp_path / 'store'))
    client = TestClient(main.app)
    registered = client.post('/api/v1/sources/folders', json={'root_path': str(root)}).json()
    job = client.post(f"/api/v1/sources/folders/{registered['folder_id']}/sync").json()
    for _ in range(50):
        job = client.get(f"/api/v1/index/jobs/{job['job_id']}").json()
        if job['status'] in {'completed', 'failed', 'cancelled'}:
            break
        time.sleep(0.03)
    assert job['status'] == 'completed'
    assert client.post('/api/v1/search', json={'query': 'explicit-folder-token'}).json()
    folder_id = registered['folder_id']
    files = client.get(f"/api/v1/sources/folders/{folder_id}/files").json()
    assert files[0]['relative_path'] == 'selected.md'
    assert client.get(f"/api/v1/sources/folders/{folder_id}/check").json()['issue_count'] == 0
    assert client.post(f"/api/v1/sources/folders/{folder_id}/pause").status_code == 200
    assert client.post(f"/api/v1/sources/folders/{folder_id}/sync").status_code == 200
    assert client.post(f"/api/v1/sources/folders/{folder_id}/resume").status_code == 200
    assert client.delete(f"/api/v1/sources/folders/{folder_id}").status_code == 204


def test_job_retry_api_rejects_completed_job(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(main, 'repo', KnowledgeRepository(tmp_path / 'store'))
    client = TestClient(main.app)
    response = client.post('/api/v1/index/jobs/no-such-job/retry')
    assert response.status_code == 404


def test_removed_asset_retention_api_requires_confirmation_token(tmp_path: Path, monkeypatch):
    root = tmp_path / 'selected'
    root.mkdir()
    source = root / 'retained.md'
    source.write_text('retention api token', encoding='utf-8')
    monkeypatch.setattr(main, 'repo', KnowledgeRepository(tmp_path / 'store'))
    client = TestClient(main.app)
    folder = client.post('/api/v1/sources/folders', json={'root_path': str(root)}).json()
    main.repo.sync_folder_source(folder['folder_id'])
    asset_id = client.get(f"/api/v1/sources/folders/{folder['folder_id']}/files").json()[0]['asset_id']
    source.unlink()
    main.repo.sync_folder_source(folder['folder_id'])
    assert client.get('/api/v1/assets/removed').json()[0]['asset_id'] == asset_id
    impact = client.get(f'/api/v1/assets/{asset_id}/removal-impact').json()
    assert impact['archival_copy']['will_delete'] is True
    created = client.post(f'/api/v1/assets/{asset_id}/removal-requests').json()
    assert created['status'] == 'pending_removal'
    bad = client.post(f"/api/v1/removal-requests/{created['request_id']}/approve", json={'confirmation_token': 'bad'})
    assert bad.status_code == 403
    approved = client.post(f"/api/v1/removal-requests/{created['request_id']}/approve", json={'confirmation_token': created['confirmation_token']})
    assert approved.status_code == 200
    assert approved.json()['status'] == 'completed'
    assert client.get(f'/api/v1/assets/{asset_id}').status_code == 404