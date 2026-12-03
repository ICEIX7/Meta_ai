"""Offline multilingual Qwen transcription with language-scoped Thai review."""
import asyncio
import json
from pathlib import Path
import re
import unicodedata

from app.voice.mlx_asr import MLXASR

MANIFEST = Path(__file__).resolve().parents[2] / "local-dual-asr.json"


def configuration():
    if MANIFEST.stat().st_size > 4096:
        raise ValueError("Invalid local ASR manifest")
    data = json.loads(MANIFEST.read_text())
    if data.get("enabled") is not True:
        raise ValueError("Dual ASR disabled")
    for key in ("primary_python", "primary_model", "review_python", "review_model"):
        path = Path(data[key])
        if not path.is_absolute() or not path.exists():
            raise ValueError("Local ASR assets missing")
    if not (Path(data["review_model"]) / "config.json").is_file():
        raise ValueError("Review model missing")
    return data


def needs_review(text):
    return (not text.strip() or bool(re.search(
        r"[A-Za-z0-9๐-๙]|ไม่|อย่า|ห้าม|ชื่อ|ศิลปิน|เปิด|ปิด|หยุด|ลบ|ส่ง|โอน|ตั้ง|เพิ่ม|ลด|บันทึก|ติดตั้ง|แก้|เลข|เวลา|ราคา|ศูนย์|หนึ่ง|สอง|สาม|สี่|ห้า|หก|เจ็ด|แปด|เก้า|สิบ|ร้อย|พัน|หมื่น|แสน|ล้าน", text)))


def same_words(left, right):
    def normalize(text):
        value = unicodedata.normalize("NFC", text).casefold().translate(str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789"))
        value = re.sub(r"[.!?。！？]+$", "", value.strip())
        value = re.sub(r"\s+", " ", value)
        return re.sub(r"(?<![a-z0-9])\s+|\s+(?![a-z0-9])", "", value)
    return bool(left.strip() and right.strip()) and normalize(left) == normalize(right)


class LocalRuntime(MLXASR):
    def __init__(self, role):
        super().__init__()
        self.role = role
        self.worker_name = "typhoon_local_worker.py" if role == "primary" else "mlx_worker.py"

    def idle_seconds(self, settings):
        seconds = super().idle_seconds(settings)
        return min(seconds, 15) if self.role == 'primary' else seconds

    def runtime_paths(self, settings):
        config = configuration()
        return Path(config[f"{self.role}_python"]), Path(config[f"{self.role}_model"])

    def available(self, settings):
        try:
            self.runtime_paths(settings)
            return True
        except (OSError, ValueError, TypeError, KeyError):
            return False


class LocalASRPair:
    def __init__(self):
        self.primary = LocalRuntime("primary")
        self.review = LocalRuntime("review")
        self.lock = asyncio.Lock()

    def available(self, settings):
        return settings.local_asr_pair_enabled and self.primary.available(settings) and self.review.available(settings)

    async def close(self):
        await self.primary.close()
        await self.review.close()

    async def transcribe(self, audio, settings):
        if self.lock.locked():
            raise RuntimeError("Local ASR is busy; finish the previous recording first")
        async with self.lock:
            # The multilingual model owns spelling; a Thai-only model cannot
            # veto English words merely because it emits a transliteration.
            text = await self.review.transcribe(audio, settings)
            candidates = [{"provider": "qwen3-asr-1.7b-local", "text": text}]
            checked = bool(re.search(r"[\u0E00-\u0E7F]", text)) and not re.search(r"[A-Za-z]", text) and needs_review(text)
            agreed = True
            fields = []
            if checked:
                try:
                    alternative = await self.primary.transcribe(audio, settings)
                    candidates.append({"provider": "typhoon-local-review", "text": alternative})
                    from app.voice.critical_words import critical_disagreement
                    fields = critical_disagreement(text, alternative)
                    agreed = bool(text.strip() and alternative.strip()) and not fields
                except Exception:
                    agreed = False
            return {"text": text, "candidates": candidates, "crosscheck_completed": checked and len(candidates) == 2,
                    "critical_disagreement": fields, "comparison_scope": "critical_text_fields_not_forced_alignment",
                    "local_review_required": checked and not agreed, "local_audio": True,
                    "review_scope": "thai_only" if checked else "multilingual_single_model",
                    "model": "qwen3-asr-1.7b+typhoon-thai-review", "provider": "qwen3-asr-1.7b-local"}


local_asr_pair = LocalASRPair()
