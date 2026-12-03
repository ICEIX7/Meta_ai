import asyncio
import pytest
from app.streaming.journal import TaskJournal
from app.streaming.tasks import TaskManager
from app.ai_os.models import AIOSResult


@pytest.mark.asyncio
async def test_recovery_never_replays_and_requires_explicit_acknowledgement(tmp_path):
    journal=TaskJournal(tmp_path/'jobs.db')
    journal.save({'id':'old','chat_id':'a','command':'write','status':'running','result':None,'error':None})
    journal.close()
    calls=[]
    async def run(command,**kwargs):
        calls.append(command)
        return AIOSResult(command=command,response='checked',verification={'passed':True})
    manager=TaskManager(run,journal=TaskJournal(tmp_path/'jobs.db'))
    recovered=manager.list()[0]
    assert recovered['status']=='needs_attention' and recovered['recovered']
    assert calls==[]
    with pytest.raises(ValueError):manager.submit('write',{'context_task_id':'a'})
    with pytest.raises(ValueError):manager.acknowledge_recovery('old','other-chat')
    job=manager.acknowledge_recovery('old','a')
    assert job['status']=='needs_attention' and job['recovery_acknowledged']
    assert calls==[]
    new=manager.submit('inspect',{'context_task_id':'a'})
    await manager.jobs[new['id']]['task']
    assert calls==['inspect']
    await manager.close()
    next_manager=TaskManager(run,journal=TaskJournal(tmp_path/'jobs.db'))
    assert any(job['status']=='completed' for job in next_manager.list())
    assert calls==['inspect']
    await next_manager.close()


def test_journal_has_single_owner(tmp_path):
    first=TaskJournal(tmp_path/'jobs.db');second=TaskJournal(tmp_path/'jobs.db')
    first.load()
    try:
        with pytest.raises(RuntimeError):second.load()
    finally:first.close();second.close()
    second.load();second.close()


@pytest.mark.asyncio
async def test_storage_failure_never_invokes_runner():
    class BrokenJournal:
        def load(self):return []
        def save(self,job):raise OSError('full')
        def close(self):pass
    calls=[]
    async def run(*args,**kwargs):calls.append(True)
    manager=TaskManager(run,journal=BrokenJournal())
    with pytest.raises(ValueError):manager.submit('write',{'context_task_id':'a'})
    await asyncio.sleep(0)
    assert calls==[]
    await manager.close()


def test_failed_acknowledgement_keeps_uncertain_job_blocked():
    class BrokenJournal:
        def save(self,job):raise OSError('full')
    manager=TaskManager(None,journal=BrokenJournal())
    manager.restored=True
    manager.jobs['old']={'id':'old','chat_id':'a','command':'write','status':'needs_attention','recovered':True}
    with pytest.raises(ValueError):manager.acknowledge_recovery('old','a')
    assert manager.jobs['old']['recovered'] is True
    with pytest.raises(ValueError):manager.submit('write',{'context_task_id':'a'})
