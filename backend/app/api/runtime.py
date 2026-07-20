from fastapi import APIRouter
from fastapi import HTTPException

from app.ai_os.models import AIOSResult
from app.runtime.models import DesktopAppRequest
from app.runtime.models import DesktopAppResponse
from app.runtime.models import DesktopStateResponse
from app.runtime.models import RuntimeModelSelectRequest
from app.runtime.models import RuntimeModelSelectResponse
from app.runtime.models import RuntimeModelHealthResponse
from app.runtime.models import RuntimeModelsResponse
from app.runtime.models import RuntimeProfileSelectRequest
from app.runtime.models import VisionAnalyzeRequest
from app.runtime.models import VisionAnalyzeResponse
from app.runtime.models import VoiceCommandRequest
from app.runtime.service import runtime_service

router = APIRouter()


@router.get(
    "/models",
    response_model=RuntimeModelsResponse,
)
async def runtime_models():
    return runtime_service.models()


@router.post(
    "/models/select",
    response_model=RuntimeModelSelectResponse,
)
async def runtime_select_model(
    data: RuntimeModelSelectRequest,
):
    try:
        return runtime_service.select_model(data.provider, data.model)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/models/profile",
    response_model=RuntimeModelSelectResponse,
)
async def runtime_select_profile(
    data: RuntimeProfileSelectRequest,
):
    try:
        return runtime_service.select_profile(data.profile)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get(
    "/models/health",
    response_model=RuntimeModelHealthResponse,
)
async def runtime_model_health():
    return await runtime_service.model_health()


@router.get(
    "/desktop",
    response_model=DesktopStateResponse,
)
async def runtime_desktop_state():
    return await runtime_service.desktop_state()


@router.post(
    "/desktop/open",
    response_model=DesktopAppResponse,
)
async def runtime_open_app(
    data: DesktopAppRequest,
):
    try:
        return await runtime_service.open_app(data.app, data.approved)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/desktop/close",
    response_model=DesktopAppResponse,
)
async def runtime_close_app(
    data: DesktopAppRequest,
):
    try:
        return await runtime_service.close_app(data.app, data.approved)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/voice/command",
    response_model=AIOSResult,
)
async def runtime_voice_command(
    data: VoiceCommandRequest,
):
    try:
        return await runtime_service.run_voice_command(
            data.transcript,
            checkpoint=data.checkpoint,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post(
    "/vision/analyze",
    response_model=VisionAnalyzeResponse,
)
async def runtime_vision_analyze(
    data: VisionAnalyzeRequest,
):
    try:
        return await runtime_service.analyze_vision(
            data.image_data,
            data.gesture_hint,
            data.source,
        )
    except Exception as exc:
        return VisionAnalyzeResponse(
            ok=False,
            source=data.source,
            gesture=data.gesture_hint or "unknown",
            summary=f"Vision analysis failed safely: {exc}",
            safety="No action was taken. Try another image or reduce the image size.",
            frame={
                "received": bool(data.image_data),
                "error": str(exc),
            },
            suggestions=[
                "Retry with a smaller PNG or JPEG.",
                "Use text context if the image cannot be decoded locally.",
            ],
        )
