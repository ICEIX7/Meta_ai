import base64
import binascii
import struct
import time
from typing import Any

import httpx

from app.ai_os.service import ai_os_service
from app.config.settings import apply_llm_profile
from app.config.settings import settings
from app.llm.task_router import model_capabilities
from app.llm.task_router import provider_configured
from app.llm.task_router import provider_model
from app.llm.task_router import supports_vision
from app.runtime.models import DesktopAppResponse
from app.runtime.models import DesktopStateResponse
from app.runtime.models import RuntimeModelHealthResponse
from app.runtime.models import RuntimeModelInfo
from app.runtime.models import RuntimeModelProfile
from app.runtime.models import RuntimeModelsResponse
from app.runtime.models import VisionAnalyzeResponse
from app.tools.desktop import desktop_tool


class RuntimeService:
    def models(self) -> RuntimeModelsResponse:
        apply_llm_profile()

        return RuntimeModelsResponse(
            current=settings.llm_provider,
            models=self._model_infos(),
            active_profile=settings.llm_profile,
            profiles=self._profile_infos(),
        )

    def select_model(self, provider: str, model: str | None = None) -> RuntimeModelsResponse:
        normalized = provider.strip().lower()
        if settings.local_models_only and normalized != "ollama":
            raise ValueError("นีว่าใช้โมเดลในเครื่องเท่านั้นค่ะ เลือกโมเดล Ollama ที่ติดตั้งไว้ได้")
        allowed = {"ollama", "openai", "gemini", "typhoon", "compatible"}
        selected_model = (model or "").strip()

        if normalized not in allowed:
            raise ValueError(f"Unsupported model provider: {provider}")

        selected = next((model for model in self._model_infos() if model.provider == normalized), None)

        if selected and not selected.configured:
            raise ValueError(
                f"{normalized} is not configured. Add the required API key in backend/.env before selecting it."
            )

        settings.llm_provider = normalized
        settings.llm_profile = "custom"
        if selected_model:
            self._set_provider_model(normalized, selected_model)
        return self.models()

    def select_profile(self, profile: str) -> RuntimeModelsResponse:
        normalized = profile.strip().lower()
        profiles = {
            item.id: item
            for item in self._profile_infos()
        }
        selected = profiles.get(normalized)

        if not selected:
            raise ValueError(f"Unsupported model profile: {profile}")

        if not selected.configured:
            raise ValueError(
                f"{selected.label} is not configured. Add the required API key in backend/.env before selecting it."
            )

        settings.llm_profile = selected.id
        settings.llm_provider = selected.provider

        if selected.provider == "ollama":
            settings.ollama_model = selected.model
        elif selected.provider == "openai":
            settings.openai_model = selected.model
        elif selected.provider == "gemini":
            settings.gemini_model = selected.model
        elif selected.provider == "typhoon":
            settings.typhoon_model = selected.model
        elif selected.provider == "compatible":
            settings.compatible_model = selected.model

        return self.models()

    def _set_provider_model(
        self,
        provider: str,
        model: str,
    ) -> None:
        if provider == "ollama":
            settings.ollama_model = model
        elif provider == "openai":
            settings.openai_model = model
        elif provider == "gemini":
            settings.gemini_model = model
        elif provider == "typhoon":
            settings.typhoon_model = model
        elif provider == "compatible":
            settings.compatible_model = model

    async def model_health(self) -> RuntimeModelHealthResponse:
        apply_llm_profile()
        provider = settings.llm_provider
        model = self._active_model_name()
        started = time.perf_counter()

        if provider != "ollama":
            configured = self._provider_configured(provider)
            return RuntimeModelHealthResponse(
                ok=configured,
                provider=provider,
                model=model,
                reachable=configured,
                installed=None,
                latency_ms=0,
                message=(
                    f"{provider} is configured."
                    if configured
                    else f"{provider} needs API key/configuration in backend/.env."
                ),
                recommended_profile="smart" if configured else "fast",
                capabilities=model_capabilities(provider, model),
                vision_ready=supports_vision(provider, model),
            )

        try:
            from app.llm.local_policy import require_model_access
            require_model_access("ollama", settings.ollama_base_url)
            async with httpx.AsyncClient(timeout=3, trust_env=not settings.local_models_only) as client:
                response = await client.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags")
                response.raise_for_status()
                data = response.json()
        except Exception as exc:
            return RuntimeModelHealthResponse(
                ok=False,
                provider=provider,
                model=model,
                reachable=False,
                installed=False,
                latency_ms=int((time.perf_counter() - started) * 1000),
                message=f"Ollama is not reachable at {settings.ollama_base_url}: {exc}",
            )

        names = {
            item.get("name")
            for item in data.get("models", [])
            if isinstance(item, dict)
        }
        installed = model in names

        return RuntimeModelHealthResponse(
            ok=installed,
            provider=provider,
            model=model,
            reachable=True,
            installed=installed,
            latency_ms=int((time.perf_counter() - started) * 1000),
            message=(
                f"{model} is installed and ready."
                if installed
                else f"{model} is not installed. Run `ollama pull {model}` or switch to Fast mode."
            ),
            recommended_profile="fast" if not installed else settings.llm_profile,
            capabilities=model_capabilities(provider, model),
            vision_ready=installed and supports_vision(provider, model),
        )

    async def desktop_state(self) -> DesktopStateResponse:
        focused_app = await desktop_tool.execute({"action": "focused_app"})
        running_apps = await desktop_tool.execute({"action": "running_apps"})

        return DesktopStateResponse(
            focused_app=focused_app,
            running_apps=running_apps,
        )

    async def open_app(self, app: str, approved: bool) -> DesktopAppResponse:
        return await self._desktop_app_action("open_app", app, approved)

    async def close_app(self, app: str, approved: bool) -> DesktopAppResponse:
        return await self._desktop_app_action("close_app", app, approved)

    async def run_voice_command(self, transcript: str, checkpoint: bool):
        text = transcript.strip()

        if not text:
            raise ValueError("Voice transcript is empty")

        return await ai_os_service.run_text(
            text,
            checkpoint=checkpoint,
            source="voice",
        )

    async def analyze_vision(
        self,
        image_data: str | None,
        gesture_hint: str | None,
        source: str,
        local_only: bool = False,
    ) -> VisionAnalyzeResponse:
        frame = self._inspect_image(image_data)
        gesture = (gesture_hint or "unknown").strip() or "unknown"
        width = frame.get("width")
        height = frame.get("height")
        brightness = frame.get("brightness")

        if width and height:
            summary = f"Camera frame received at {width}x{height}. "
        else:
            summary = "Camera frame received. "

        if brightness == "dark":
            summary += "Lighting looks low, so gesture confidence may be limited."
        elif brightness == "bright":
            summary += "Lighting looks bright enough for basic gesture control."
        else:
            summary += "Frame metadata is ready for gesture control."

        if not frame.get("received"):
            return VisionAnalyzeResponse(
                ok=False,
                source=source,
                gesture=gesture,
                summary="ยังอ่านรูปไม่ได้ค่ะ ไฟล์ภาพที่ส่งมาไม่ใช่ base64 image data ที่ถูกต้อง",
                analysis=None,
                provider=None,
                model=None,
                safety="No action was taken.",
                frame=frame,
                suggestions=[
                    "ลองอัปโหลดรูป PNG/JPEG ใหม่อีกครั้ง",
                    "ถ้าเป็นไฟล์ใหญ่ ให้ลดขนาดรูปก่อนส่ง",
                ],
            )

        vision_providers = await self._vision_provider_candidates(local_only=local_only)
        analysis = None
        provider_name = None
        model_name = None
        suggestions = [
            "ใช้ Gemini/OpenAI vision หรือ Ollama vision model เมื่อต้องการอ่านรายละเอียดจากภาพจริง",
            "สำหรับป้ายทะเบียน ให้ถามต่อได้ เช่น ประเทศอะไร รถประเภทไหน หรือมีตัวอักษรอะไรบ้าง",
        ]

        if vision_providers:
            failures: list[str] = []
            exhausted_providers: set[str] = set()
            for provider_name, model_name in vision_providers:
                if provider_name in exhausted_providers:
                    continue
                try:
                    analysis = await self._run_vision_analysis(
                        provider_name,
                        model_name,
                        image_data or "",
                        gesture,
                        frame,
                    )
                    analysis = analysis.replace("ครับ", "ค่ะ").replace("คับ", "ค่ะ")
                    summary = analysis
                    if failures:
                        summary = f"{analysis}\n\nใช้ {provider_name}:{model_name} สำรองหลัง provider ก่อนหน้าไม่พร้อมค่ะ"
                    break
                except httpx.HTTPStatusError as exc:
                    failures.append(self._vision_failure_message(provider_name, model_name, exc))
                    suggestions = self._vision_failure_suggestions(provider_name, model_name)
                    if self._vision_provider_exhausted(exc):
                        exhausted_providers.add(provider_name)
                except Exception as exc:
                    failures.append(f"{provider_name}:{model_name} วิเคราะห์ไม่สำเร็จค่ะ: {exc}")
                    suggestions = self._vision_failure_suggestions(provider_name, model_name)
                    if self._vision_provider_exhausted(exc):
                        exhausted_providers.add(provider_name)
            if not analysis:
                summary = "\n".join(failures)
        else:
            summary = (
                "นีว่าได้รับรูปแล้วค่ะ แต่ตอนนี้โมเดลที่กำลังใช้อยู่ยังมองภาพไม่ได้ "
                f"เพราะเป็น text-only model ({settings.llm_provider}:{self._active_model_name()}). "
                "ถ้าต้องการให้นีว่าอ่านป้ายทะเบียน/วัตถุในภาพจริง ให้เปลี่ยนไปใช้ vision model ก่อน เช่น Gemini, OpenAI vision, "
                f"หรือ Ollama รุ่น `{settings.ollama_vision_model}`, `moondream`, `minicpm-v`, `qwen2.5vl` แล้วส่งรูปนี้อีกครั้งค่ะ"
            )
            suggestions = [
                "ถ้ามี Gemini API key ให้เลือก Gemini model สำหรับวิเคราะห์ภาพ",
                f"ถ้าใช้ Ollama local ให้ `ollama pull {settings.ollama_vision_model}` หรือ vision model ที่เครื่องไหว",
                "qwen2.5:3b และ qwen3:8b เป็น text model จึงอ่านป้ายทะเบียนจากรูปไม่ได้",
            ]

        return VisionAnalyzeResponse(
            ok=bool(analysis),
            source=source,
            gesture=gesture,
            summary=summary,
            analysis=analysis,
            provider=provider_name,
            model=model_name,
            safety=(
                "ผลวิเคราะห์ภาพเป็นการตีความของ AI อาจผิดพลาดได้ และไม่ควรใช้เป็นหลักฐานทางกฎหมายหรือความปลอดภัย"
            ),
            frame=frame,
            suggestions=suggestions,
        )

    def _vision_failure_message(
        self,
        provider: str,
        model: str,
        exc: httpx.HTTPStatusError,
    ) -> str:
        status = exc.response.status_code
        if provider == "ollama" and status == 404:
            return (
                f"Ollama ยังไม่มี vision model `{model}` ในเครื่องค่ะ "
                f"ให้รัน `ollama pull {model}` แล้วลองวิเคราะห์รูปอีกครั้ง"
            )

        if status in {401, 403}:
            return f"{provider}:{model} ปฏิเสธสิทธิ์การใช้งานค่ะ ตรวจ API key หรือ permission ใน backend/.env"

        return f"{provider}:{model} วิเคราะห์รูปไม่สำเร็จค่ะ HTTP {status}: {exc.response.text[:240]}"

    def _vision_failure_suggestions(
        self,
        provider: str,
        model: str,
    ) -> list[str]:
        if provider == "ollama":
            return [
                f"ติดตั้ง vision model ด้วย `ollama pull {model}`",
                "ถ้าเครื่องช้า ให้ลอง `moondream` หรือ vision model ที่เล็กกว่า",
                "qwen2.5:3b/qwen3:8b ใช้คุยได้ แต่ไม่ใช่ตัวอ่านภาพ",
            ]

        return [
            f"ตรวจ API key ของ {provider} ใน backend/.env",
            "ลองสลับไป Gemini/OpenAI vision หรือ Ollama vision model",
            "ส่งรูป PNG/JPEG ที่ชัดขึ้นหากผลวิเคราะห์ยังไม่ดี",
        ]

    @staticmethod
    def _vision_provider_exhausted(exc: Exception) -> bool:
        if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code == 429:
            return True
        detail = str(exc).lower()
        return any(marker in detail for marker in ("quota", "rate limit", "resource exhausted", "too many requests"))

    async def _select_vision_provider(
        self,
        local_only: bool = False,
    ) -> tuple[str, str] | None:
        candidates = await self._vision_provider_candidates(local_only=local_only)
        return candidates[0] if candidates else None

    async def _vision_provider_candidates(
        self,
        local_only: bool = False,
    ) -> list[tuple[str, str]]:
        provider = settings.llm_provider.strip().lower()
        installed_ollama_models = await self._installed_ollama_models()
        ollama_vision_model = self._preferred_ollama_vision_model(installed_ollama_models)

        if local_only or settings.local_models_only or settings.desktop_cloud_text_only:
            return [("ollama", ollama_vision_model)] if ollama_vision_model else []

        candidates: list[tuple[str, str]] = []
        if settings.gemini_api_key:
            candidates.append(("gemini", settings.gemini_flash_model))
            if settings.gemini_flash_model != "gemini-3.5-flash-lite":
                candidates.append(("gemini", "gemini-3.5-flash-lite"))

        if provider == "openai" and settings.openai_api_key:
            candidates.append(("openai", settings.openai_model))
        elif settings.openai_api_key:
            candidates.append(("openai", settings.openai_model))

        if ollama_vision_model:
            candidates.append(("ollama", ollama_vision_model))

        return candidates

    async def _installed_ollama_models(self) -> set[str]:
        try:
            from app.llm.local_policy import require_model_access
            require_model_access("ollama", settings.ollama_base_url)
            async with httpx.AsyncClient(timeout=3, trust_env=not settings.local_models_only) as client:
                response = await client.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags")
                response.raise_for_status()
                data = response.json()
        except Exception:
            return set()

        return {
            item.get("name", "")
            for item in data.get("models", [])
            if isinstance(item, dict) and item.get("name")
        }

    def _preferred_ollama_vision_model(
        self,
        installed_models: set[str],
    ) -> str | None:
        configured = settings.ollama_vision_model.strip()
        candidates = [
            configured,
            settings.local_vision_candidate,
            settings.ollama_model,
            "llava",
            "llava:latest",
            "moondream",
            "moondream:latest",
            "minicpm-v",
            "minicpm-v:latest",
            "qwen2.5vl",
            "qwen2.5vl:7b",
            "qwen2.5-vl",
            "qwen2-vl",
        ]

        for candidate in candidates:
            if candidate and candidate in installed_models and supports_vision("ollama", candidate):
                return candidate

        for model in sorted(installed_models):
            if supports_vision("ollama", model):
                return model

        return None

    async def _run_vision_analysis(
        self,
        provider: str,
        model: str,
        image_data: str,
        gesture_hint: str,
        frame: dict[str, Any],
    ) -> str:
        mime, payload = self._split_image_data(image_data)
        prompt = self._vision_prompt(gesture_hint, frame)

        if provider == "gemini":
            return await self._run_gemini_vision(model, mime, payload, prompt)

        if provider == "openai":
            return await self._run_openai_vision(model, mime, payload, prompt)

        if provider == "ollama":
            return await self._run_ollama_vision(model, payload, prompt)

        raise RuntimeError(f"Unsupported vision provider: {provider}")

    async def _run_gemini_vision(
        self,
        model: str,
        mime: str,
        payload: str,
        prompt: str,
    ) -> str:
        from app.llm.local_policy import require_model_access
        if settings.desktop_cloud_text_only:
            from app.llm.local_policy import LocalModelPolicyError
            raise LocalModelPolicyError('โหมดคลาวด์นี้อนุญาตเฉพาะข้อความ ไม่ส่งภาพให้ Gemini ค่ะ')
        require_model_access("gemini")
        async with httpx.AsyncClient(timeout=settings.llm_timeout_seconds) as client:
            response = await client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": settings.gemini_api_key,
                },
                json={
                    "contents": [
                        {
                            "role": "user",
                            "parts": [
                                {
                                    "text": prompt,
                                },
                                {
                                    "inline_data": {
                                        "mime_type": mime,
                                        "data": payload,
                                    }
                                },
                            ],
                        }
                    ]
                },
            )

            response.raise_for_status()
            data = response.json()
            return data["candidates"][0]["content"]["parts"][0]["text"]

    async def _run_openai_vision(
        self,
        model: str,
        mime: str,
        payload: str,
        prompt: str,
    ) -> str:
        from app.llm.local_policy import require_model_access, LocalModelPolicyError
        if settings.desktop_cloud_text_only:
            raise LocalModelPolicyError('อนุญาต GPT เฉพาะข้อความ ไม่ส่งภาพไปคลาวด์ค่ะ')
        require_model_access("openai")
        async with httpx.AsyncClient(timeout=settings.llm_timeout_seconds) as client:
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.openai_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "text",
                                    "text": prompt,
                                },
                                {
                                    "type": "image_url",
                                    "image_url": {
                                        "url": f"data:{mime};base64,{payload}",
                                    },
                                },
                            ],
                        }
                    ],
                },
            )

            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]

    async def _run_ollama_vision(
        self,
        model: str,
        payload: str,
        prompt: str,
    ) -> str:
        from app.llm.local_policy import require_model_access
        from app.llm.local_queue import local_inference_queue
        require_model_access("ollama", settings.ollama_base_url)
        async with local_inference_queue().slot(), httpx.AsyncClient(timeout=settings.llm_timeout_seconds, trust_env=not settings.local_models_only) as client:
            response = await client.post(
                f"{settings.ollama_base_url.rstrip('/')}/api/chat",
                json={
                    "model": model,
                    "stream": False,
                    "keep_alive": settings.ollama_keep_alive_seconds,
                    "options": {"num_ctx": settings.ollama_context_tokens},
                    "messages": [
                        {
                            "role": "user",
                            "content": prompt,
                            "images": [
                                payload,
                            ],
                        }
                    ],
                },
            )

            response.raise_for_status()
            data = response.json()
            return data["message"]["content"]

    def _vision_prompt(
        self,
        gesture_hint: str,
        frame: dict[str, Any],
    ) -> str:
        return "\n".join(
            [
                "You are NIVA, a careful vision assistant.",
                "Analyze the uploaded image directly. Reply in Thai as a female assistant and use ค่ะ, never ครับ or คับ.",
                "Answer the user's actual question first. Never respond only with a request for the user to choose which part to explain when the image and question are already available.",
                "For broad questions such as 'รูปนี้คืออะไร', identify the image or document type, visible brand/organization, main subject and purpose, then describe all important visible sections and details.",
                "Read prominent Thai and English text, logos, labels, products, ingredients, process steps, numbers, and captions when legible. Organize a detailed answer with compact headings or bullets when useful.",
                "If the image contains a vehicle license plate, describe what kind of plate it appears to be, likely country/region, visible text, vehicle type, and confidence.",
                "Do not invent unreadable text. Say when uncertain.",
                "Do not identify private people. Do not provide legal certainty.",
                f"User request/context: {gesture_hint}",
                f"Image metadata: {frame}",
            ]
        )

    def _split_image_data(
        self,
        image_data: str,
    ) -> tuple[str, str]:
        if "," in image_data and image_data.startswith("data:"):
            header, payload = image_data.split(",", 1)
            mime = header.split(";", 1)[0].replace("data:", "") or "image/jpeg"
            return mime, payload

        return "image/jpeg", image_data

    def _ollama_model_supports_vision(
        self,
        model: str,
    ) -> bool:
        lowered = model.lower()
        return any(
            marker in lowered
            for marker in (
                "llava",
                "vision",
                "moondream",
                "minicpm-v",
                "minicpmv",
                "qwen-vl",
                "qwen2-vl",
                "qwen2.5vl",
                "qwen2.5-vl",
                "qwen3-vl",
                "qwen3vl",
                "bakllava",
            )
        )

    async def _desktop_app_action(
        self,
        action: str,
        app: str,
        approved: bool,
    ) -> DesktopAppResponse:
        app_name = app.strip()

        if not app_name:
            raise ValueError("App name is required")

        if not approved:
            raise PermissionError("Desktop app control requires approval")

        message = await desktop_tool.execute(
            {
                "action": action,
                "app": app_name,
            }
        )

        return DesktopAppResponse(
            action=action,
            app=app_name,
            message=message,
        )

    def _model_infos(self) -> list[RuntimeModelInfo]:
        return [
            RuntimeModelInfo(
                provider="ollama",
                model=settings.ollama_model,
                current=settings.llm_provider == "ollama",
                configured=True,
                local=True,
                notes=f"Runs through {settings.ollama_base_url}",
                capabilities=model_capabilities("ollama", settings.ollama_model),
                vision=supports_vision("ollama", settings.ollama_model),
                recommended_for=["fast commands", "private local chat"],
            ),
            RuntimeModelInfo(
                provider="openai",
                model=settings.openai_model,
                current=settings.llm_provider == "openai",
                configured=provider_configured("openai"),
                notes="Requires OPENAI_API_KEY",
                capabilities=model_capabilities("openai", settings.openai_model),
                vision=supports_vision("openai", settings.openai_model),
                recommended_for=["reasoning", "vision", "general chat"],
            ),
            RuntimeModelInfo(
                provider="gemini",
                model=settings.gemini_model,
                current=settings.llm_provider == "gemini",
                configured=provider_configured("gemini"),
                notes="Requires GEMINI_API_KEY",
                capabilities=model_capabilities("gemini", settings.gemini_model),
                vision=supports_vision("gemini", settings.gemini_model),
                recommended_for=["vision", "multimodal analysis", "reasoning"],
            ),
            RuntimeModelInfo(
                provider="typhoon",
                model=settings.typhoon_model,
                current=settings.llm_provider == "typhoon",
                configured=provider_configured("typhoon"),
                notes=f"Requires TYPHOON_API_KEY. Uses {settings.typhoon_base_url}",
                capabilities=model_capabilities("typhoon", settings.typhoon_model),
                vision=supports_vision("typhoon", settings.typhoon_model),
                recommended_for=["thai chat", "thai reasoning"],
            ),
            RuntimeModelInfo(
                provider="compatible",
                model=settings.compatible_model,
                current=settings.llm_provider == "compatible",
                configured=provider_configured("compatible"),
                notes=f"{settings.compatible_provider_name}. Uses {settings.compatible_base_url}",
                capabilities=model_capabilities("compatible", settings.compatible_model),
                vision=supports_vision("compatible", settings.compatible_model),
                recommended_for=["external models", "advanced routing"],
            ),
        ]

    def _active_model_name(self) -> str:
        if settings.llm_provider == "ollama":
            return settings.ollama_model

        if settings.llm_provider == "openai":
            return settings.openai_model

        if settings.llm_provider == "gemini":
            return settings.gemini_model

        if settings.llm_provider == "typhoon":
            return settings.typhoon_model

        if settings.llm_provider == "compatible":
            return settings.compatible_model

        return "unknown"

    def _profile_infos(self) -> list[RuntimeModelProfile]:
        if settings.local_models_only:
            return [RuntimeModelProfile(
                id=profile,label=profile.title(),provider="ollama",
                model=settings.ollama_fast_model if profile=="fast" else settings.ollama_smart_model,
                current=settings.llm_profile==profile,configured=True,
                intent="Local conversation" if profile=="fast" else "Local reasoning and work planning",
                notes="Local inference only. Installed models and actual quality must be checked separately.",
                capabilities=["local","private","text"],
            ) for profile in ("fast","smart","pro")]
        fast_provider = settings.fast_provider.strip().lower()
        smart_provider = settings.smart_provider.strip().lower()

        return [
            RuntimeModelProfile(
                id="fast",
                label="Fast",
                provider=fast_provider,
                model=self._profile_model(fast_provider, "fast"),
                current=settings.llm_profile == "fast",
                configured=self._provider_configured(fast_provider),
                intent="Quick commands, browser open actions, short chat, and low-latency local control.",
                notes="Recommended local mode. Pull the configured Ollama fast model if it is not installed.",
                capabilities=model_capabilities(fast_provider, self._profile_model(fast_provider, "fast")),
            ),
            RuntimeModelProfile(
                id="smart",
                label="Smart",
                provider=smart_provider,
                model=self._profile_model(smart_provider, "smart"),
                current=settings.llm_profile == "smart",
                configured=self._provider_configured(smart_provider),
                intent="Deeper reasoning, page analysis, planning, and difficult questions.",
                notes="Use a larger local model or a configured cloud provider for best quality.",
                capabilities=model_capabilities(smart_provider, self._profile_model(smart_provider, "smart")),
            ),
            RuntimeModelProfile(
                id="pro",
                label="Pro",
                provider="gemini",
                model=settings.gemini_pro_model,
                current=settings.llm_profile == "pro",
                configured=self._provider_configured("gemini"),
                intent="Gemini Pro route for hard reasoning, long context, image analysis, and product-level answers.",
                notes="Requires Gemini API key and quota. NIVA keeps Gemini as the primary provider and reports cloud errors directly.",
                capabilities=model_capabilities("gemini", settings.gemini_pro_model),
            ),
        ]

    def _profile_model(
        self,
        provider: str,
        profile: str,
    ) -> str:
        return provider_model(provider, profile)

    def _provider_configured(
        self,
        provider: str,
    ) -> bool:
        return provider_configured(provider)

    def _inspect_image(
        self,
        image_data: str | None,
    ) -> dict[str, Any]:
        if not image_data:
            return {
                "received": False,
            }

        payload = image_data
        mime = "unknown"

        if "," in image_data and image_data.startswith("data:"):
            header, payload = image_data.split(",", 1)
            mime = header.split(";", 1)[0].replace("data:", "") or mime

        try:
            raw = base64.b64decode(payload, validate=True)
        except (binascii.Error, ValueError):
            return {
                "received": False,
                "error": "Invalid base64 image data",
            }

        frame: dict[str, Any] = {
            "received": True,
            "mime": mime,
            "bytes": len(raw),
        }

        dimensions = self._image_dimensions(raw)

        if dimensions:
            frame.update(dimensions)

        frame["brightness"] = self._brightness_hint(raw)

        return frame

    def _image_dimensions(
        self,
        raw: bytes,
    ) -> dict[str, int] | None:
        if raw.startswith(b"\x89PNG\r\n\x1a\n") and len(raw) >= 24:
            width, height = struct.unpack(">II", raw[16:24])
            return {
                "width": width,
                "height": height,
            }

        if raw.startswith(b"\xff\xd8"):
            index = 2
            while index + 9 < len(raw):
                if raw[index] != 0xFF:
                    index += 1
                    continue

                marker = raw[index + 1]
                index += 2

                if marker in {0xD8, 0xD9}:
                    continue

                segment_length = int.from_bytes(raw[index:index + 2], "big")
                if segment_length < 2:
                    break

                if marker in range(0xC0, 0xC4) and index + 7 < len(raw):
                    height = int.from_bytes(raw[index + 3:index + 5], "big")
                    width = int.from_bytes(raw[index + 5:index + 7], "big")
                    return {
                        "width": width,
                        "height": height,
                    }

                index += segment_length

        return None

    def _brightness_hint(
        self,
        raw: bytes,
    ) -> str:
        if not raw:
            return "unknown"

        sample = raw[: min(len(raw), 4096)]
        average = sum(sample) / len(sample)

        if average < 70:
            return "dark"

        if average > 185:
            return "bright"

        return "balanced"


runtime_service = RuntimeService()
