import httpx
import base64

from app.adapters.memos import MemosAdapter


def test_memos_adapter_uses_bearer_pagination_and_update_mask(tmp_path):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        assert request.headers["Authorization"] == "Bearer token"
        if request.url.path == "/api/memos" and request.method == "GET":
            if request.url.params.get("pageToken"):
                return httpx.Response(200, json={"memos": [{"name": "memos/2", "content": "# 第二条", "createTime": "2026-01-02T00:00:00Z"}]})
            return httpx.Response(200, json={"memos": [{"name": "memos/1", "content": "# 第一条 #中文", "createTime": "2026-01-01T00:00:00Z"}], "nextPageToken": "next"})
        if request.url.path == "/api/memos/1" and request.method == "PATCH":
            assert request.url.params["updateMask"] == "content,visibility"
            return httpx.Response(200, json={"name": "memos/1", "content": request.json().decode() if False else "更新"})
        if request.url.path == "/api/attachments" and request.method == "POST":
            payload = __import__("json").loads(request.content)
            assert payload["filename"] == "test.txt"
            assert payload["memo"] == "memos/1"
            assert base64.b64decode(payload["content"]) == b"test attachment"
            return httpx.Response(200, json={"name": "attachments/a1", "filename": "test.txt", "memo": "memos/1"})
        return httpx.Response(404)

    client = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://memos")
    adapter = MemosAdapter("http://memos", "token", client=client)
    notes = adapter.list_notes()
    assert [item.source_note_id for item in notes] == ["1", "2"]
    assert notes[0].tags == ["中文"]
    assert adapter.update_note("1", "更新").content == "更新"
    assert adapter.create_attachment("1", "test.txt", b"test attachment")["name"] == "attachments/a1"
    assert len(calls) == 4