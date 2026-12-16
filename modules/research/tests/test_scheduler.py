from __future__ import annotations
from datetime import datetime, timedelta, timezone

from app.config import Settings
from app.scheduler import SchedulerService
from app.storage import Repository
from app.workflows import ResearchWorkflow


class ImmediateWorkflow:
    def __init__(self, repo): self.repo=repo; self.calls=[]
    def start(self, topic_id, mode='initial', prevent_overlap=False):
        self.calls.append((topic_id,mode,prevent_overlap))
        return self.repo.create_run_if_idle(topic_id,mode) if prevent_overlap else self.repo.create_run(topic_id,mode)


def test_scheduler_dispatches_due_custom_schedule_and_advances(tmp_path):
    repo=Repository(tmp_path/'research.sqlite3'); topic=repo.create_topic('scheduled',None,['academic'])
    workflow=ImmediateWorkflow(repo); service=SchedulerService(repo,workflow,Settings(root_dir=tmp_path))
    schedule=service.create(topic['id'],'custom',15)
    due=datetime.now(timezone.utc)+timedelta(minutes=20)
    actions=service.dispatch_due(due)
    assert actions[0]['action']=='started'
    updated=repo.get_schedule(schedule['id'])
    assert updated['last_run_at'] is not None and updated['next_run_at'] > due.isoformat()
    assert workflow.calls[0][1:] == ('incremental',True)


def test_scheduler_skips_overlapping_topic_run_without_catchup_storm(tmp_path):
    repo=Repository(tmp_path/'research.sqlite3'); topic=repo.create_topic('overlap',None,['academic'])
    workflow=ImmediateWorkflow(repo); service=SchedulerService(repo,workflow,Settings(root_dir=tmp_path))
    schedule=service.create(topic['id'],'daily')
    repo.create_run(topic['id'],'initial')
    actions=service.dispatch_due(datetime.now(timezone.utc)+timedelta(days=2))
    assert actions[0]['action']=='skipped'
    assert repo.get_schedule(schedule['id'])['next_run_at'] is not None


def test_once_schedule_disables_after_dispatch(tmp_path):
    repo=Repository(tmp_path/'research.sqlite3'); topic=repo.create_topic('once',None,['academic'])
    service=SchedulerService(repo,ImmediateWorkflow(repo),Settings(root_dir=tmp_path))
    schedule=service.create(topic['id'],'once')
    service.dispatch_due(datetime.now(timezone.utc)+timedelta(seconds=1))
    updated=repo.get_schedule(schedule['id'])
    assert updated['enabled']==0 and updated['next_run_at'] is None