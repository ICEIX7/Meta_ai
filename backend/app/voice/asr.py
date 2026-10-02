import asyncio
from difflib import SequenceMatcher
from pathlib import Path
import re
import shutil
import tempfile

import httpx

from app.config.settings import settings
from app.memory.service import memory_service


class ASRService:
    _phrase_replacements = (
        (r"\b(?:neva|niva)\b", "NIVA"),
        (r"(?:นี่ว่า|นี้ว่า|นีวะ|นิวา)", "นีว่า"),
        (r"(?:กูเกิ้ลโคม|กูเกิลโคม|โคม)(?=\s|$)", "Google Chrome"),
        (r"(?:วีเอสโคด|วีเอสโค้ด)", "Visual Studio Code"),
        (r"ยูทูปมิวซิก", "YouTube Music"),
        (r"(?:ลิมิกซ์|ลิมิกส์|รีมิก|รีมิกซ์|รีมิกส์)", " remix "),
        (r"(?:ออฟฟิเชียล|ออฟิเชียล)", " official "),
        (r"(?:สปอติฟาย|สปอติไฟ)", " Spotify "),
        (r"(?:ดิสคอร์ด|ดิสคอด)", " Discord "),
        (r"(?:เว็บไซต์|เว็บ|ไซต์|ไซท์|ไซด์)?\s*(?:โลบอก|โรบอก|โรบล็อก|โรบล็อกซ์|roblox)", "Roblox"),
        (r"(?:ยูทู|ยูทุป|ยูทูบ|ยูทูป)", "YouTube"),
        (r"(?:กิตฮับ|กิทฮับ|กิดฮับ)", "GitHub"),
        (r"(?:เปอร์เซน|เปอร์เซ็น|เปอร์เซ็นต์)", "เปอร์เซ็นต์"),
    )

    async def transcribe(self, audio: bytes, content_type: str) -> dict:
        candidates: list[dict[str, str]] = []
        errors: list[str] = []

        providers = []
        whisper_available = settings.whisper_fallback_enabled and self._whisper_available()
        if settings.typhoon_api_key and settings.asr_fast_path_enabled:
            try:
                typhoon_text = self.normalize(await self._typhoon(audio, content_type))
                if typhoon_text:
                    candidates.append({"provider": "typhoon", "text": typhoon_text})
                    # Text-shape quality alone cannot prove that the words match
                    # the audio. Only skip the local verifier for exceptionally
                    # strong output; otherwise compare providers when available.
                    if not whisper_available and not self._needs_verification(typhoon_text) and self._quality_confidence(typhoon_text) >= 0.96:
                        return self._build_result(candidates)
            except Exception as exc:
                errors.append(f"typhoon: {exc}")
        elif settings.typhoon_api_key:
            providers.append(("typhoon", self._typhoon(audio, content_type)))
        if whisper_available and (settings.asr_ensemble_enabled or not providers or candidates):
            providers.append(("whisper", self._whisper(audio)))

        if settings.asr_ensemble_enabled and len(providers) > 1:
            results = await asyncio.gather(*(call for _, call in providers), return_exceptions=True)
            for (provider, _), result in zip(providers, results, strict=True):
                if isinstance(result, Exception):
                    errors.append(f"{provider}: {result}")
                else:
                    candidates.append({"provider": provider, "text": result})
        else:
            for provider, call in providers:
                try:
                    candidates.append({"provider": provider, "text": await call})
                except Exception as exc:
                    errors.append(f"{provider}: {exc}")

        if whisper_available and candidates and not any(item["provider"] == "whisper" for item in candidates):
            if self._needs_verification(candidates[0]["text"]):
                try:
                    candidates.append({"provider": "whisper", "text": await self._whisper(audio)})
                except Exception as exc:
                    errors.append(f"whisper: {exc}")

        usable = [{**item, "text": self.normalize(item["text"])} for item in candidates if item.get("text", "").strip()]
        if not usable:
            reason = "; ".join(errors) or "No ASR provider is configured"
            raise RuntimeError(reason)
        return self._build_result(usable)

    def _build_result(self, usable: list[dict[str, str]]) -> dict:
        selected = self._select_candidate(usable)
        agreement = self._candidate_agreement(usable)
        quality = self._quality_confidence(selected["text"])
        confidence = quality if len(usable) == 1 else quality * 0.55 + agreement * 0.45
        confidence = round(max(0.0, min(1.0, confidence)), 3)
        return {
            "text": selected["text"],
            "model": "typhoon-asr-realtime" if selected["provider"] == "typhoon" else settings.whisper_model,
            "provider": selected["provider"],
            "candidates": usable,
            "agreement": agreement,
            "confidence": confidence,
            "needs_confirmation": confidence < 0.68 or (len(usable) > 1 and agreement < 0.58),
            "fallback_available": self._whisper_available(),
        }

    async def _typhoon(self, audio: bytes, content_type: str) -> str:
        extension = "wav" if "wav" in content_type else "ogg" if "ogg" in content_type else "webm"
        async with httpx.AsyncClient(timeout=settings.asr_timeout_seconds) as client:
            response = None
            for attempt in range(2):
                response = await client.post(
                    f"{settings.typhoon_base_url.rstrip('/')}/audio/transcriptions",
                    headers={"Authorization": f"Bearer {settings.typhoon_api_key}"},
                    data={
                        "model": "typhoon-asr-realtime",
                        "prompt": (
                            "นีว่า ไอซ์ Visual Studio Code VS Code Google Chrome YouTube Roblox Spotify Discord LINE GitHub Desktop "
                            "remix official music video ตัวเลข 0 1 2 3 4 5 6 7 8 9 10 เปอร์เซ็นต์ นาที ชั่วโมง "
                            "ศูนย์ หนึ่ง สอง สาม สี่ ห้า หก เจ็ด แปด เก้า สิบ ยี่สิบ สามสิบ ห้าสิบ หนึ่งร้อย "
                            "zero one two three four five six seven eight nine ten twenty fifty one hundred percent"
                            " คุยต่อ เปิดเว็บ เปิด YouTube เปิดเพลง เปลี่ยนเพลง หยุดเพลง ลดเสียง เพิ่มเสียง "
                            "ตั้งเวลา ตั้งเตือน ค้นหา อธิบาย วิเคราะห์ เขียนโค้ด อัปขึ้น GitHub "
                            "คำพูดภาษาพูดไทย: กู มึง แม่ง เชี่ย เหี้ย สัส ฉิบหาย กวนตีน ไม่ต้องทำให้สุภาพ"
                        ),
                    },
                    files={"file": (f"niva-voice.{extension}", audio, content_type)},
                )
                if response.status_code not in {429, 502, 503, 504} or attempt == 1:
                    break
                await asyncio.sleep(0.35)
        if response is None:
            raise RuntimeError("Typhoon ASR did not return a response")
        response.raise_for_status()
        return str(response.json().get("text") or "").strip()

    def _whisper_available(self) -> bool:
        return bool(shutil.which(settings.whisper_cli_command) and Path(settings.whisper_model_path).expanduser().is_file())

    async def _whisper(self, audio: bytes) -> str:
        with tempfile.TemporaryDirectory(prefix="niva-asr-") as directory:
            source = Path(directory) / "speech.wav"
            output = Path(directory) / "transcript"
            source.write_bytes(audio)
            vad_path = Path(settings.whisper_vad_model_path).expanduser()
            vad_args = ["--vad", "--vad-model", str(vad_path)] if vad_path.is_file() else []
            process = await asyncio.create_subprocess_exec(
                settings.whisper_cli_command,
                "-m", str(Path(settings.whisper_model_path).expanduser()),
                "-f", str(source),
                "-l", "auto",
                "-otxt",
                "-of", str(output),
                "--no-prints",
                *vad_args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            _, stderr = await asyncio.wait_for(process.communicate(), timeout=settings.asr_timeout_seconds)
            if process.returncode != 0:
                raise RuntimeError(stderr.decode("utf-8", errors="replace")[-500:])
            transcript = output.with_suffix(".txt")
            if not transcript.exists():
                raise RuntimeError("whisper-cli did not create a transcript")
            return transcript.read_text(encoding="utf-8").strip()

    @classmethod
    def normalize(cls, text: str) -> str:
        value = " ".join(text.strip().split())
        for pattern, replacement in cls._phrase_replacements:
            value = re.sub(pattern, replacement, value, flags=re.IGNORECASE)
        for memory in reversed(memory_service.long_term()):
            metadata = dict(memory.metadata or {})
            if metadata.get("memory_type") != "asr_correction":
                continue
            heard = str(metadata.get("heard") or "").strip()
            correct = str(metadata.get("correct") or "").strip()
            if heard and correct:
                value = re.sub(re.escape(heard), correct, value, flags=re.IGNORECASE)
        return " ".join(value.split())

    @classmethod
    def _select_candidate(cls, candidates: list[dict[str, str]]) -> dict[str, str]:
        if len(candidates) == 1:
            return candidates[0]
        return max(
            candidates,
            key=lambda item: (
                cls._quality(item["text"]),
                sum(
                    SequenceMatcher(None, item["text"].lower(), other["text"].lower()).ratio()
                    for other in candidates
                    if other is not item
                ),
                item["provider"] == "typhoon",
            ),
        )

    @staticmethod
    def _candidate_agreement(candidates: list[dict[str, str]]) -> float:
        if len(candidates) < 2:
            return 1.0
        scores = [
            SequenceMatcher(None, left["text"].lower(), right["text"].lower()).ratio()
            for index, left in enumerate(candidates)
            for right in candidates[index + 1:]
        ]
        return max(scores, default=1.0)

    @staticmethod
    def _quality(text: str) -> tuple[int, int, int]:
        replacement_marks = text.count("�")
        cjk_contamination = len(re.findall(r"[\u3400-\u9FFF]", text))
        thai_or_latin = len(re.findall(r"[A-Za-z\u0E00-\u0E7F]", text))
        # Command words are not evidence that a transcript matches the audio.
        # Prefer clean supported scripts, then let provider agreement and the
        # deterministic provider tie-break decide between otherwise valid text.
        return (-replacement_marks, -cjk_contamination, thai_or_latin)

    @staticmethod
    def _quality_confidence(text: str) -> float:
        compact = "".join(text.split())
        if not compact:
            return 0.0
        score = 0.9
        if len(compact) < 3:
            score -= 0.35
        if "�" in text:
            score -= 0.45
        if re.search(r"[\u3400-\u9FFF]", text):
            score -= 0.4
        if not re.search(r"[A-Za-z\u0E00-\u0E7F]", text):
            score -= 0.55
        if len(text) > 220:
            score -= 0.2
        words = re.findall(r"[A-Za-z\u0E00-\u0E7F]+", text.lower())
        if len(words) >= 5 and len(set(words)) / len(words) < 0.45:
            score -= 0.25
        if re.search(r"(?:^|\s)(.)\1{4,}(?:\s|$)", text):
            score -= 0.2
        return max(0.0, min(1.0, score))

    @staticmethod
    def _needs_verification(text: str) -> bool:
        compact = "".join(text.split())
        has_cjk = bool(re.search(r"[\u3400-\u9FFF]", text))
        has_supported_script = bool(re.search(r"[A-Za-z\u0E00-\u0E7F]", text))
        suspicious_code_switch = bool(re.search(
            r"ลิมิก|รีมิก|ออฟฟิเชียล|สปอติฟ|ดิสคอ|ยูทูปมิวซิก|วีเอสโค|กูเกิ้ลโคม|กูเกิลโคม",
            text,
            re.IGNORECASE,
        ))
        return len(compact) < 3 or has_cjk or not has_supported_script or suspicious_code_switch


asr_service = ASRService()
