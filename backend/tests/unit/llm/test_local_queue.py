import asyncio
import pytest
from app.llm.local_queue import LocalInferenceQueue


@pytest.mark.asyncio
async def test_voice_then_interactive_then_background_without_preempting_active():
    queue = LocalInferenceQueue()
    order = []
    async def work(name, priority):
        async with queue.slot(priority):
            order.append(name)
            await asyncio.sleep(0)
    async with queue.slot():
        jobs = [asyncio.create_task(work(name, priority)) for name, priority in [('background',20),('chat',10),('voice',0)]]
        await asyncio.sleep(0)
        assert order == []
    await asyncio.gather(*jobs)
    assert order == ['voice','chat','background']
    assert not queue.active and not queue.pending


@pytest.mark.asyncio
async def test_cancel_and_timeout_leave_no_stuck_slot():
    queue = LocalInferenceQueue()
    async def wait(timeout=1):
        async with queue.slot(timeout=timeout):
            pass
    async with queue.slot():
        job = asyncio.create_task(wait())
        await asyncio.sleep(0)
        job.cancel()
        with pytest.raises(asyncio.CancelledError): await job
        with pytest.raises(TimeoutError): await wait(.01)
        assert queue.pending == []
    await wait()
    assert not queue.active


@pytest.mark.asyncio
async def test_capacity_is_bounded_and_failed_worker_releases_slot():
    queue = LocalInferenceQueue(capacity=1)
    async def work():
        async with queue.slot(): pass
    async with queue.slot():
        job = asyncio.create_task(work())
        await asyncio.sleep(0)
        with pytest.raises(RuntimeError): await work()
    await job
    with pytest.raises(ValueError):
        async with queue.slot(): raise ValueError('failed inference')
    await work()


@pytest.mark.asyncio
async def test_voice_cancels_only_registered_generation_and_waits_for_cleanup():
    queue=LocalInferenceQueue()
    generating=asyncio.Event()
    cleaned=asyncio.Event()
    async def text_worker():
        generating.set()
        try:
            await asyncio.Event().wait()
        finally:
            cleaned.set()
    async def text_request():
        worker=None
        async with queue.slot(preempt=lambda:worker.cancel()):
            worker=asyncio.create_task(text_worker())
            with pytest.raises(asyncio.CancelledError):
                await worker
    request=asyncio.create_task(text_request())
    await generating.wait()
    async with queue.slot(priority=0,timeout=.1):
        assert cleaned.is_set()
    await request
    assert not queue.active
