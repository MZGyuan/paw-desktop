import threading

import pytest

from app.revocation import PersonalNotesReconciliationScheduler


def test_scheduler_runs_immediately_is_single_instance_and_stops():
    called = threading.Event()
    calls = []
    scheduler = PersonalNotesReconciliationScheduler(lambda: (calls.append('run'), called.set()), 30)

    assert scheduler.start() is True
    assert called.wait(1)
    assert scheduler.start() is False
    scheduler.stop()

    assert calls == ['run']
    assert not scheduler.running


def test_scheduler_survives_a_transient_cycle_error():
    attempts = []
    def reconcile():
        attempts.append('run')
        if len(attempts) == 1:
            raise RuntimeError('temporary failure')
    class ControlledStop:
        def __init__(self): self.calls = 0
        def is_set(self): return self.calls >= 2
        def wait(self, _seconds):
            self.calls += 1
            return self.calls >= 2
        def set(self): self.calls = 2
        def clear(self): self.calls = 0
    scheduler = PersonalNotesReconciliationScheduler(reconcile, 30)
    scheduler._stop = ControlledStop()
    scheduler._run()

    assert attempts == ['run', 'run']


def test_scheduler_rejects_tight_polling_interval():
    with pytest.raises(ValueError):
        PersonalNotesReconciliationScheduler(lambda: None, 29)