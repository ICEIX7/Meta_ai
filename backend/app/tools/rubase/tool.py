from typing import Any
from urllib.parse import urljoin

import httpx

from app.config.settings import settings
from app.tools.base import Tool


class RubaseTool(Tool):
    name = "rubase"
    capability = "media_generation"
    description = "Generate media with a configured Rubase API endpoint"
    schema = {"required": ["action"]}

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None):
        self.transport = transport

    async def execute(self, arguments: dict[str, Any]):
        action = str(arguments.get("action") or "").strip().lower()
        if action == "status":
            return self._status()
        if action == "generate":
            return await self._generate(arguments)
        raise ValueError(f"Unknown Rubase action: {action}")

    def _status(self) -> dict[str, Any]:
        configured = bool(settings.rubase_api_key and settings.rubase_base_url)
        return {
            "configured": configured,
            "base_url": settings.rubase_base_url or None,
            "run_path": settings.rubase_run_path,
            "models": {
                "image": settings.rubase_image_model or None,
                "video": settings.rubase_video_model or None,
                "audio": settings.rubase_audio_model or None,
                "3d": settings.rubase_3d_model or None,
            },
            "message": "Rubase พร้อมใช้งานค่ะ" if configured else "ใส่ RUBASE_API_KEY และ RUBASE_BASE_URL ใน backend/.env ก่อนค่ะ",
        }

    async def _generate(self, arguments: dict[str, Any]) -> dict[str, Any]:
        from app.llm.local_policy import require_model_access
        require_model_access("rubase")
        if not settings.rubase_api_key or not settings.rubase_base_url:
            raise RuntimeError("Rubase ยังไม่พร้อมค่ะ ต้องตั้ง RUBASE_API_KEY และ RUBASE_BASE_URL ใน backend/.env")
        kind = str(arguments.get("kind") or "image").strip().lower()
        if kind not in {"image", "video", "audio", "3d"}:
            raise ValueError("Rubase kind ต้องเป็น image, video, audio หรือ 3d")
        prompt = str(arguments.get("prompt") or "").strip()
        if not prompt:
            raise ValueError("Rubase prompt is required")
        model = str(arguments.get("model") or self._default_model(kind)).strip()
        if not model:
            raise ValueError(f"ยังไม่ได้ตั้ง Rubase model สำหรับ {kind}")

        reserved = {"action", "kind", "prompt", "model", "approved"}
        model_input = {"prompt": prompt}
        model_input.update({key: value for key, value in arguments.items() if key not in reserved})
        endpoint = urljoin(settings.rubase_base_url.rstrip("/") + "/", settings.rubase_run_path.lstrip("/"))
        headers = {
            "Authorization": f"Bearer {settings.rubase_api_key}",
            "Content-Type": "application/json",
            "User-Agent": "NIVA-Desktop/0.1",
        }
        async with httpx.AsyncClient(timeout=180, transport=self.transport) as client:
            response = await client.post(endpoint, headers=headers, json={"model": model, "input": model_input})
            response.raise_for_status()
        payload = response.json()
        return {
            "provider": "rubase",
            "kind": kind,
            "model": model,
            "output": payload,
        }

    @staticmethod
    def _default_model(kind: str) -> str:
        return {
            "image": settings.rubase_image_model,
            "video": settings.rubase_video_model,
            "audio": settings.rubase_audio_model,
            "3d": settings.rubase_3d_model,
        }[kind]


rubase_tool = RubaseTool()
