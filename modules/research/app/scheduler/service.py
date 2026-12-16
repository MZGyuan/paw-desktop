from __future__ import annotations

from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.background import BackgroundScheduler

from ..config import Settings, settings
from ..storage import Repository, now
from ..workflows import ResearchWorkflow


class SchedulerService:
    """Small local scheduler; database remains the source of schedule truth."""
    def __init__(self, repo: Repository, workflow: ResearchWorkflow, config: Settings = settings):
        self.repo, self.workflow, self.config = repo, workflow, config
        self.engine = BackgroundScheduler(timezone="UTC")
        self.started = False

    @staticmethod
    def _parse(value: str | None) -> datetime:
        if not value:return datetime.now(timezone.utc)
        return datetime.fromisoformat(value).astimezone(timezone.utc)

    @staticmethod
    def next_time(frequency: str, interval_minutes: int | None, base: datetime | None = None) -> str | None:
        base = base or datetime.now(timezone.utc)
        if frequency == "manual": return None
        if frequency == "once": return base.isoformat()
        if frequency == "daily": return (base + timedelta(days=1)).isoformat()
        if frequency == "weekly": return (base + timedelta(days=7)).isoformat()
        if frequency == "monthly": return (base + timedelta(days=30)).isoformat()
        if frequency == "custom":
            if not interval_minutes or interval_minutes < 1: raise ValueError("custom schedule requires interval_minutes >= 1")
            return (base + timedelta(minutes=interval_minutes)).isoformat()
        raise ValueError("invalid frequency")

    def create(self, topic_id: str, frequency: str, interval_minutes: int | None = None) -> dict:
        return self.repo.create_schedule(topic_id, frequency, interval_minutes, self.next_time(frequency, interval_minutes))

    def update(self, schedule_id: str, *, frequency=None, interval_minutes=None, enabled=None) -> dict | None:
        current=self.repo.get_schedule(schedule_id)
        if not current:return None
        chosen_frequency=frequency if frequency is not None else current['frequency']
        chosen_interval=interval_minutes if interval_minutes is not None else current['interval_minutes']
        chosen_enabled=enabled if enabled is not None else bool(current['enabled'])
        # Re-enabling or changing timing starts from now rather than replaying an unbounded backlog.
        next_run=self.next_time(chosen_frequency,chosen_interval) if chosen_enabled and (enabled is True or frequency is not None or interval_minutes is not None or not current['next_run_at']) else current['next_run_at']
        return self.repo.update_schedule(schedule_id,frequency=chosen_frequency,interval_minutes=chosen_interval,enabled=chosen_enabled,next_run_at=next_run)

    def dispatch_due(self, current_time: datetime | None = None) -> list[dict]:
        current_time=(current_time or datetime.now(timezone.utc)).astimezone(timezone.utc)
        actions=[]
        for schedule in self.repo.due_schedules(current_time.isoformat()):
            run=self.workflow.start(schedule['topic_id'],mode='incremental',prevent_overlap=True)
            if run:
                if schedule['frequency'] == 'once':
                    self.repo.update_schedule(schedule['id'],enabled=False,last_run_at=current_time.isoformat(),next_run_at=None)
                else:
                    self.repo.update_schedule(schedule['id'],last_run_at=current_time.isoformat(),next_run_at=self.next_time(schedule['frequency'],schedule['interval_minutes'],current_time))
                self.repo.event('research.schedule.dispatched',schedule['id'],{'schedule_id':schedule['id'],'run_id':run['id']})
                actions.append({'schedule_id':schedule['id'],'action':'started','run_id':run['id']})
            else:
                # Advance the clock even when overlapping work exists: no repeated catch-up storm.
                next_run=None if schedule['frequency']=='once' else self.next_time(schedule['frequency'],schedule['interval_minutes'],current_time)
                if schedule['frequency'] == 'once':
                    self.repo.update_schedule(schedule['id'],enabled=False,next_run_at=None)
                else:
                    self.repo.update_schedule(schedule['id'],next_run_at=next_run)
                self.repo.event('research.schedule.skipped',schedule['id'],{'schedule_id':schedule['id'],'reason':'topic_run_active'})
                actions.append({'schedule_id':schedule['id'],'action':'skipped','reason':'topic_run_active'})
        return actions

    def start(self) -> None:
        if self.started:return
        self.engine.add_job(self.dispatch_due,'interval',seconds=max(5,self.config.scheduler_poll_seconds),id='research-schedule-dispatch',replace_existing=True,coalesce=True,max_instances=1)
        self.engine.start(); self.started=True

    def stop(self) -> None:
        if self.started:self.engine.shutdown(wait=False); self.started=False

    def status(self) -> dict:
        return {'enabled':self.config.scheduler_enabled,'running':self.started,'poll_seconds':self.config.scheduler_poll_seconds,'missed_run_policy':'at_most_one_dispatch_per_due_schedule_check'}