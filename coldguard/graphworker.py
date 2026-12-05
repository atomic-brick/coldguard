"""The single graph writer: one thread owns the Relate connection, everyone else submits work.

Relate connections are thread-affine (DB-API threadsafety = 1; checked Day 3), and a store has one writer.
The gateway serves requests on many threads, so every graph read or write goes through this queue. That also
serialises decisions, so two proposals can never be judged against each other's half-written state.
"""

from __future__ import annotations

import queue
import threading
from concurrent.futures import Future
from typing import Any, Callable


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

    def call(self, fn: Callable, *args, **kwargs):
        """Run fn(conn, *args, **kwargs) on the graph thread and return its result."""
        fut: Future = Future()
        self._q.put((fn, args, kwargs, fut))
        return fut.result()

    def close(self) -> None:
        self._q.put(None)
        self._thread.join(timeout=10)
