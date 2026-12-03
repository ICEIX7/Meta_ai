"""Single-owner local experimental audio chat, isolated from command routing."""
import asyncio
import base64
import json
import os
from pathlib import Path
import secrets
import signal
import tempfile
import time


MANIFEST = Path(__file__).resolve().parents[2] / "local-native-audio.json"


class NativeChat:
    def __init__(self):
        self.session = None
        self.process = None
        self.directory = None
        self.lock = asyncio.Lock()
        self.last_activity = 0.0

    def configuration(self):
        data = json.loads(MANIFEST.read_text())
        if data.get("enabled") is not True:
            raise ValueError("Native audio disabled")
        for key in ("python", "snapshot", "tokenizer", "fairseq", "generated", "mlx_python", "mlx_model"):
            if not Path(data[key]).is_absolute() or not Path(data[key]).exists():
                raise ValueError("Native audio assets missing")
        return data

    def status(self):
        try:
            self.configuration()
            available = True
        except (OSError, ValueError, KeyError, TypeError):
            available = False
        return {"available": available, "experimental": True, "tools_enabled": False,
                "full_duplex": False, "command_handoff": True, "busy": self.lock.locked()}

    def start(self):
        self.configuration()
        if self.session or self.lock.locked():
            raise RuntimeError("A native conversation is already open")
        self.session = secrets.token_urlsafe(24)
        self.last_activity = time.monotonic()
        return {"session": self.session, **self.status()}

    def authenticate(self, session):
        if not self.session or not secrets.compare_digest(self.session, session):
            raise PermissionError("บทสนทนาหมดเวลาแล้ว กดไมค์เพื่อเริ่มบทสนทนาใหม่ค่ะ")

    async def expire(self):
        if self.session and not self.lock.locked() and (
            time.monotonic() - self.last_activity > 120 or
            (self.process is not None and self.process.returncode is not None)
        ):
            await self.stop()

    async def stop(self, session=None):
        if session is not None:
            self.authenticate(session)
        self.session = None
        process, self.process = self.process, None
        directory, self.directory = self.directory, None
        if process is not None:
            # The native worker and its MLX child share an owned process group.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            await process.wait()
        if directory is not None:
            directory.cleanup()

    async def turn(self, session, audio, context="", *, render_text=None, wake_required=False, draft_only=False, allow_stop=False):
        self.authenticate(session)
        if not isinstance(context, str) or len(context) > 6000:
            raise ValueError("Chat reference too large")
        if type(wake_required) is not bool or type(draft_only) is not bool or type(allow_stop) is not bool or (render_text is not None and
                (not isinstance(render_text, str) or not 1 <= len(render_text.strip()) <= 1100 or "\x00" in render_text)):
            raise ValueError("Invalid native voice request")
        if self.lock.locked():
            raise RuntimeError("Native conversation busy")
        async with self.lock:
            if self.process is not None and self.process.returncode is not None:
                await self.stop(session)
                return {"status": "expired", "reason": "บทสนทนาหมดเวลาแล้ว กดไมค์เพื่อเริ่มบทสนทนาใหม่ค่ะ"}
            from app.voice.audio import prepare_pcm, prepare_recognition_pcm, _decode
            from app.voice.vad import speech_detector
            from app.voice.overlap import overlap_detector
            pcm = b""
            if render_text is None:
                pcm = await asyncio.to_thread(prepare_pcm, audio)
                samples, rate = _decode(pcm)
                if not 0.1 <= len(samples) / rate <= 20:
                    raise ValueError("Record between 0.1 and 20 seconds")
                vad = await asyncio.to_thread(speech_detector.analyze, pcm)
                if not vad.get("verified") or not vad.get("speech"):
                    return {"status": "repeat", "reason": "ยังไม่ได้ยินเสียงพูดชัดเจน ลองพูดอีกครั้งค่ะ"}
                overlap = await asyncio.to_thread(overlap_detector.analyze, pcm)
                if not overlap.get("verified") or overlap.get("detected"):
                    return {"status": "repeat", "reason": "ยังแยกเสียงพูดไม่ได้ ลองพูดอีกครั้งในที่เงียบค่ะ"}
                pcm = prepare_recognition_pcm(pcm, vad)
            self.authenticate(session)
            config = self.configuration()
            try:
                if self.process is None:
                    if self.directory:
                        self.directory.cleanup()
                    self.directory = tempfile.TemporaryDirectory(prefix="niva-native-chat-")
                    root = Path(self.directory.name)
                    manifest = root / "config.json"
                    manifest.write_text(json.dumps(config))
                    env = {key: os.environ[key] for key in ("PATH", "HOME", "TMPDIR", "LANG", "LC_ALL") if key in os.environ}
                    env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false", HF_HOME=str(root / "hf-cache"))
                    self.process = await asyncio.create_subprocess_exec(
                        config["python"], "-m", "app.voice.native_chat_worker", str(manifest), str(root),
                        cwd=str(Path(__file__).resolve().parents[2]), env=env,
                        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                        stderr=asyncio.subprocess.DEVNULL, start_new_session=True)
                    if self.session != session:
                        await self.stop()
                        raise PermissionError("Native conversation stopped")
                process = self.process
                root = Path(self.directory.name)
                name = secrets.token_hex(12)
                (root / f"{name}.wav").write_bytes(pcm)
                process.stdin.write((json.dumps({"input": f"{name}.wav", "output": f"{name}-reply.wav", "context": context,
                                                "render_text": render_text, "wake_required": wake_required, "draft_only": draft_only, "allow_stop": allow_stop}, ensure_ascii=False) + "\n").encode())
                await process.stdin.drain()
                try:
                    # Includes cold model loading, transcription and speech generation.
                    line = await asyncio.wait_for(process.stdout.readline(), 180)
                except asyncio.TimeoutError as exc:
                    raise RuntimeError("ประมวลผลเสียงนานเกินไปค่ะ ยกเลิกรอบนี้แล้ว ลองพูดใหม่หรือพิมพ์คำสั่งได้ค่ะ") from exc
                self.authenticate(session)
                if not line:
                    raise RuntimeError("Native audio worker stopped; start a new conversation")
                result = json.loads(line)
                if draft_only:
                    self.last_activity = time.monotonic()
                    text = result.get("text")
                    if result.get("kind") != "draft" or not isinstance(text, str) or not 1 <= len(text) <= 1000:
                        return {"status": "ignored"}
                    return {"status": "ok", "kind": "draft", "text": text, "requires_dispatch": False}
                if result.get("kind") == "ignore":
                    self.last_activity = time.monotonic()
                    return {"status": "ignored"}
                if wake_required:
                    from app.voice.native_dispatch import native_turn_dispatch
                    checked = native_turn_dispatch(result.get("proposal_source", ""), True)
                    if checked.get("kind") in {"ignore", "repeat"}:
                        return {"status": "ignored"}
                if result.get("kind") in {"command", "clarify", "repeat"}:
                    self.last_activity = time.monotonic()
                    if result["kind"] == "repeat":
                        return {"status": "repeat", "reason": "ยังตีความคำขอไม่ชัดค่ะ ช่วยพูดอีกครั้งนะคะ"}
                    from app.voice.native_dispatch import native_turn_dispatch
                    validated = native_turn_dispatch(result.pop("proposal_source", json.dumps({"command": result.get("command")})), wake_required)
                    if validated["kind"] == "clarify":
                        return {"status": "clarify", "question": validated["question"], "reason": validated["question"], "transcript": result.get("transcript", "")}
                    if validated["kind"] != "command":
                        raise ValueError("Invalid native command handoff")
                    return {**result, **validated, "status": "ok", "requires_dispatch": True}
                output = root / f"{name}-reply.wav"
                if not 44 < output.stat().st_size <= 6_000_000:
                    raise ValueError("Invalid native audio reply")
                result.update(status="ok", audio_base64=base64.b64encode(output.read_bytes()).decode())
                if render_text is not None and result.get("text") != render_text:
                    raise ValueError("Native result narration changed")
                output.unlink()
                self.last_activity = time.monotonic()
                return result
            except BaseException:
                if self.session == session:
                    await self.stop(session)
                raise


native_chat = NativeChat()
