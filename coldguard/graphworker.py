"""The single graph writer: one thread owns the Relate connection, everyone else submits work.

Relate connections are thread-affine (DB-API threadsafety = 1; checked Day 3), and a store has one writer.
The gateway serves requests on many threads, so every graph read or write goes through this queue. That also
serialises decisions, so two proposals can never be judged against each other's half-written state.
"""

from __future__ import annotations

import queue
import threading
from concurrent.futures import Future
from concurrent.futures import TimeoutError as FutureTimeout
from typing import Any, Callable


class GraphUnavailable(RuntimeError):
    pass


class GraphTimeout(GraphUnavailable):
    pass


class GraphWorker:
    def __init__(self, open_conn: Callable[[], Any]):
        self._q: queue.Queue = queue.Queue()
        ready: Future = Future()
        self._thread = threading.Thread(target=self._run, args=(open_conn, ready), daemon=True,
                                        name="coldguard-graph")
        self._thread.start()
        ready.result()          # re-raises if the store could not be opened

    def _run(self, open_conn, ready: Future) -> None:
        try:
            conn = open_conn()
        except BaseException as e:
            ready.set_exception(e)
            return
        ready.set_result(True)
        while True:
            item = self._q.get()
            if item is None:
                break
            fn, args, kwargs, fut = item
            if not fut.set_running_or_notify_cancel():
                continue
            try:
                fut.set_result(fn(conn, *args, **kwargs))
            except BaseException as e:
                try:
                    conn.rollback()
                except Exception:
                    pass
                fut.set_exception(e)
        conn.close()

    @property
    def alive(self) -> bool:
        return self._thread.is_alive()

    def call(self, fn: Callable, *args, timeout: float | None = None, **kwargs):
        """Run fn(conn, *args, **kwargs) on the graph thread and return its result.
        With `timeout`, raise GraphTimeout if it hasn't finished in time (the work may still complete later)."""
        if not self.alive:
            raise GraphUnavailable("the graph thread is not running")
        fut: Future = Future()
        self._q.put((fn, args, kwargs, fut))
        try:
            return fut.result(timeout)
        except FutureTimeout:
            fut.cancel()
            raise GraphTimeout(f"the graph did not answer within {timeout:g} s") from None

    def close(self) -> None:
        self._q.put(None)
        self._thread.join(timeout=10)
