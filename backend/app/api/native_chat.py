"""Authenticated experimental conversation endpoints. Never route to tools."""
from fastapi import APIRouter, HTTPException, Request
import base64
import binascii
import json
from app.voice.native_chat import native_chat

router = APIRouter()


@router.get("/status")
async def status():
    return native_chat.status()


@router.post("/start")
async def start():
    try:
        return native_chat.start()
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(503, "ยังไม่พร้อมใช้งานโมเดลเสียงไทยบนเครื่องนี้") from exc


@router.post("/{session}/stop")
async def stop(session: str):
    try:
        await native_chat.stop(session)
        return {"ok": True}
    except PermissionError as exc:
        raise HTTPException(410, str(exc)) from exc


@router.post("/{session}/turn")
async def turn(session: str, request: Request):
    audio = bytearray()
    async for chunk in request.stream():
        audio.extend(chunk)
        if len(audio) > 8_000_000:
            raise HTTPException(413, "Audio too large")
    try:
        context = ""
        wake_required = False
        draft_only = False
        allow_stop = False
        if request.headers.get("content-type", "").split(";", 1)[0] == "application/json":
            try:
                payload = json.loads(audio)
                context = payload.get("context", "")
                wake_required = payload.get("wake_required", False)
                draft_only = payload.get("draft_only", False)
                allow_stop = payload.get("allow_stop", False)
                audio = base64.b64decode(payload.get("audio_base64", ""), validate=True)
            except (ValueError, TypeError, AttributeError, binascii.Error) as exc:
                raise HTTPException(400, "Invalid audio request") from exc
        return await native_chat.turn(session, bytes(audio), context,
            **({"wake_required": True} if wake_required is True else {}),
            **({"draft_only": True} if draft_only is True else {}),
            **({"allow_stop": True} if allow_stop is True else {}))
    except PermissionError as exc:
        raise HTTPException(410, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, "โมเดลเสียงหยุดทำงาน กรุณาเริ่มบทสนทนาใหม่") from exc


@router.post("/{session}/render")
async def render(session: str, request: Request):
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > 12000:
            raise HTTPException(413, "Narration too large")
    try:
        payload = json.loads(body)
        if not isinstance(payload, dict) or set(payload) != {"text"}:
            raise ValueError("Invalid narration")
        return await native_chat.turn(session, b"", render_text=payload["text"])
    except PermissionError as exc:
        raise HTTPException(410, str(exc)) from exc
    except (ValueError, TypeError) as exc:
        raise HTTPException(400, "Invalid narration") from exc
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc
