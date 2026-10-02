import httpx
import re
from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.config.settings import settings
from app.llm.service import llm_service
from app.schemas.chat import ChatRequest
from app.schemas.chat import ChatResponse
from app.streaming.service import streaming_service

router = APIRouter()


@router.post(
    "",
    response_model=ChatResponse,
)
async def chat(data: ChatRequest):

    try:
        answer = await llm_service.chat(
            [
                {
                    "role": "user",
                    "content": data.message,
                }
            ]
        )
    except Exception as exc:
        answer = _friendly_llm_error(exc)

    return ChatResponse(response=_feminize_answer(answer))


@router.post(
    "/stream",
)
async def chat_stream(data: ChatRequest):

    try:
        answer = await llm_service.chat(
            [
                {
                    "role": "user",
                    "content": data.message,
                }
            ]
        )
    except Exception as exc:
        answer = _friendly_llm_error(exc)

    return StreamingResponse(
        streaming_service.stream_text(_feminize_answer(answer)),
        media_type="text/plain",
    )


def _friendly_llm_error(exc: Exception) -> str:
    if isinstance(exc, httpx.ConnectError):
        if settings.llm_provider == "ollama":
            return (
                "นีว่าคุยกับ Ollama ไม่ติดค่ะ ลองเปิด Ollama ก่อน แล้วเช็กว่า "
                f"`{settings.ollama_model}` ถูกติดตั้งอยู่ในเครื่อง"
            )

        return "นีว่าคุยกับ provider ไม่ติดค่ะ ลองเช็ก network, backend/.env, หรือ API endpoint อีกที"

    if isinstance(exc, httpx.TimeoutException):
        if settings.llm_provider == "ollama":
            return (
                f"Ollama ตอบช้าเกินเวลาค่ะ ตอนนี้ใช้ `{settings.ollama_model}` "
                "ถ้าอยากให้ตอบไวขึ้นให้เลือก Fast / qwen2.5:3b หรือเพิ่ม "
                "`LLM_TIMEOUT_SECONDS` ใน backend/.env"
            )

        return "โมเดลตอบช้าเกินเวลาค่ะ ลองเลือกโมเดลที่เร็วกว่า หรือเพิ่ม `LLM_TIMEOUT_SECONDS`"

    if isinstance(exc, httpx.HTTPStatusError):
        status_code = exc.response.status_code
        if settings.llm_provider == "ollama" and status_code == 404:
            return (
                f"Ollama ยังไม่มีโมเดล `{settings.ollama_model}` ในเครื่องค่ะ "
                f"ให้รัน `ollama pull {settings.ollama_model}` หรือเลือกโมเดลที่ติดตั้งแล้ว"
            )

        return f"provider ตอบกลับ HTTP {status_code} ค่ะ ลองเช็ก model name, API key, หรือ backend/.env"

    return f"นีว่าสะดุดที่ backend ค่ะ รายละเอียด: {exc}"


def _feminize_answer(answer: str) -> str:
    text = re.sub(r"ครับ|คับ", "ค่ะ", str(answer))
    text = re.sub(r"ค่ะ\s*/\s*ค่ะ", "ค่ะ", text)
    return re.sub(r"(?:ค่ะ\s*){2,}", "ค่ะ ", text).strip()
