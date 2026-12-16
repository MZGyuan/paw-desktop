from __future__ import annotations

import threading
from collections.abc import Callable


class PersonalNotesReconciliationScheduler:
    """Single local worker that periodically runs fail-closed reconciliation."""

    def __init__(self, reconcile: Callable[[], object], interval_seconds: int):
        if interval_seconds < 30:
            raise ValueError("Personal Notes reconciliation interval must be at least 30 seconds")
        self._reconcile = reconcile
        self.interval_seconds = interval_seconds
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def start(self) -> bool:
        with self._lock:
            if self.running:
                return False
            self._stop.clear()
            self._thread = threading.Thread(target=self._run, name="pks-personal-notes-reconciliation", daemon=True)
            self._thread.start()
            return True

    def stop(self, timeout: float = 5.0) -> None:
        with self._lock:
            thread = self._thread
            self._stop.set()
        if thread and thread is not threading.current_thread():
            thread.join(timeout)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self._reconcile()
            except Exception:
                # Repository reconciliation is asset-level fail-closed. This
                # guard keeps a transient scheduler/programming error from
                # killing future reconciliation cycles.
                pass
            self._stop.wait(self.interval_seconds)