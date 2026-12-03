"""Bounded model admission; voice may interrupt an isolated text-generation task."""
import asyncio
from contextlib import asynccontextmanager
from contextvars import ContextVar
import heapq
import itertools
from weakref import WeakKeyDictionary

inference_priority = ContextVar("inference_priority", default=10)


class LocalInferenceInterrupted(Exception):
    """Only generation was interrupted; never retry or undo tool effects."""


class LocalInferenceQueue:
    def __init__(self, capacity=16):
        self.condition = asyncio.Condition()
        self.pending = []
        self.sequence = itertools.count()
        self.active = False
        self.active_priority = None
        self.capacity = capacity
        self.preempt = None

    @asynccontextmanager
    async def slot(self, priority=None, timeout=30, preempt=None):
        ticket = (inference_priority.get() if priority is None else priority, next(self.sequence))
        acquired = False
        try:
            async with asyncio.timeout(timeout):
                async with self.condition:
                    if len(self.pending) >= self.capacity:
                        raise RuntimeError("คิวโมเดลในเครื่องเต็ม กรุณารอหรือยกเลิกงานเดิม")
                    heapq.heappush(self.pending, ticket)
                    # ASR uses priority 0. It may cancel only a generation that
                    # explicitly registered a preemption callback; tool work and
                    # the parent request are never cancelled or replayed.
                    if (
                        self.active
                        and self.active_priority is not None
                        and ticket[0] < self.active_priority
                        and self.preempt is not None
                    ):
                        interrupt = self.preempt
                        self.preempt = None
                        interrupt()
                    await self.condition.wait_for(lambda: not self.active and self.pending[0] == ticket)
                    heapq.heappop(self.pending)
                    self.active = acquired = True
                    self.active_priority = ticket[0]
                    self.preempt = preempt
            yield
        finally:
            async with self.condition:
                if acquired:
                    self.active = False
                    self.active_priority = None
                    self.preempt = None
                elif ticket in self.pending:
                    self.pending.remove(ticket)
                    heapq.heapify(self.pending)
                self.condition.notify_all()


_queues = WeakKeyDictionary()


def local_inference_queue():
    loop = asyncio.get_running_loop()
    if loop not in _queues:
        _queues[loop] = LocalInferenceQueue()
    return _queues[loop]
