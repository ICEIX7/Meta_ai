import asyncio
import httpx
import pytest
from fastapi import FastAPI
from app.api import ai_os
from app.streaming.tasks import TaskManager
from app.ai_os.models import AIOSResult


@pytest.mark.asyncio
async def test_background_task_http_admission_result_and_cancel(monkeypatch):
    async def run(command, **kwargs):
        if command == "wait":
            await asyncio.Event().wait()
        return AIOSResult(command=command, response="finished", verification={"passed": True})
    manager = TaskManager(run)
    monkeypatch.setattr(ai_os, "task_manager", manager)
    app = FastAPI()
    app.include_router(ai_os.router, prefix="/os")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        first = await client.post("/os/tasks", json={"command": "inspect", "context": {"context_task_id": "a"}})
        assert first.status_code == 200
        await manager.jobs[first.json()["id"]]["task"]
        completed = (await client.get("/os/tasks")).json()["tasks"][0]
        assert completed["status"] == "completed"
        assert completed["result"]["response"] == "finished"
        second = (await client.post("/os/tasks", json={"command": "wait", "context": {"context_task_id": "b"}})).json()
        assert (await client.post(f"/os/tasks/{second['id']}/cancel")).status_code == 200
        await asyncio.gather(manager.jobs[second["id"]]["task"], return_exceptions=True)
        assert manager.jobs[second["id"]]["status"] == "cancelled"


@pytest.mark.asyncio
async def test_acknowledgement_does_not_execute_or_claim_success(monkeypatch):
    calls=[]
    async def run(*args,**kwargs):calls.append(True)
    manager=TaskManager(run)
    manager.restored=True
    manager.jobs['old']={'id':'old','chat_id':'a','command':'write','status':'needs_attention','recovered':True}
    monkeypatch.setattr(ai_os,'task_manager',manager)
    app=FastAPI();app.include_router(ai_os.router,prefix='/os')
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test') as client:
        url='/os/tasks/old/acknowledge-recovery'
        assert (await client.post(url,json={'chat_id':'a','acknowledged':False})).status_code==422
        assert (await client.post(url,json={'chat_id':'b','acknowledged':True})).status_code==409
        result=await client.post(url,json={'chat_id':'a','acknowledged':True})
        assert result.json()['status']=='needs_attention'
        assert result.json()['recovered'] is False
        assert calls==[]
