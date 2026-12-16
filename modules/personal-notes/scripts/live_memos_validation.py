"""Local, opt-in smoke validation against the configured Memos instance.

Creates exactly one PRIVATE note tagged #paw-integration-test, updates it once,
and archives only that note. It never enumerates or exports the user's other notes.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.adapters.memos import MemosAdapter
from app.services.archive import ArchiveService
from app.services.review import DeterministicReviewService
from app.settings import Settings


def main() -> None:
    settings = Settings.from_env()
    adapter = MemosAdapter(
        settings.memos_base_url,
        settings.memos_access_token,
        settings.memos_expected_version,
    )
    health = adapter.health_check()
    if not health.get("reachable") or not health.get("compatible"):
        raise RuntimeError(f"Memos is unavailable or incompatible: {health}")

    initial_content = """# PAW 集成测试笔记

创建时间：2026-12-14。

这是一条由 Personal Notes Studio 创建的中文 Markdown 集成测试记录。

- [x] 验证 Memos REST API
- [ ] 验证归档流程

```python
print(\"本地优先\")
```

#paw-integration-test #个人知识
"""
    created = adapter.create_note(initial_content, visibility="PRIVATE")
    first_read = adapter.get_note(created.source_note_id)
    if first_read.content != initial_content:
        raise AssertionError("Created note content did not round-trip through Memos API.")

    archive = ArchiveService(settings.data_dir / "live_test_archive")
    first_files = archive.archive([first_read])

    revised_content = initial_content + "\n修订：已完成真实单向归档验证。\n"
    revised = adapter.update_note(created.source_note_id, revised_content, visibility="PRIVATE")
    second_read = adapter.get_note(revised.source_note_id)
    if second_read.content != revised_content:
        raise AssertionError("Updated note content did not round-trip through Memos API.")
    attachment = adapter.create_attachment(
        created.source_note_id,
        "paw-integration-test.txt",
        b"Personal Notes Studio attachment integration test. No private user content.",
    )
    attachments = adapter.list_attachments(created.source_note_id)
    if attachment["name"] not in {item.get("name") for item in attachments}:
        raise AssertionError("Created attachment was not listed on the test memo.")
    second_files = archive.archive([second_read])
    integrity = archive.integrity_check()

    now = datetime.now(timezone.utc)
    review = DeterministicReviewService().generate([second_read], now - timedelta(days=7), now)
    if review.source_note_ids != [created.source_note_id]:
        raise AssertionError("Review did not retain the source note citation.")

    print(f"LIVE_NOTE_ID={created.source_note_id}")
    print(f"LIVE_VERSION={health.get('version')}")
    print("LIVE_CREATE_READ=PASS")
    print(f"LIVE_ARCHIVE_FIRST_FILES={len(first_files)}")
    print(f"LIVE_ARCHIVE_REVISION_FILES={len(second_files)}")
    print(f"LIVE_ARCHIVE_INTEGRITY={integrity['ok']}")
    print(f"LIVE_ATTACHMENT_NAME={attachment['name']}")
    print(f"LIVE_ATTACHMENT_LISTED={len(attachments)}")
    print(f"LIVE_REVIEW_SOURCE_COUNT={len(review.source_note_ids)}")
    print("LIVE_TEST_NOTE_REMAINS_PRIVATE=true")


if __name__ == "__main__":
    main()