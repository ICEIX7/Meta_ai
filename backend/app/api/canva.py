from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from app.integrations.canva import canva_service

router = APIRouter()


@router.get("/status")
async def status():
    return canva_service.status()


@router.get("/jobs/{job_id}")
async def generation_status(job_id: str):
    try:
        return await canva_service.generation_status(job_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from exc


@router.post("/connect")
async def connect(request: Request):
    try:
        from urllib.parse import urlparse
        from app.config.settings import settings
        if urlparse(settings.canva_redirect_uri).netloc != urlparse(str(request.base_url)).netloc:
            raise ValueError("Canva redirect URI must match the current backend host and port; update CANVA_REDIRECT_URI")
        return canva_service.begin()
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get("/callback", response_class=HTMLResponse)
async def callback(code: str = "", state: str = "", error: str = ""):
    try:
        if error:
            raise ValueError("Canva authorization was declined")
        await canva_service.callback(code, state)
    except (ValueError, RuntimeError):
        return HTMLResponse("<h1>Canva connection failed</h1><p>Return to NIVA and reconnect.</p>", status_code=400,
                            headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})
    return HTMLResponse("<h1>Canva connected</h1><p>Return to NIVA.</p>",
                        headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


@router.post("/disconnect")
async def disconnect():
    try:
        return await canva_service.disconnect()
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from exc
