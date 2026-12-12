"""Background analysis jobs for the local web service."""

from __future__ import annotations

import threading
import uuid
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass
from typing import Callable


@dataclass
class Job:
    id: str
    status: str
    result: dict[str, object] | None = None
    error: str | None = None
    cancel_requested: bool = False
    future: Future[object] | None = None


class JobManager:
    def __init__(self, worker: Callable[[Job], dict[str, object]], max_workers: int = 2) -> None:
        self._worker = worker
        self._executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="corpus-scan")
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()

    def start(self, configure: Callable[[Job], None] | None = None) -> Job:
        job = Job(uuid.uuid4().hex, "queued")
        with self._lock:
            self._jobs[job.id] = job
            if configure:
                configure(job)
        job.future = self._executor.submit(self._run, job)
        return job

    def _run(self, job: Job) -> None:
        with self._lock:
            if job.cancel_requested:
                job.status = "cancelled"
                return
            job.status = "running"
        try:
            result = self._worker(job)
            with self._lock:
                if job.cancel_requested:
                    job.status = "cancelled"
                else:
                    job.result = result
                    job.status = "completed"
        except Exception as exc:
            with self._lock:
                job.error = str(exc)
                job.status = "cancelled" if job.cancel_requested else "failed"

    def get(self, job_id: str) -> Job | None:
        with self._lock:
            return self._jobs.get(job_id)

    def cancel(self, job_id: str) -> Job | None:
        with self._lock:
            job = self._jobs.get(job_id)
            if job and job.status in {"queued", "running"}:
                job.cancel_requested = True
                if job.status == "queued" and job.future and job.future.cancel():
                    job.status = "cancelled"
            return job
