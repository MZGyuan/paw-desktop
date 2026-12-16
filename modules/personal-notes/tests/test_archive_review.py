from datetime import datetime, timedelta, timezone

from app.contracts import NoteRecord
from app.services.archive import ArchiveService
from app.services.review import DeterministicReviewService


def note(content: str, identifier: str = "abc") -> NoteRecord:
    now = datetime.now(timezone.utc)
    return NoteRecord(source_note_id=identifier, content=content, create_time=now, update_time=now, tags=["工作", "idea"])


def test_incremental_archive_preserves_revisions_and_no_duplicate(tmp_path):
    archive = ArchiveService(tmp_path)
    first = archive.archive([note("# 工作\n初始记录", "n1")])
    assert len(first) == 2
    assert archive.archive([note("# 工作\n初始记录", "n1")]) == []
    changed = archive.archive([note("# 工作\n修订后的记录", "n1")])
    assert len(changed) == 2
    assert (archive.notes_dir / "n1.v1.md").exists()
    assert (archive.notes_dir / "n1.v2.md").exists()
    assert archive.integrity_check()["ok"] is True


def test_review_is_deterministic_and_cites_sources():
    now = datetime.now(timezone.utc)
    report = DeterministicReviewService().generate([note("这是一个想法。待办：验证 API？决定继续。", "cn-1")], now - timedelta(days=7), now)
    assert report.mode == "deterministic"
    assert report.source_note_ids == ["cn-1"]
    assert report.sections["unresolved_questions"][0]["source_note_id"] == "cn-1"
    assert report.sections["new_ideas"][0]["source_note_id"] == "cn-1"