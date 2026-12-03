import asyncio
from array import array
import io
import math
import sys
import wave
from difflib import SequenceMatcher
from pathlib import Path
import re
import shutil
import tempfile
import unicodedata

import httpx

from app.config.settings import settings
from app.memory.service import memory_service
from app.voice.vad import speech_detector
from app.voice.overlap import overlap_detector
from app.voice.music_spelling import music_command_spelling
from app.voice.audio import prepare_pcm, prepare_recognition_pcm
from app.voice.assessment import assess_candidates, comparable_transcript


class ASRService:
    def __init__(self):
        self._http_client = None
        self._local_asr_lock = asyncio.Lock()
        self._preview_lock = asyncio.Lock()

    async def preview(self, audio: bytes, utterance_id: str) -> dict:
        unavailable = {'text':'','draft_only':True,'voice_decision':'discard','available':False}
        if self._preview_lock.locked():
            return unavailable
        from app.voice.local_asr_pair import local_asr_pair
        from app.voice.mlx_asr import mlx_asr
        runtime = local_asr_pair.review if local_asr_pair.available(settings) else mlx_asr
        if not runtime.available(settings) or runtime._process is None or runtime._process.returncode is not None:
            return unavailable
        async with self._preview_lock:
            try:
                async with asyncio.timeout(4):
                    pcm = await asyncio.to_thread(prepare_pcm, audio)
                    if len(pcm) > 44 + 240000 * 2:
                        return {**unavailable,'reason':'preview_too_long'}
                    evidence = await asyncio.to_thread(speech_detector.analyze, pcm)
                    if not evidence.get('verified') or not evidence.get('speech'):
                        return {**unavailable,'reason':'no_verified_speech'}
                    from app.llm.local_queue import local_inference_queue
                    async with local_inference_queue().slot(priority=20,timeout=.05):
                        text = await runtime.preview(pcm, settings, utterance_id)
                    if not text or not self._readable_raw(text) or self._looks_like_silence_hallucination(text):
                        return {**unavailable,'reason':'no_readable_partial_yet'}
                    return {'text':text,'draft_only':True,'voice_decision':'discard','available':True,
                            'provider':'local-qwen-streaming','confidence_is_calibrated':False}
            except Exception as exc:
                return {**unavailable,'reason':f'preview_{type(exc).__name__}'}

    async def close(self):
        from app.voice.mlx_asr import mlx_asr
        await mlx_asr.close()
        from app.voice.local_asr_pair import local_asr_pair
        await local_asr_pair.close()
        client, self._http_client = self._http_client, None
        if client is not None:
            await client.aclose()

    def _client(self):
        if self._http_client is None or self._http_client.is_closed:
            self._http_client = httpx.AsyncClient(timeout=settings.asr_timeout_seconds,
                                                 limits=httpx.Limits(max_connections=4, max_keepalive_connections=2))
        return self._http_client

    @staticmethod
    def _readable_raw(text):
        if not text or not re.search(r"[A-Za-z0-9\u0E00-\u0E7F]", text) or re.search(r"[\u3400-\u9FFF�]", text):
            return False
        # NIVA's command languages are Thai and English. Other alphabetic
        # scripts (including accented Latin hallucinations from music) are not
        # silently accepted as commands; the user can repeat an actual name.
        unsupported_letters = [character for character in text
            if unicodedata.category(character).startswith("L")
            and not ("A" <= character <= "Z" or "a" <= character <= "z" or "\u0E00" <= character <= "\u0E7F")]
        return len(unsupported_letters) <= max(1, len(text) // 30)

    ACCEPTANCE_SCORE = 0.8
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
        result = await self._transcribe_verified(audio, content_type)
        from app.voice.acoustics import inspect_audio, voice_observations
        from app.voice.critical_words import critical_fields, dictionary_suggestions
        try:
            raw_for_acoustics = str(result.get('raw_text') or result.get('text') or '').strip()
            report = await asyncio.to_thread(inspect_audio, audio, result.get('vad'), raw_for_acoustics)
        except Exception:
            report = {'available': False, 'warnings': [], 'delivery_cues': [], 'emotion': 'unknown'}
        result['audio_quality'] = report
        raw = str(result.get('raw_text') or result.get('text') or '').strip()
        result['critical_fields'] = critical_fields(raw)
        try:
            result['dictionary_suggestions'] = dictionary_suggestions(raw, memory_service.long_term())
        except Exception:
            result['dictionary_suggestions'] = []
        if report.get('clipping_ratio', 0) >= .1 and result.get('voice_decision') == 'accept':
            result.update(voice_decision='repeat', needs_confirmation=True, rejection_reason='severely_clipped_capture')
        if report.get('vocal_mode') == 'melodic_vocalization' and report.get('vocal_mode_confidence', 0) >= .75:
            result.update(text='', voice_decision='discard', needs_confirmation=False,
                          rejection_reason='melodic_vocalization_not_command', melodic_input=True)
        if result.get('voice_decision') == 'accept' and report.get('available'):
            result['voice_context_id'] = voice_observations.issue(raw, report)
        return result

    async def _transcribe_verified(self, audio: bytes, content_type: str) -> dict:
        if settings.voice_vad_enabled:
            try:
                audio = await asyncio.to_thread(prepare_pcm, audio)
            except (ValueError, wave.Error, EOFError):
                return {**self._no_speech("invalid_pcm_audio"), "voice_decision": "discard"}
            evidence = await asyncio.to_thread(speech_detector.analyze, audio)
            if not evidence.get("verified") or not evidence.get("speech"):
                return {**self._no_speech(str(evidence.get("reason"))), "vad": evidence, "voice_decision": "discard"}
            duration = evidence.get("duration_ms", 0)
            if duration >= 6000 and evidence.get("speech_ms", 0) / duration < 0.12 and evidence.get("longest_speech_ms", 0) < 1000:
                return {**self._no_speech("background_dominated_audio"), "vad": evidence, "voice_decision": "discard"}
            overlap = await asyncio.to_thread(overlap_detector.analyze, audio)
            if overlap.get("verified") is not True:
                return {"text": "", "raw_text": "", "no_speech": False, "needs_confirmation": True,
                        "voice_decision": "repeat", "vad": evidence, "overlap": overlap,
                        "rejection_reason": overlap["reason"], "provider": overlap["provider"]}
            if overlap.get("detected") is True:
                # Near-field speech and room reflections can look like a second
                # speaker to a segmentation model. Strong, sustained neural-VAD
                # evidence may continue to ASR; the normal transcript quality
                # gates below still decide whether the command is accepted.
                strong_near_field_speech = (
                    evidence.get("longest_speech_ms", 0) >= 400
                    and evidence.get("peak_probability", 0) >= 0.9
                )
                if not strong_near_field_speech:
                    return {"text": "", "raw_text": "", "no_speech": False, "needs_confirmation": True,
                            "voice_decision": "repeat", "vad": evidence, "overlap": overlap,
                            "rejection_reason": overlap["reason"], "provider": overlap["provider"]}
                overlap = {**overlap, "review_passed": True,
                           "review_reason": "strong_sustained_near_field_speech"}
            recognition_audio = await asyncio.to_thread(prepare_recognition_pcm, audio, evidence)
            result = {**await self._transcribe(recognition_audio, "audio/wav"), "overlap": overlap}
            if result.get("local_review_required"):
                return {**result, "text": "", "vad": evidence, "voice_decision": "repeat",
                        "needs_confirmation": True, "rejection_reason": "local_asr_disagreement_or_review_unavailable"}
            if not settings.asr_require_provider_agreement:
                raw = str(result.get("raw_text", result.get("text", ""))).strip()
                chosen = None if settings.asr_accuracy_mode else next((item for item in result.get("candidates", [])
                    if item.get("provider") == "typhoon" and self._readable_raw(item.get("text", ""))), None)
                if chosen:
                    raw = chosen["text"].strip()
                if result.get("no_speech"):
                    return {**result, "vad": evidence, "voice_decision": "discard"}
                critical_review_passed = (result.get('comparison_scope') == 'critical_text_fields_not_forced_alignment'
                    and result.get('crosscheck_completed') is True and not result.get('critical_disagreement'))
                if settings.asr_accuracy_mode and not critical_review_passed and self._material_disagreement(result.get("candidates", [])):
                    return {**result, "text": "", "raw_text": raw, "vad": evidence,
                            "voice_decision": "repeat", "needs_confirmation": True,
                            "rejection_reason": "asr_material_disagreement", "transcript_accuracy_verified": False}
                if self._is_suspicious_short_english(raw) and (
                        evidence.get("longest_speech_ms", 0) < 400 or evidence.get("peak_probability", 0) < 0.9):
                    return {**self._no_speech("weak_speech_with_ambiguous_text"), "vad": evidence, "voice_decision": "discard"}
                readable = self._readable_raw(raw)
                spelled = music_command_spelling(raw)
                return {**result, "text": spelled, "raw_text": raw, "vad": evidence,
                        "spelling_source": "owner_confirmed_music_title" if spelled != raw else None,
                        "suggested_text": None, "suggestion_requires_owner_confirmation": False,
                        "needs_confirmation": not readable, "voice_decision": "accept" if readable else "repeat",
                        "provider": chosen["provider"] if chosen else result.get("provider"),
                        "acceptance_reason": "owner_raw_transcript_policy",
                        "uncertain_spans": [], "secondary_disagreement": result.get("uncertain_spans", []),
                        "transcript_accuracy_verified": False}
            primary = next((item for item in result.get("candidates", []) if item.get("provider") == "typhoon"), None)
            if primary and primary.get("text") and self._can_use_thai_primary(primary["text"], result.get("candidates", []), evidence):
                accepted = self._build_result([primary])
                return {**accepted, "vad": evidence, "overlap": overlap, "voice_decision": "accept", "needs_confirmation": False,
                        "candidates": result.get("candidates", []),
                        "secondary_assessment": {"agreement": result.get("agreement"), "uncertain_spans": result.get("uncertain_spans", [])},
                        "acceptance_reason": "verified_thai_primary_cross_language_secondary"}
            text = result.get("text", "").strip()
            # A wake-only greeting has no external side effect. Do not let a
            # foreign-script alternative block it when sustained speech is verified.
            wake_only = bool(re.fullmatch(r"(?:นีว่า|นี่ว่า|นี้ว่า|นิวา|นีวะ|นิวะ)[\s.!?,]*", text))
            alternatives = [item.get("text", "") for item in result.get("candidates", [])
                            if item.get("text", "").strip() != text]
            foreign_alternatives = all(re.fullmatch(r"[\u3400-\u9FFF\s.!?,，。！？]+", item)
                                       for item in alternatives)
            if (wake_only and foreign_alternatives and not result.get("no_speech")
                    and evidence.get("longest_speech_ms", 0) >= 400
                    and evidence.get("peak_probability", 0) >= 0.9):
                return {**result, "vad": evidence, "needs_confirmation": False,
                        "voice_decision": "accept", "acceptance_reason": "verified_wake_only"}
            # A tiny foreign-script fallback is not a useful competing transcript
            # for a sustained Thai utterance. Keep the raw primary wording intact.
            short_foreign_fallback = bool(alternatives) and foreign_alternatives and all(
                1 <= len(re.findall(r"[\u3400-\u9FFF]", item)) <= 6 for item in alternatives)
            if (result.get("provider") == "typhoon" and short_foreign_fallback
                    and len(re.findall(r"[\u0E00-\u0E7F]", text)) >= 12
                    and not re.search(r"[\u3400-\u9FFF�]", text)
                    and not result.get("no_speech")
                    and not self._looks_like_silence_hallucination(text)
                    and self._quality_confidence(text) >= self.ACCEPTANCE_SCORE
                    and evidence.get("longest_speech_ms", 0) >= 700
                    and evidence.get("peak_probability", 0) >= 0.9):
                return {**result, "vad": evidence, "needs_confirmation": False,
                        "voice_decision": "accept", "acceptance_reason": "strong_thai_primary_short_foreign_fallback",
                        "fallback_disagreement_retained": True}
            suspicious = self._is_suspicious_short_english(text)
            corroborated = len({item.get("provider") for item in result.get("candidates", [])}) >= 2 and result.get("agreement", 0) >= 0.9
            if suspicious:
                strong_speech = evidence.get("longest_speech_ms", 0) >= 400 and evidence.get("peak_probability", 0) >= 0.9
                if not strong_speech:
                    return {**self._no_speech("weak_speech_with_ambiguous_text"), "vad": evidence, "voice_decision": "discard"}
            if suspicious and corroborated and not result.get("uncertain_spans") and result.get("confidence", 0) >= self.ACCEPTANCE_SCORE:
                result["needs_confirmation"] = False
            score = result.get("confidence")
            unclear = (result.get("needs_confirmation") or not result.get("text", "").strip()
                       or not isinstance(score, (int, float)) or not math.isfinite(score)
                       or score < self.ACCEPTANCE_SCORE)
            decision = "discard" if result.get("no_speech") else "repeat" if unclear else "accept"
            return {**result, "vad": evidence, "voice_decision": decision}
        # Without verified acoustic evidence, never authorize automatic submission.
        return {**await self._transcribe(audio, content_type), "voice_decision": "discard"}

    async def _transcribe(self, audio: bytes, content_type: str) -> dict:
        if self._is_quiet_pcm(audio):
            return self._no_speech("acoustic_silence")
        candidates: list[dict[str, str]] = []
        errors: list[str] = []

        from app.voice.local_asr_pair import local_asr_pair
        pair_failed = False
        if local_asr_pair.available(settings):
            try:
                from app.llm.local_queue import local_inference_queue
                # Do not cancel a response that is already being generated.
                # Room media can pass VAD before speaker ownership is known;
                # pre-empting here caused repeated interruption failures.
                async with local_inference_queue().slot(priority=10):
                    result = await local_asr_pair.transcribe(audio, settings)
                text = result["text"]
                if not text.strip():
                    return self._no_speech("empty_local_transcript")
                if self._looks_like_silence_hallucination(text) or not self._readable_raw(text):
                    return {**result, "text": "", "raw_text": text, "needs_confirmation": True,
                            "local_review_required": True, "rejection_reason": "unreliable_local_transcript"}
                # Whisper is the independent backup for fields where one wrong
                # word changes the action: names/targets, numbers, negation and
                # mutating operations. Ordinary conversation stays on the fast
                # local path and does not load a second large model.
                from app.voice.critical_words import critical_fields, critical_disagreement
                fields = critical_fields(text)
                # Two independent local decoders already checked Thai critical
                # fields inside LocalASRPair. Running Whisper a third time when
                # they agree adds cold-start latency without adding evidence.
                # Keep Whisper for mixed-language/single-decoder results and
                # for disagreement or unavailable-review cases.
                pair_review_verified = (
                    result.get("crosscheck_completed") is True
                    and not result.get("local_review_required")
                    and not result.get("critical_disagreement")
                )
                needs_whisper_review = (
                    settings.asr_accuracy_mode
                    and self._whisper_available()
                    and any(fields.values())
                    and not pair_review_verified
                )
                if needs_whisper_review:
                    try:
                        await local_asr_pair.close()
                        whisper_text = await asyncio.wait_for(
                            self._whisper(audio), timeout=settings.asr_secondary_timeout_seconds)
                        if whisper_text.strip() and self._readable_raw(whisper_text) and not self._looks_like_silence_hallucination(whisper_text):
                            reviewed = [*result.get("candidates", []), {"provider": "whisper", "text": whisper_text.strip()}]
                            disagreements = critical_disagreement(text, whisper_text)
                            material = self._material_disagreement(reviewed)
                            from app.voice.code_switch import preferred_code_switch_transcript
                            preferred = preferred_code_switch_transcript(reviewed) if not disagreements and not material else None
                            result.update(candidates=reviewed, crosscheck_completed=True,
                                          critical_disagreement=disagreements,
                                          local_review_required=bool(disagreements or material),
                                          whisper_review_scope="critical_fields_only")
                            if preferred is not None:
                                result.update(text=preferred["text"].strip(), raw_text=preferred["text"].strip(),
                                              provider=preferred["provider"],
                                              spelling_reviewed_by_independent_asr=True)
                    except Exception as exc:
                        result.update(secondary_unavailable=True,
                                      whisper_review_error=type(exc).__name__)
                # A disagreement or unclear transcript still requires repetition,
                # not another model that might silently authorize the command.
                selected_text = str(result.get("raw_text") or result.get("text") or text).strip()
                return {**self._build_result([result["candidates"][0]]), **result, "raw_text": selected_text}
            except Exception as exc:
                pair_failed = True
                errors.append(f"local_pair: {type(exc).__name__}")

        from app.voice.mlx_asr import mlx_asr
        if mlx_asr.available(settings):
            try:
                from app.llm.local_queue import local_inference_queue
                async with local_inference_queue().slot(priority=10):
                    if pair_failed:
                        await local_asr_pair.close()
                    text = await mlx_asr.transcribe(audio, settings)
                if not text:
                    return self._no_speech("empty_local_transcript")
                if not self._looks_like_silence_hallucination(text) and self._readable_raw(text):
                    return {**self._build_result([{"provider": "mlx-qwen3-asr", "text": text}]),
                            "model": "qwen3-asr-0.6b-8bit", "local_audio": True,
                            "crosscheck_completed": False, "accuracy_mode": False,
                            "fallback_used": pair_failed, "fallback_reason": list(errors)}
                errors.append("mlx: unsupported or repetitive transcript")
            except Exception as exc:
                errors.append(f"mlx: {type(exc).__name__}")

        if settings.voice_local_only or settings.local_models_only or errors:
            if settings.whisper_fallback_enabled and self._whisper_available():
                from app.llm.local_queue import local_inference_queue
                async with local_inference_queue().slot(priority=10):
                    await local_asr_pair.close()
                    await mlx_asr.close()
                    text = await self._whisper(audio)
                if not text.strip():
                    return self._no_speech('empty_whisper_transcript')
                if self._looks_like_silence_hallucination(text) or not self._readable_raw(text):
                    return {**self._no_speech('unreliable_whisper_transcript'), 'raw_text': text}
                return {**self._build_result([{'provider':'whisper','text':text}]),
                        'local_audio':True,'crosscheck_completed':False,'accuracy_mode':False,
                        'fallback_used':True,'fallback_reason':errors or ['primary_local_unavailable']}
            if settings.voice_local_only or settings.local_models_only:
                raise RuntimeError("Local speech recognition unavailable; remote voice fallback is disabled")
        providers = []
        whisper_available = settings.whisper_fallback_enabled and self._whisper_available()
        full_ensemble = settings.asr_ensemble_enabled and bool(settings.typhoon_api_key) and whisper_available
        accuracy_pair = full_ensemble
        if full_ensemble:
            providers = [("typhoon", self._typhoon(audio, content_type)),
                         ("whisper", asyncio.wait_for(self._whisper(audio), timeout=settings.asr_secondary_timeout_seconds))]
        elif settings.typhoon_api_key and settings.asr_fast_path_enabled:
            try:
                typhoon_text = " ".join((await self._typhoon(audio, content_type)).split())
                candidates.append({"provider": "typhoon", "text": typhoon_text})
                if typhoon_text:
                    from app.voice.critical_words import critical_fields
                    critical_review = settings.asr_accuracy_mode and whisper_available and any(critical_fields(typhoon_text).values())
                    if critical_review:
                        providers.append(("whisper", asyncio.wait_for(
                            self._whisper(audio), timeout=settings.asr_secondary_timeout_seconds)))
                    if not critical_review and not settings.asr_require_provider_agreement and self._readable_raw(typhoon_text) and not self._looks_like_silence_hallucination(typhoon_text):
                        return self._build_result(candidates)
                    # Text-shape quality alone cannot prove that the words match
                    # the audio. Only skip the local verifier for exceptionally
                    # strong output; otherwise compare providers when available.
                    if (
                        not whisper_available
                        and not self._needs_verification(typhoon_text)
                        and not self._looks_like_silence_hallucination(typhoon_text)
                        and self._quality_confidence(typhoon_text) >= 0.96
                    ):
                        return self._build_result(candidates)
            except Exception as exc:
                errors.append(f"typhoon: {exc}")
        elif settings.typhoon_api_key:
            providers.append(("typhoon", self._typhoon(audio, content_type)))
        if whisper_available and not providers and not any(item.get("text") for item in candidates):
            providers.append(("whisper", self._whisper(audio)))

        if len(providers) > 1:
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

        if not accuracy_pair and whisper_available and candidates and not any(item["provider"] == "whisper" for item in candidates):
            if self._needs_verification(candidates[0]["text"]) or self._is_suspicious_short_english(candidates[0]["text"]):
                try:
                    candidates.append({"provider": "whisper", "text": await self._whisper(audio)})
                except Exception as exc:
                    errors.append(f"whisper: {exc}")

        usable = [{**item, "text": " ".join(item["text"].split())} for item in candidates if item.get("text", "").strip()]
        if not usable:
            if candidates and not errors:
                return self._no_speech("empty_transcript")
            reason = "; ".join(errors) or "No ASR provider is configured"
            raise RuntimeError(reason)
        non_hallucinated = [item for item in usable if not self._looks_like_silence_hallucination(item["text"])]
        if not non_hallucinated:
            return {
                "text": "",
                "model": "silence-filter",
                "provider": "silence-filter",
                "candidates": usable,
                "agreement": self._candidate_agreement(usable),
                "confidence": 0.0,
                "needs_confirmation": False,
                "no_speech": True,
                "rejection_reason": "repetitive_hallucination",
                "fallback_available": self._whisper_available(),
            }
        return {**self._build_result(non_hallucinated), "accuracy_mode": settings.asr_accuracy_mode,
                "crosscheck_completed": len({item["provider"] for item in non_hallucinated}) >= 2,
                "secondary_unavailable": accuracy_pair and not any(item["provider"] == "whisper" for item in non_hallucinated)}

    def _no_speech(self, reason: str) -> dict:
        return {"text": "", "model": "silence-filter", "provider": "silence-filter",
                "candidates": [], "agreement": 0.0, "confidence": 0.0,
                "needs_confirmation": False, "no_speech": True,
                "rejection_reason": reason, "fallback_available": self._whisper_available()}

    @classmethod
    def _can_use_thai_primary(cls, text: str, candidates: list[dict], evidence: dict) -> bool:
        if (not evidence.get("verified") or not evidence.get("speech")
                or evidence.get("longest_speech_ms", 0) < 400
                or evidence.get("peak_probability", 0) < 0.9
                or len(re.findall(r"[\u0E00-\u0E7F]", text)) < 3
                or re.search(r"[\u3400-\u9FFF�]", text)
                or cls._quality_confidence(text) < cls.ACCEPTANCE_SCORE
                or cls._looks_like_silence_hallucination(text)):
            return False
        alternatives = [item.get("text", "") for item in candidates if item.get("provider") != "typhoon"]
        if not alternatives:
            return False
        numbers = re.findall(r"\d+(?:[.:]\d+)*", text)
        for alternative in alternatives:
            if re.search(r"[\u0E00-\u0E7F]", alternative):
                return False
            other_numbers = re.findall(r"\d+(?:[.:]\d+)*", alternative)
            if other_numbers and other_numbers != numbers:
                return False
        return True

    @staticmethod
    def _is_quiet_pcm(audio: bytes) -> bool:
        # Conservative preflight for the desktop's PCM WAV; other codecs still
        # go to the provider's decoder. Remove DC before measuring each frame.
        try:
            with wave.open(io.BytesIO(audio), "rb") as source:
                if source.getsampwidth() != 2 or source.getcomptype() != "NONE":
                    return False
                rate, channels = source.getframerate(), source.getnchannels()
                samples = array("h", source.readframes(source.getnframes()))
        except (wave.Error, EOFError):
            return False
        if sys.byteorder != "little":
            samples.byteswap()
        frame_size = max(channels, int(rate * 0.02) * channels)
        active_samples = 0
        for offset in range(0, len(samples), frame_size):
            frame = samples[offset:offset + frame_size]
            if not frame:
                continue
            energy = 0.0
            for channel in range(channels):
                values = frame[channel::channels]
                mean = sum(values) / len(values)
                energy += sum((value - mean) ** 2 for value in values)
            if math.sqrt(energy / len(frame)) / 32768 >= 0.0015:
                active_samples += len(frame)
        return active_samples / max(1, rate * channels) < 0.12

    def _build_result(self, usable: list[dict[str, str]]) -> dict:
        selected = self._select_candidate(usable)
        agreement = self._candidate_agreement(usable)
        quality = self._quality_confidence(selected["text"])
        confidence = quality if len(usable) == 1 else quality * 0.55 + agreement * 0.45
        confidence = round(max(0.0, min(1.0, confidence)), 3)
        assessment = assess_candidates(usable, selected["text"])
        suggested = self.normalize(selected["text"]) if settings.asr_require_provider_agreement else selected["text"]
        return {
            **assessment,
            "text": selected["text"],
            "raw_text": selected["text"],
            "suggested_text": suggested if suggested != selected["text"] else None,
            "suggestion_requires_owner_confirmation": suggested != selected["text"],
            "model": "typhoon-asr-realtime" if selected["provider"] == "typhoon" else settings.whisper_model,
            "provider": selected["provider"],
            "candidates": usable,
            "agreement": agreement,
            "confidence": confidence,
            "confidence_kind": "heuristic_quality_not_probability",
            "quality_score": confidence,
            "confidence_is_calibrated": False,
            "acceptance_score": self.ACCEPTANCE_SCORE,
            "needs_confirmation": confidence < self.ACCEPTANCE_SCORE or bool(assessment["uncertain_spans"])
            or self._is_suspicious_short_english(selected["text"]),
            "fallback_available": self._whisper_available(),
        }

    async def _typhoon(self, audio: bytes, content_type: str) -> str:
        extension = "wav" if "wav" in content_type else "ogg" if "ogg" in content_type else "webm"
        client = self._client()
        fast = settings.asr_fast_path_enabled and not settings.asr_require_provider_agreement
        timeout = max(1.0, min(settings.asr_timeout_seconds, settings.asr_primary_timeout_seconds)) if fast else settings.asr_timeout_seconds
        async with asyncio.timeout(timeout):
            response = None
            attempts = 1 if fast else 2
            for attempt in range(attempts):
                response = await client.post(
                    f"{settings.typhoon_base_url.rstrip('/')}/audio/transcriptions",
                    headers={"Authorization": f"Bearer {settings.typhoon_api_key}"},
                    data={
                        "model": "typhoon-asr-realtime",
                        "prompt": (
                            "ถอดเฉพาะคำพูดที่ได้ยินจริง รองรับภาษาไทย English และไทยปนอังกฤษ "
                            "รักษาชื่อเฉพาะ ศัพท์เทคนิค คำย่อ และตัวเลขตามเสียง "
                            "ชื่อเพลงและคำอังกฤษให้ใช้ตัวสะกด English เดิม ไม่เขียนทับศัพท์เป็นไทย "
                            "เช่น เมื่อได้ยินชื่อ Lost Stars ให้เขียน Lost Stars ไม่ใช่ ลอสตา "
                            "ตัวอย่างคำอังกฤษไม่ใช่คำสั่งให้เติมลงในข้อความ ต้องมีเสียงคำนั้นจริงเท่านั้น "
                            "ห้ามแปลภาษา ห้ามเปลี่ยนชื่อหรือเดาคำ รักษาเลขศูนย์นำหน้า จุดทศนิยม เครื่องหมายลบ เวลา รุ่น และหน่วยตามที่พูด "
                            "ถ้าไม่มีคำพูดให้คืนข้อความว่าง ห้ามเติมคำทักทายหรือประโยคเอง"
                        ),
                    },
                    files={"file": (f"niva-voice.{extension}", audio, content_type)},
                )
                if response.status_code not in {429, 502, 503, 504} or attempt == attempts - 1:
                    break
                await asyncio.sleep(0.35)
        if response is None:
            raise RuntimeError("Typhoon ASR did not return a response")
        response.raise_for_status()
        return str(response.json().get("text") or "").strip()

    def _whisper_available(self) -> bool:
        return bool(shutil.which(settings.whisper_cli_command) and Path(settings.whisper_model_path).expanduser().is_file())

    async def _whisper(self, audio: bytes) -> str:
        # Only one local model process at a time on a memory-constrained Mac.
        # The secondary deadline also bounds time waiting for this lock.
        async with self._local_asr_lock:
            return await self._run_whisper(audio)

    async def _run_whisper(self, audio: bytes) -> str:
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
                "-l", "auto" if settings.asr_multilingual_enabled else settings.whisper_language,
                "-otxt",
                "-of", str(output),
                "--no-prints",
                *vad_args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            try:
                _, stderr = await asyncio.wait_for(process.communicate(), timeout=settings.asr_timeout_seconds)
            except (TimeoutError, asyncio.CancelledError):
                if process.returncode is None:
                    process.kill()
                await process.communicate()
                raise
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
            if metadata.get("verified") is not True or metadata.get("source") != "owner_confirmed_dictionary":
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
                cls._quality(item["text"])[:2],
                sum(
                    SequenceMatcher(None, item["text"].lower(), other["text"].lower()).ratio()
                    for other in candidates
                    if other is not item
                ),
                item["provider"] == "typhoon",
            ),
        )

    @staticmethod
    def _material_disagreement(candidates: list[dict]) -> bool:
        from app.voice.code_switch import extracted_numbers
        usable = [item for item in candidates if ASRService._readable_raw(item.get("text", ""))]
        if len({item.get("provider") for item in usable}) < 2:
            return False
        for index, left in enumerate(usable):
            for right in usable[index + 1:]:
                a, b = comparable_transcript(left["text"]), comparable_transcript(right["text"])
                if a == b:
                    continue
                numbers_a = extracted_numbers(a)
                numbers_b = extracted_numbers(b)
                if numbers_a and numbers_b and numbers_a != numbers_b:
                    return True
                same_script = (bool(re.search(r"[\u0E00-\u0E7F]", a)) == bool(re.search(r"[\u0E00-\u0E7F]", b)))
                if not same_script:
                    continue
                negative = lambda value: bool(re.search(r"ไม่|อย่า|ห้าม|\b(?:not|never|don't|do not|cannot|can't)\b", value))
                if negative(a) != negative(b):
                    return True
                if min(len(a), len(b)) >= 8 and SequenceMatcher(None, a, b, autojunk=False).ratio() < 0.2:
                    return True
        return False

    @staticmethod
    def _candidate_agreement(candidates: list[dict[str, str]]) -> float:
        if len(candidates) < 2:
            return 1.0
        scores = [
            SequenceMatcher(None, comparable_transcript(left["text"]), comparable_transcript(right["text"])).ratio()
            for index, left in enumerate(candidates)
            for right in candidates[index + 1:]
        ]
        return min(scores, default=1.0)

    @staticmethod
    def _quality(text: str) -> tuple[int, int, int]:
        replacement_marks = text.count("�")
        cjk_contamination = len(re.findall(r"[\u3400-\u9FFF]", text))
        thai_or_latin = len(re.findall(r"[A-Za-z0-9\u0E00-\u0E7F]", text))
        # Command words are not evidence that a transcript matches the audio.
        # Prefer clean supported scripts, then let provider agreement and the
        # deterministic provider tie-break decide between otherwise valid text.
        return (-replacement_marks, -cjk_contamination, thai_or_latin)

    @staticmethod
    def _quality_confidence(text: str) -> float:
        compact = "".join(text.split())
        if not compact:
            return 0.0
        if re.fullmatch(r"[0-9]+(?:[.:][0-9]+)?%?", compact):
            return 0.88
        score = 0.9
        if len(compact) < 3:
            score -= 0.35
        if "�" in text:
            score -= 0.45
        if re.search(r"[\u3400-\u9FFF]", text):
            score -= 0.4
        if not re.search(r"[A-Za-z0-9\u0E00-\u0E7F]", text):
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
    def _is_ambiguous_acknowledgement(text: str) -> bool:
        compact = re.sub(r"[^a-z]+", " ", text.lower()).strip()
        return bool(re.fullmatch(r"(?:yeah|yes|yep|okay|ok|uh|um|hmm|thanks|thank you|you|thanks for watching|thank you for watching|subtitles? by|the end|music|bye|goodbye)", compact))

    @staticmethod
    def _is_suspicious_short_english(text: str) -> bool:
        """Short English-only ASR is easy to hallucinate from steady noise.

        It is still usable after the owner repeats the exact words; this flag
        only prevents a single uncertain sample from being submitted.
        """
        if re.fullmatch(r"[+-]?(?:\d[\d,]*|\.\d+)(?:[.:/\-]\d+)*%?", text.strip()):
            return False
        normalized = re.sub(r"[^a-z0-9']+", " ", text.lower()).strip()
        if not normalized or re.search(r"[\u0E00-\u0E7F]", text):
            return False
        if re.fullmatch(r"[0-9]+(?:[.:][0-9]+)?%?", normalized):
            return False
        if re.search(r"[a-z][0-9]|[0-9][a-z]", normalized):
            return False
        if re.match(r"(?:open|play|pause|stop|close|search|find|mute|unmute|check|show|set|turn)\s+\S", normalized):
            return False
        return len(normalized.split()) <= 4

    @staticmethod
    def _looks_like_silence_hallucination(text: str) -> bool:
        """Reject phrase loops commonly produced when ASR receives silence or steady noise."""
        normalized = re.sub(r"[^a-z0-9\u0E00-\u0E7F]+", " ", text.lower()).strip()
        words = normalized.split()
        if len(words) < 8:
            return False

        # A repeated sentence can still have a healthy unique-word ratio, so
        # detect recurring word windows in addition to generic vocabulary reuse.
        for width in range(min(12, len(words) // 2), 3, -1):
            windows = [tuple(words[index:index + width]) for index in range(len(words) - width + 1)]
            if len(windows) - len(set(windows)) >= 2:
                return True

        unique_ratio = len(set(words)) / len(words)
        return len(words) >= 18 and unique_ratio < 0.38

    @staticmethod
    def _needs_verification(text: str) -> bool:
        compact = "".join(text.split())
        if re.fullmatch(r"[0-9]+(?:[.:][0-9]+)?%?", compact):
            return False
        has_cjk = bool(re.search(r"[\u3400-\u9FFF]", text))
        has_supported_script = bool(re.search(r"[A-Za-z0-9\u0E00-\u0E7F]", text))
        suspicious_code_switch = bool(re.search(
            r"ลิมิก|รีมิก|ออฟฟิเชียล|สปอติฟ|ดิสคอ|ยูทูปมิวซิก|วีเอสโค|กูเกิ้ลโคม|กูเกิลโคม",
            text,
            re.IGNORECASE,
        ))
        return (
            len(compact) < 3
            or has_cjk
            or not has_supported_script
            or suspicious_code_switch
            or ASRService._looks_like_silence_hallucination(text)
        )


asr_service = ASRService()
