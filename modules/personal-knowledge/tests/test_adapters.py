import httpx
import pytest
from app.adapters import BlogStudioAdapter, PersonalNotesAuthorizedAdapter


def test_blog_metadata_adapter_is_read_only_and_incremental():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == '/health':
            return httpx.Response(200, json={'status': 'ok'})
        if request.url.path == '/api/v1/knowledge/assets':
            return httpx.Response(200, json=[{
                'asset_id': 'blog-1', 'title': '原始文章', 'source_type': 'original_manuscript',
                'updated_at': '2026-12-14T10:00:00+00:00', 'privacy_level': 'private', 'version': '2'
            }])
        return httpx.Response(404)
    adapter = BlogStudioAdapter(client=httpx.Client(transport=httpx.MockTransport(handler)))
    assert adapter.health_check()['status'] == 'available'
    asset = adapter.get_asset_metadata('blog-1')
    assert asset['source_module'] == 'blog'
    assert asset['provenance']['content_access'] == 'not_requested'
    assert not adapter.list_changed_assets('2026-12-15T00:00:00+00:00')
    with pytest.raises(PermissionError):
        adapter.get_asset_content('blog-1')


def test_adapter_rejects_non_local_endpoint():
    with pytest.raises(ValueError):
        BlogStudioAdapter('https://example.com')


def test_research_minimal_live_contract_does_not_invent_update_cursor():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == '/api/v1/knowledge/assets':
            return httpx.Response(200, json=[{
                'asset_id': 'asset_doc_1', 'document_id': 'doc_1', 'schema_version': '1.0',
                'title': 'Research plan (deterministic)', 'source_module': 'research'
            }])
        return httpx.Response(404)
    adapter = BlogStudioAdapter('http://127.0.0.1:7861', client=httpx.Client(transport=httpx.MockTransport(handler)))
    asset = adapter.list_assets()[0]
    assert asset['updated_at'] is None
    assert adapter.get_sync_cursor() is None
    assert adapter.list_changed_assets('2026-12-14T00:00:00+00:00') == []


def test_personal_notes_authorized_adapter_uses_bearer_grant_without_query_secret():
    observed = {}
    def handler(request: httpx.Request) -> httpx.Response:
        observed['url'] = str(request.url)
        observed['authorization'] = request.headers.get('Authorization')
        return httpx.Response(200, json={'asset': {'asset_id': 'pns-1', 'source_module': 'personal_notes', 'content_hash': 'hash'}, 'content': '正文', 'content_sha256': 'hash', 'authorization': {'revocation_handle': 'status-only-handle'}})
    adapter = PersonalNotesAuthorizedAdapter(client=httpx.Client(transport=httpx.MockTransport(handler)))
    payload = adapter.fetch_authorized_asset('pns-1', 'one-time-grant')

    assert payload['asset']['asset_id'] == 'pns-1'
    assert observed['authorization'] == 'Bearer one-time-grant'
    assert 'grant_id=' not in observed['url']
    assert 'consumer_module=knowledge' in observed['url']


def test_personal_notes_revocation_status_uses_header_and_returns_only_known_status():
    observed = {}
    def handler(request: httpx.Request) -> httpx.Response:
        observed['url'] = str(request.url)
        observed['handle'] = request.headers.get('X-Personal-Notes-Revocation-Handle')
        return httpx.Response(200, json={'status': 'revoked'})
    adapter = PersonalNotesAuthorizedAdapter(client=httpx.Client(transport=httpx.MockTransport(handler)))

    assert adapter.revocation_status('status-only-handle') == 'revoked'
    assert observed['handle'] == 'status-only-handle'
    assert 'status-only-handle' not in observed['url']