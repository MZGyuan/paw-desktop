from __future__ import annotations

import re
import uuid
from collections import Counter
from datetime import datetime, timezone

from app.contracts import NoteRecord, ReviewReport


class DeterministicReviewService:
    """No-LLM review: reproducible counts and source citations, never invented interpretation."""

    def generate(self, notes: list[NoteRecord], start: datetime, end: datetime) -> ReviewReport:
        terms = Counter()
        questions, decisions, tasks, ideas = [], [], [], []
        for note in notes:
            terms.update(tag.lower() for tag in note.tags)
            citation = {"source_note_id": note.source_note_id, "excerpt": note.content.strip()[:240]}
            if "?" in note.content or "？" in note.content:
                questions.append(citation)
            if re.search(r"\bdecision\b|决定|决策", note.content, re.I):
                decisions.append(citation)
            if re.search(r"\b(todo|task)\b|待办|任务", note.content, re.I):
                tasks.append(citation)
            if re.search(r"\bidea\b|想法|灵感", note.content, re.I):
                ideas.append(citation)
        return ReviewReport(
            report_id=f"review-{uuid.uuid4().hex}", start_at=start, end_at=end, generated_at=datetime.now(timezone.utc),
            source_note_ids=[note.source_note_id for note in notes],
            statistics={"note_count": len(notes), "tag_counts": dict(terms.most_common()), "character_count": sum(len(note.content) for note in notes)},
            sections={"important_records": [{"source_note_id": n.source_note_id, "excerpt": n.content.strip()[:240]} for n in sorted(notes, key=lambda item: item.update_time or item.create_time or start, reverse=True)[:10]], "recurring_themes": [tag for tag, _ in terms.most_common(12)], "new_ideas": ideas, "unresolved_questions": questions, "important_decisions": decisions, "candidate_tasks": tasks, "interpretation_notice": "确定性报告仅基于标签、文本模式和来源摘录；不代表心理诊断或未经证实的意图。"},
        )