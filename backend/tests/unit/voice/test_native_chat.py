import asyncio
import io
from pathlib import Path
import tempfile
import wave
import json

import pytest
from app.voice.native_chat import NativeChat


def audio():
    stream = io.BytesIO()
    with wave.open(stream, "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(16000)
        output.writeframes(bytes(32000))
    return stream.getvalue()


def test_native_persona_is_female_before_audio_generation():
    from app.voice.native_chat_worker import SYSTEM
    from app.voice.native_audio import SYSTEM as adapter_system
    assert "female assistant named NIVA" in SYSTEM
    assert "ไม่เรียกตัวเองว่าผม ไม่ใช้ครับ" in SYSTEM
    assert "ค่ะเมื่อบอกเล่าและคะเมื่อถาม" in SYSTEM
    assert "ระบบเครื่องมือจะจัดการเอง" in SYSTEM
    assert "female conversational assistant" in adapter_system


def test_unavailable_status_and_expired_session_fail_closed(monkeypatch, tmp_path):
    import app.voice.native_chat as module
    monkeypatch.setattr(module, "MANIFEST", tmp_path / "missing")
    service = NativeChat()
    assert service.status()["available"] is False
    assert service.status()["tools_enabled"] is False
    with pytest.raises(PermissionError):
        service.authenticate("wrong")


@pytest.mark.asyncio
async def test_silence_and_overlap_never_start_worker(monkeypatch):
    from app.voice.vad import speech_detector
    from app.voice.overlap import overlap_detector
    service = NativeChat()
    monkeypatch.setattr(service, "configuration", lambda: {})
    session = service.start()["session"]
    monkeypatch.setattr(speech_detector, "analyze", lambda _: {"verified": True, "speech": False})
    assert (await service.turn(session, audio()))["status"] == "repeat"
    assert service.process is None
    monkeypatch.setattr(speech_detector, "analyze", lambda _: {"verified": True, "speech": True})
    monkeypatch.setattr(overlap_detector, "analyze", lambda _: {"verified": True, "detected": True})
    assert (await service.turn(session, audio()))["status"] == "repeat"
    assert service.process is None
    await service.stop(session)


@pytest.mark.asyncio
async def test_stop_reaps_process_group_and_removes_private_audio(monkeypatch):
    import app.voice.native_chat as module
    service = NativeChat()
    service.session = "owned"
    directory = tempfile.TemporaryDirectory()
    path = Path(directory.name)
    (path / "private.wav").write_bytes(audio())
    service.directory = directory
    killed = []
    monkeypatch.setattr(module.os, "killpg", lambda pid, sig: killed.append(pid))
    class Process:
        pid = 12345
        waited = False
        async def wait(self):
            self.waited = True
    process = Process()
    service.process = process
    with pytest.raises(PermissionError):
        await service.stop("someone-else")
    assert path.exists()
    await service.stop("owned")
    assert process.waited and killed == [12345]
    assert not path.exists()
    assert service.session is None and service.process is None


@pytest.mark.asyncio
async def test_new_session_cannot_race_inflight_turn(monkeypatch):
    service = NativeChat()
    monkeypatch.setattr(service, "configuration", lambda: {})
    async with service.lock:
        with pytest.raises(RuntimeError):
            service.start()


@pytest.mark.asyncio
async def test_idle_exit_never_silently_restarts_without_history(monkeypatch):
    import app.voice.native_chat as module
    service = NativeChat()
    service.session = "idle-owner"
    class Process:
        pid = 99999
        returncode = 0
        async def wait(self):
            return 0
    service.process = Process()
    monkeypatch.setattr(module.os, "killpg", lambda *args: None)
    result = await service.turn("idle-owner", audio())
    assert result["status"] == "expired"
    assert service.session is None and service.process is None


@pytest.mark.asyncio
async def test_abandoned_session_expires_without_blocking_new_conversation(monkeypatch):
    service = NativeChat()
    monkeypatch.setattr(service, "configuration", lambda: {})
    old = service.start()["session"]
    service.last_activity -= 121
    await service.expire()
    assert service.session is None
    assert service.start()["session"] != old
    await service.stop()


@pytest.mark.asyncio
async def test_http_audio_size_is_bounded_and_stop_is_owned(monkeypatch):
    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient
    from app.api.native_chat import router
    import app.api.native_chat as module
    service = NativeChat()
    monkeypatch.setattr(service, "configuration", lambda: {})
    monkeypatch.setattr(module, "native_chat", service)
    app = FastAPI()
    app.include_router(router)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        session = (await client.post("/start")).json()["session"]
        assert (await client.post("/start")).status_code == 409
        assert (await client.post(f"/{session}/turn", content=bytes(8_000_001))).status_code == 413
        assert (await client.post("/other/stop")).status_code == 410
        assert (await client.post(f"/{session}/stop")).status_code == 200


@pytest.mark.asyncio
async def test_native_command_is_only_a_handoff_without_audio_or_tools(monkeypatch):
    import app.voice.native_chat as module
    from app.voice.vad import speech_detector
    from app.voice.overlap import overlap_detector
    service = NativeChat()
    monkeypatch.setattr(service, "configuration", lambda: {})
    monkeypatch.setattr(speech_detector, "analyze", lambda _: {"verified": True, "speech": True})
    monkeypatch.setattr(overlap_detector, "analyze", lambda _: {"verified": True, "detected": False})
    monkeypatch.setattr(module.os, "killpg", lambda *args: None)
    session = service.start()["session"]
    class Channel:
        def write(self, value):
            self.request = json.loads(value)
        async def drain(self):
            pass
        async def readline(self):
            return b'{"kind":"command","command":"pause music","text":"pause music"}\n'
    channel = Channel()
    class Process:
        returncode = None
        pid = 99999
        stdin = stdout = channel
        async def wait(self):
            return 0
    service.process = Process()
    service.directory = tempfile.TemporaryDirectory()
    try:
        result = await service.turn(session, audio(), "assistant: prior verified result")
        assert result["requires_dispatch"] is True and result["command"] == "pause music"
        assert "audio_base64" not in result
        assert channel.request["context"] == "assistant: prior verified result"
    finally:
        await service.stop(session)


@pytest.mark.asyncio
@pytest.mark.parametrize("changed", [False, True])
async def test_result_narration_requires_exact_content_without_asr(monkeypatch, changed):
    import app.voice.native_chat as module
    from app.voice.vad import speech_detector
    service = NativeChat()
    monkeypatch.setattr(service, "configuration", lambda: {})
    monkeypatch.setattr(speech_detector, "analyze", lambda _: pytest.fail("Narration must not transcribe"))
    monkeypatch.setattr(module.os, "killpg", lambda *args: None)
    session = service.start()["session"]
    service.directory = tempfile.TemporaryDirectory()
    root = Path(service.directory.name)
    class Channel:
        def write(self, value):
            self.request = json.loads(value)
            (root / self.request["output"]).write_bytes(audio())
        async def drain(self):
            pass
        async def readline(self):
            return json.dumps({"kind": "chat", "text": "changed" if changed else "ตรวจยืนยันแล้วค่ะ"}).encode() + b"\n"
    channel = Channel()
    class Process:
        returncode = None
        pid = 99999
        stdin = stdout = channel
        async def wait(self):
            return 0
    service.process = Process()
    try:
        if changed:
            with pytest.raises(ValueError, match="narration changed"):
                await service.turn(session, b"", render_text="ตรวจยืนยันแล้วค่ะ")
        else:
            result = await service.turn(session, b"", render_text="ตรวจยืนยันแล้วค่ะ")
            assert result["audio_base64"] and result["text"] == channel.request["render_text"]
    finally:
        await service.stop()
