"""
InsightForge AI — Real-Time Training Event Bus
Pub/sub bridge between background ML workers and WebSocket clients.
"""
from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Any

# ─── Event Types ─────────────────────────────────────────────────────────────
EVENT_STARTED   = "training_started"
EVENT_MODEL_BEGIN = "model_begin"
EVENT_MODEL_DONE  = "model_done"
EVENT_MODEL_ERROR = "model_error"
EVENT_COMPLETE  = "training_complete"
EVENT_ERROR     = "training_error"
EVENT_PROGRESS  = "progress"


class TrainingBus:
    """
    Global singleton bus.
    - Workers call `emit(run_id, event)` (sync-safe via `emit_threadsafe`)
    - WebSocket handlers call `subscribe(run_id)` to get an async queue
    - Queues are cleaned up automatically when the connection closes
    """

    def __init__(self):
        # run_id -> list of asyncio.Queue
        self._queues: dict[str, list[asyncio.Queue]] = defaultdict(list)
        self._loops:  dict[str, asyncio.AbstractEventLoop] = {}

    # ── Subscription ────────────────────────────────────────────────────────
    def subscribe(self, run_id: str) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=512)
        self._queues[run_id].append(q)
        return q

    def unsubscribe(self, run_id: str, q: asyncio.Queue) -> None:
        try:
            self._queues[run_id].remove(q)
        except ValueError:
            pass
        if not self._queues[run_id]:
            self._queues.pop(run_id, None)
            self._loops.pop(run_id, None)

    # ── Emission (async) ─────────────────────────────────────────────────────
    async def emit(self, run_id: str, event: dict[str, Any]) -> None:
        for q in list(self._queues.get(run_id, [])):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass  # drop if slow consumer

    # ── Emission (thread-safe, from executor/thread) ─────────────────────────
    def emit_threadsafe(
        self,
        run_id: str,
        event: dict[str, Any],
        loop: asyncio.AbstractEventLoop,
    ) -> None:
        """Call this from background threads / sync code."""
        asyncio.run_coroutine_threadsafe(self.emit(run_id, event), loop)

    # ── Helpers ──────────────────────────────────────────────────────────────
    def has_subscribers(self, run_id: str) -> bool:
        return bool(self._queues.get(run_id))


# Singleton
training_bus = TrainingBus()
