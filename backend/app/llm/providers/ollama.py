import asyncio
import re
import json
import time
import httpx
from app.config.settings import settings
from app.llm.providers.base import LLMProvider
from app.llm.local_queue import local_inference_queue, LocalInferenceInterrupted
from app.streaming.response import response_reporter, report_response
from app.streaming.progress import report_progress


class TruncatedLocalResponse(ValueError):
    def __init__(self, content: str):
        super().__init__("Local model response was truncated by token limit")
        self.content = content


class OllamaProvider(LLMProvider):

    @staticmethod
    def _needs_complete_answer_budget(text: str) -> bool:
        """Reserve enough output for explicitly complete enumerations."""
        detailed = re.search(
            r"ละเอียด|เชิงลึก|อธิบายยาว|เล่า.*ยาว|in detail|comprehensive|long explanation",
            text,
            re.IGNORECASE,
        )
        enumeration = re.search(
            r"(?:\b\d{1,3}\b|สิบ(?:เอ็ด|สอง|สาม|สี่|ห้า|หก|เจ็ด|แปด|เก้า)?|ยี่สิบ)"
            r"[^\n]{0,80}(?:ข้อ|เป้าหมาย|รายการ|ขั้นตอน|ประเภท|ประเทศ|องค์ประกอบ|หัวข้อ)"
            r"[^\n]{0,80}(?:มีอะไรบ้าง|ทั้งหมด|ได้แก่|สรุป|บอก|แจกแจง|อธิบาย|list|all|every)",
            text,
            re.IGNORECASE,
        )
        complete_list = re.search(
            r"(?:มีอะไรบ้าง|ทั้งหมด|ครบทุก|แจกแจง|list all|complete list)"
            r"[^\n]{0,80}(?:ข้อ|เป้าหมาย|รายการ|ขั้นตอน|ประเภท|องค์ประกอบ|หัวข้อ|items?|goals?|stages?|steps?|types?|components?|topics?)",
            text,
            re.IGNORECASE,
        )
        return bool(detailed or enumeration or complete_list)

    def __init__(self):
        self.base_url = settings.ollama_base_url

    async def chat(
        self,
        messages: list[dict],
        format: str | None = None,
    ) -> str:
        from app.llm.local_policy import require_model_access
        require_model_access("ollama", self.base_url)
        dialogue = format is None and any(
            item.get("role") == "system" and "You are NIVA, the user's local AI assistant" in str(item.get("content", ""))
            for item in messages
        )
        latest = next((str(item.get("content", "")) for item in reversed(messages) if item.get("role") == "user"), "")
        complete_answer = dialogue and self._needs_complete_answer_budget(latest)
        fast_dialogue = settings.llm_profile == "fast" and dialogue
        fast_deadline = 45.0 if complete_answer else 30.0
        deadline = min(float(settings.llm_timeout_seconds), fast_deadline) if fast_dialogue else float(settings.llm_timeout_seconds)
        async with httpx.AsyncClient(timeout=deadline, trust_env=not settings.local_models_only) as client:

            model_loaded = await self._model_is_loaded(client, settings.ollama_model)

            payload = {
                "model": settings.ollama_model,
                "messages": messages,
                "stream": dialogue and response_reporter.get() is not None,
                "keep_alive": settings.ollama_keep_alive_seconds,
                "options": {"num_predict": 1024, "num_ctx": settings.ollama_context_tokens, "temperature": 0.2},
            }
            if "qwen3" in settings.ollama_model.lower():
                payload["think"] = False
            if settings.llm_profile == "fast":
                payload["options"].update(num_predict=320)
                if dialogue:
                    # A normal reply may still need several paragraphs. A high
                    # maximum does not force verbosity; it only prevents an
                    # otherwise valid answer from being cut off mid-sentence.
                    payload["options"].update(num_predict=1800 if complete_answer else 768, temperature=0.4)

            if format is not None:
                payload["format"] = format

            try:
                async with asyncio.timeout(deadline):
                    queued_at = time.monotonic()
                    await report_progress("local-model-queue", "รอคิวโมเดลในเครื่อง")
                    worker = None
                    preempt_requested = False
                    def interrupt_generation():
                        nonlocal preempt_requested
                        preempt_requested = True
                        if worker is not None:
                            worker.cancel()
                    async with local_inference_queue().slot(preempt=interrupt_generation):
                        async def generate():
                            if payload["stream"]:
                                first_token_timeout = (
                                    settings.ollama_first_token_timeout_seconds
                                    if model_loaded
                                    else settings.ollama_cold_first_token_timeout_seconds
                                )
                                result = ""
                                request_payload = payload
                                for continuation in range(3):
                                    try:
                                        part = await self._stream(
                                            client,
                                            request_payload,
                                            first_token_timeout=first_token_timeout,
                                            reset_response=continuation == 0,
                                        )
                                        return result + part
                                    except TruncatedLocalResponse as exc:
                                        result += exc.content
                                        if continuation == 2:
                                            raise
                                        request_payload = {
                                            **payload,
                                            "messages": [
                                                *messages,
                                                {"role": "assistant", "content": result},
                                                {"role": "user", "content": (
                                                    "ตอบต่อจากคำสุดท้ายให้จบสมบูรณ์ โดยไม่เริ่มใหม่ ไม่ทวนส่วนเดิม "
                                                    "และอย่าหยุดกลางประโยค"
                                                )},
                                            ],
                                            "options": {**payload["options"], "num_predict": 1200},
                                        }
                                raise ValueError("Local model continuation ended unexpectedly")
                            response = await client.post(f"{self.base_url}/api/chat", json=payload)
                            response.raise_for_status()
                            return response.json()["message"]["content"]
                        worker = asyncio.create_task(generate())
                        if preempt_requested:
                            worker.cancel()
                        try:
                            await report_progress("local-model-queue", "โมเดลเริ่มประมวลผล", f"queue_ms={int((time.monotonic()-queued_at)*1000)}", "success")
                            return await worker
                        except asyncio.CancelledError as exc:
                            if asyncio.current_task().cancelling():
                                raise
                            raise LocalInferenceInterrupted("Text generation yielded to speech recognition") from exc
                        finally:
                            if not worker.done():
                                worker.cancel()
                                await asyncio.gather(worker, return_exceptions=True)
            except TimeoutError as exc:
                raise httpx.ReadTimeout("Local model exceeded its response deadline") from exc

    async def _model_is_loaded(self, client, model: str) -> bool:
        """Read Ollama's resident-model list without delaying a chat materially."""
        try:
            async with asyncio.timeout(0.75):
                response = await client.get(f"{self.base_url}/api/ps")
                response.raise_for_status()
                rows = response.json().get("models", [])
        except Exception:
            # Unknown is treated as cold so a harmless status-read failure does
            # not recreate the too-short cold-start deadline.
            return False
        requested = model.split("@", 1)[0]
        requested_base = requested.removesuffix(":latest")
        for row in rows if isinstance(rows, list) else []:
            loaded = str((row or {}).get("name") or (row or {}).get("model") or "").split("@", 1)[0]
            if loaded.removesuffix(":latest") == requested_base:
                return True
        return False

    async def _stream(
        self,
        client,
        payload,
        first_token_timeout: float | None = None,
        reset_response: bool = True,
    ):
        if reset_response:
            await report_response("response_reset")
        pieces = []
        length = 0
        started = time.monotonic()
        first_token_deadline = started + min(
            float(first_token_timeout or settings.ollama_first_token_timeout_seconds),
            float(settings.llm_timeout_seconds),
        )
        async with client.stream("POST", f"{self.base_url}/api/chat", json=payload) as response:
            response.raise_for_status()
            lines = response.aiter_lines().__aiter__()
            while True:
                try:
                    if pieces:
                        line = await anext(lines)
                    else:
                        remaining = first_token_deadline - time.monotonic()
                        if remaining <= 0:
                            raise TimeoutError("Local model did not produce a first token in time")
                        async with asyncio.timeout(remaining):
                            line = await anext(lines)
                except StopAsyncIteration:
                    break
                if not line.strip():
                    continue
                if len(line) > 65536:
                    raise ValueError("Local model stream record exceeded limit")
                data = json.loads(line)
                if data.get("error"):
                    raise RuntimeError("Local model reported a stream error")
                text = (data.get("message") or {}).get("content", "")
                if not isinstance(text, str):
                    raise ValueError("Invalid local model stream content")
                if text:
                    if not pieces:
                        await report_progress("local-model-first-token", "เริ่มได้รับคำตอบ", f"first_token_ms={int((time.monotonic()-started)*1000)}", "success")
                    length += len(text)
                    if length > 32000:
                        raise ValueError("Local model response exceeded limit")
                    pieces.append(text)
                    await report_response("response_delta", text)
                if data.get("done") is True:
                    if not pieces:
                        raise ValueError("Local model returned an empty response")
                    if str(data.get("done_reason", "")).lower() in {"length", "max_tokens", "token_limit"}:
                        raise TruncatedLocalResponse("".join(pieces))
                    return "".join(pieces)
        raise ValueError("Local model stream ended without completion")


ollama_provider = OllamaProvider()
