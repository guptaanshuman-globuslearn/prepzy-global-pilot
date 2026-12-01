"""Killable SymPy work for worker threads, without paying a process start-up per comparison.

A signal timer cannot interrupt a non-main thread, and the production worker runs checks in a
thread pool, so SymPy work that might stall is done in a child process the parent can kill.
Starting a fresh `spawn` child for every comparison cost ~0.7 s each (Python start-up plus the
SymPy import), i.e. seconds per check and constant process churn under load.

A small pool of warm children now serves every thread: each imports SymPy once and handles one
request at a time. A request that misses its deadline gets its child killed (a new one is
started when needed), so the protection is unchanged. Any failure is reported as `IsolationError`
and the caller falls back to "undecided" - never a verdict.
"""

from __future__ import annotations

import multiprocessing
import os
import threading
from typing import Any

# Python start-up and the SymPy import, on a loaded container. Not part of a request deadline.
STARTUP_TIMEOUT_SECONDS = 30.0


class IsolationError(Exception):
    """The child timed out, died or could not start. The caller treats this as undecided."""


class _TaskFailed(IsolationError):
    """The computation raised inside a healthy child: report it, keep the child warm."""


def _run_task(task: str, args: tuple) -> Any:
    if task == "compare":
        from engine.pipeline.verifier import _compare_core

        status, error_type, detail = _compare_core(*args)
        return status.value, error_type.value if error_type else None, detail
    if task == "goal":
        from engine.domain.models import Step
        from engine.pipeline.goal import track

        steps_data, question_text = args
        report = track([Step.model_validate(s) for s in steps_data], question_text)
        return [v.model_dump(mode="json") for v in report.verdicts]
    if task == "sleep":  # health check and tests: a computation that overruns its deadline
        import time

        time.sleep(float(args[0]))
        return "slept"
    raise ValueError(f"unknown isolated task {task!r}")


def _child_main(conn: Any) -> None:  # pragma: no cover - runs in the child process
    """Serve requests until the parent closes the pipe. Errors are returned, never raised."""
    import engine.pipeline.goal  # noqa: F401 - warm the imports before reporting ready
    import engine.pipeline.verifier  # noqa: F401

    conn.send(("ready", None))
    while True:
        try:
            task, args = conn.recv()
        except (EOFError, OSError):
            return
        try:
            conn.send(("ok", _run_task(task, args)))
        except BaseException as exc:  # child boundary: report, keep serving
            conn.send(("error", f"{type(exc).__name__}: {exc}"[:300]))


class _Worker:
    def __init__(self) -> None:
        context = multiprocessing.get_context("spawn")
        self._conn, child_conn = context.Pipe(duplex=True)
        self._process = context.Process(target=_child_main, args=(child_conn,), daemon=True)
        self._process.start()
        child_conn.close()
        if not self._conn.poll(STARTUP_TIMEOUT_SECONDS):
            self.kill()
            raise IsolationError("isolated checker did not start in time")
        kind, _ = self._conn.recv()
        if kind != "ready":
            self.kill()
            raise IsolationError("isolated checker failed to start")

    def call(self, task: str, args: tuple, timeout: float) -> Any:
        self._conn.send((task, args))
        if not self._conn.poll(timeout):
            raise TimeoutError
        kind, value = self._conn.recv()
        if kind != "ok":
            raise _TaskFailed(str(value))
        return value

    @property
    def alive(self) -> bool:
        return self._process.is_alive()

    def kill(self) -> None:
        try:
            self._conn.close()
        finally:
            if self._process.is_alive():
                self._process.terminate()
                self._process.join(timeout=1.0)
                if self._process.is_alive():
                    self._process.kill()
                    self._process.join(timeout=1.0)


# Warm children are shared by all threads: a check that splits a script into questions runs them
# on short-lived threads, so per-thread children would be re-spawned on every check. A child
# serves one request at a time; it is borrowed for a call and returned when it succeeds.
# Each warm child holds ~65 MB (Python + SymPy). Default 4 matches WORKER_MAX_JOBS' default.
MAX_IDLE_WORKERS = max(0, min(16, int(os.environ.get("ISOLATION_IDLE_WORKERS", "4") or 4)))
_idle: list[_Worker] = []
_idle_lock = threading.Lock()


def _borrow() -> _Worker:
    with _idle_lock:
        while _idle:
            worker = _idle.pop()
            if worker.alive:
                return worker
            worker.kill()
    return _Worker()


def _give_back(worker: _Worker) -> None:
    with _idle_lock:
        if len(_idle) < MAX_IDLE_WORKERS:
            _idle.append(worker)
            return
    worker.kill()


def run_isolated(task: str, args: tuple, timeout: float) -> Any:
    """Run `task` in a warm child process within `timeout` seconds, or raise IsolationError.

    A timeout or a broken child discards that child; later calls use another or start a new one.
    """
    worker: _Worker | None = None
    try:
        worker = _borrow()
        result = worker.call(task, args, timeout)
    except _TaskFailed:
        if worker is not None:
            _give_back(worker)  # the computation failed; the child is healthy
        raise
    except IsolationError:
        if worker is not None:
            worker.kill()
        raise
    except TimeoutError as exc:
        if worker is not None:
            worker.kill()
        raise IsolationError("isolated check exceeded its time budget") from exc
    except (OSError, EOFError, RuntimeError, ValueError) as exc:
        if worker is not None:
            worker.kill()
        raise IsolationError(f"isolated checker unavailable: {exc}") from exc
    _give_back(worker)
    return result


def idle_workers() -> int:
    """How many warm children are waiting (health checks and tests)."""
    with _idle_lock:
        return len(_idle)
