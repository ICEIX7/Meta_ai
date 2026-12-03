import asyncio
from types import SimpleNamespace
import pytest
from app.streaming.tasks import TaskManager


def result(response="done", **changes):
    return SimpleNamespace(response=response, ok=True, verification={"passed": True}, error=None, actions=[], **changes)


@pytest.mark.asyncio
async def test_tasks_run_concurrently_with_independent_context_copies():
    barrier = asyncio.Event()
    observed = []
    async def run(command, request_context, **kwargs):
        observed.append(request_context)
        if len(observed) == 2:
            barrier.set()
        await asyncio.wait_for(barrier.wait(), 1)
        return result(request_context["context_task_id"])
    manager = TaskManager(run)
    context = {"context_task_id": "a", "nested": {"value": 1}}
    first = manager.submit("one", context)
    context["nested"]["value"] = 99
    second = manager.submit("two", {"context_task_id": "b"})
    await asyncio.gather(*(job["task"] for job in manager.jobs.values()))
    assert manager.jobs[first["id"]]["result"]["response"] == "a"
    assert manager.jobs[second["id"]]["result"]["response"] == "b"
    assert observed[0]["nested"]["value"] == 1


@pytest.mark.asyncio
async def test_duplicate_chat_limit_and_cancellation():
    async def run(*args, **kwargs):
        await asyncio.Event().wait()
    manager = TaskManager(run, max_active=1)
    task = manager.submit("one", {"context_task_id": "a"})
    with pytest.raises(ValueError):
        manager.submit("two", {"context_task_id": "a"})
    assert manager.cancel(task["id"])
    assert manager.list()[0]["status"] == "cancelling"
    with pytest.raises(ValueError):
        manager.submit("replacement", {"context_task_id": "b"})
    await asyncio.gather(manager.jobs[task["id"]]["task"], return_exceptions=True)
    assert manager.list()[0]["status"] == "cancelled"
    assert not manager.cancel(task["id"])


@pytest.mark.asyncio
async def test_cancelling_keeps_slot_until_runner_cleanup_finishes():
    started, cleaning, release = asyncio.Event(), asyncio.Event(), asyncio.Event()
    async def run(*args, **kwargs):
        started.set()
        try:
            await asyncio.Event().wait()
        finally:
            from app.executor.safety import check_scope
            with pytest.raises(RuntimeError, match="cancelled"):
                check_scope()
            cleaning.set()
            await release.wait()
    manager = TaskManager(run, max_active=1)
    task = manager.submit("wait", {"context_task_id": "a"})
    await started.wait()
    assert manager.cancel(task["id"])
    await cleaning.wait()
    assert manager.list()[0]["status"] == "cancelling"
    assert manager.cancel(task["id"])
    with pytest.raises(ValueError):
        manager.submit("too early", {"context_task_id": "b"})
    release.set()
    await asyncio.gather(manager.jobs[task["id"]]["task"], return_exceptions=True)
    assert manager.list()[0]["status"] == "cancelled"


@pytest.mark.asyncio
async def test_timeout_fails_and_approval_is_not_completed_work():
    async def slow(*args, **kwargs):
        await asyncio.sleep(1)
    manager = TaskManager(slow, timeout=0.001)
    task = manager.submit("one", {"context_task_id": "a"})
    await manager.jobs[task["id"]]["task"]
    assert manager.list()[0]["status"] == "failed"
    async def approval(*args, **kwargs):
        return SimpleNamespace(response="approval", ok=True, verification={"passed": False}, error=None,
                               actions=[{"status": "pending_approval"}])
    manager = TaskManager(approval)
    task = manager.submit("two", {"context_task_id": "b"})
    await manager.jobs[task["id"]]["task"]
    assert manager.list()[0]["status"] == "needs_attention"


@pytest.mark.asyncio
async def test_returned_desktop_effect_is_not_completed_without_execution():
    async def run(*args, **kwargs):
        return SimpleNamespace(response="open requested", ok=True, verification=None, error=None,
                               actions=[{"type": "browser.navigate_to_url", "status": "pending"}])
    manager = TaskManager(run)
    job = manager.submit("open", {"context_task_id": "a"})
    await manager.jobs[job["id"]]["task"]
    assert manager.list()[0]["status"] == "needs_attention"
