import asyncio

from fastapi import APIRouter
from fastapi import HTTPException
from fastapi.responses import StreamingResponse

from app.ai_os.models import AIOSResult
from app.ai_os.service import ai_os_service
from app.schemas.ai_os import AIOSCommandRequest
from app.streaming.service import streaming_service
from app.streaming.execution import execution_stream_service

router = APIRouter()


@router.post("/run/stream")
async def run_command_stream(data: AIOSCommandRequest):
    try:
        session = execution_stream_service.create(data.command, str(data.context.get("client_request_id") or "")[:100])
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    session.task = asyncio.create_task(execution_stream_service.run(
        session,
        checkpoint=data.checkpoint,
        request_context=data.context,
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
            request_context=data.context,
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
            request_context=data.context,
            source=data.source,
        )
        text = result.error or result.response or ""
        async for chunk in streaming_service.stream_text(str(text)):
            yield chunk

    return StreamingResponse(
        generate(),
        media_type="text/plain",
    )
