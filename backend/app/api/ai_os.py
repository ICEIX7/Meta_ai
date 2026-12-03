import asyncio

from fastapi import APIRouter
from fastapi import HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from typing import Literal

from app.ai_os.models import AIOSResult
from app.ai_os.service import ai_os_service
from app.schemas.ai_os import AIOSCommandRequest
from app.streaming.service import streaming_service
from app.streaming.execution import execution_stream_service

router = APIRouter()
from app.streaming.tasks import TaskManager
from app.streaming.journal import TaskJournal
from app.config.settings import settings
from pathlib import Path
from app.activity import OwnerActivityStore
task_manager = TaskManager(ai_os_service.run_text, journal=TaskJournal(Path(settings.niva_state_directory)/'background-jobs.sqlite3'))
owner_activity = OwnerActivityStore(settings.niva_state_directory)
owner_activity.initialize()


def with_owner_activity(data: AIOSCommandRequest) -> dict:
    context = dict(data.context or {})
    context["owner_activity"] = owner_activity.record_interaction(data.command)
    return context


@router.get("/activity/routine")
async def observed_routine():
    return owner_activity.read()


@router.delete("/activity/routine")
async def clear_observed_routine():
    return owner_activity.clear_routine()


@router.post("/tasks")
async def start_background_task(data: AIOSCommandRequest):
    if not data.command.strip() or len(data.command) > 12000:
        raise HTTPException(400, "คำสั่งต้องไม่ว่างและไม่เกิน 12000 ตัวอักษร")
    try:
        return task_manager.submit(data.command, with_owner_activity(data), data.checkpoint)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/tasks")
async def list_background_tasks():
    try:
        return {"tasks": task_manager.list()}
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc


class RecoveryAcknowledgement(BaseModel):
    acknowledged: Literal[True]
    chat_id: str = Field(min_length=1, max_length=100)


@router.post('/tasks/{task_id}/acknowledge-recovery')
async def acknowledge_recovery(task_id: str, data: RecoveryAcknowledgement):
    try:
        return task_manager.acknowledge_recovery(task_id, data.chat_id)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/tasks/{task_id}/cancel")
async def cancel_background_task(task_id: str):
    if not task_manager.cancel(task_id):
        raise HTTPException(404, "ไม่พบงานที่กำลังทำอยู่")
    return {"ok": True}


@router.post("/run/stream")
async def run_command_stream(data: AIOSCommandRequest):
    request_context = with_owner_activity(data)
    try:
        session = execution_stream_service.create(data.command, str(data.context.get("client_request_id") or "")[:100])
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    session.task = asyncio.create_task(execution_stream_service.run(
        session,
        checkpoint=data.checkpoint,
        request_context=request_context,
        source=data.source,
    ))
    return StreamingResponse(
        execution_stream_service.events(session),
        media_type="application/x-ndjson",
        headers={"X-NIVA-Run-Id": session.id, "Cache-Control": "no-cache"},
    )


@router.post("/runs/{run_id}/cancel")
async def cancel_command(run_id: str):
    if not execution_stream_service.cancel(run_id):
        raise HTTPException(status_code=404, detail="Execution is not active")
    return {"ok": True, "run_id": run_id, "status": "cancelling"}


@router.post(
    "/run",
    response_model=AIOSResult,
)
async def run_command(
    data: AIOSCommandRequest,
):
    try:
        return await ai_os_service.run_text(
            data.command,
            checkpoint=data.checkpoint,
            request_context=with_owner_activity(data),
            source=data.source,
        )
    except Exception as exc:
        message = (
            "AI-OS backend caught an unexpected runtime error. "
            f"Details: {exc}"
        )
        return AIOSResult(
            command=data.command,
            ok=False,
            response=message,
            error=message,
            context=data.context,
        )


@router.post(
    "/stream",
)
async def stream_command(
    data: AIOSCommandRequest,
):
    async def generate():
        result = await ai_os_service.run_text(
            data.command,
            checkpoint=data.checkpoint,
            request_context=with_owner_activity(data),
            source=data.source,
        )
        text = result.error or result.response or ""
        async for chunk in streaming_service.stream_text(str(text)):
            yield chunk

    return StreamingResponse(
        generate(),
        media_type="text/plain",
    )
