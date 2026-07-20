from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.ai_os.models import AIOSResult
from app.ai_os.service import ai_os_service
from app.schemas.ai_os import AIOSCommandRequest
from app.streaming.service import streaming_service

router = APIRouter()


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
