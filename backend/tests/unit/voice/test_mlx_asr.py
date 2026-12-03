import asyncio
from types import SimpleNamespace

import pytest

from app.config.settings import settings
from app.voice.asr import ASRService
from app.voice.mlx_asr import MLXASR, mlx_asr


def test_disabled_runtime_never_loads_model(monkeypatch):
    monkeypatch.setattr(settings, "mlx_asr_enabled", False)
    assert not MLXASR().available(settings)


def test_non_apple_machine_is_not_offered_mlx(monkeypatch):
    monkeypatch.setattr(settings, "mlx_asr_enabled", True)
    monkeypatch.setattr("app.voice.mlx_asr.platform.system", lambda: "Linux")
    assert not MLXASR().available(settings)


@pytest.mark.asyncio
async def test_local_primary_preserves_english_numbers_and_skips_cloud(monkeypatch):
    service = ASRService()
    monkeypatch.setattr(service, "_is_quiet_pcm", lambda _: False)
    monkeypatch.setattr(mlx_asr, "available", lambda _: True)
    async def local(*_):
        return "เปิด Lost Stars แล้วลดเสียง 30 เปอร์เซ็นต์"
    async def cloud(*_):
        pytest.fail("Healthy local inference must not upload audio")
    monkeypatch.setattr(mlx_asr, "transcribe", local)
    monkeypatch.setattr(service, "_typhoon", cloud)
    monkeypatch.setattr(service, "_whisper", cloud)
    result = await service._transcribe(b"test", "audio/wav")
    assert result["text"] == "เปิด Lost Stars แล้วลดเสียง 30 เปอร์เซ็นต์"
    assert result["provider"] == "mlx-qwen3-asr"
    assert result["model"] == "qwen3-asr-0.6b-8bit"
    assert result["local_audio"]


@pytest.mark.asyncio
async def test_empty_local_transcript_is_not_reinvented_by_cloud(monkeypatch):
    service = ASRService()
    monkeypatch.setattr(service, "_is_quiet_pcm", lambda _: False)
    monkeypatch.setattr(mlx_asr, "available", lambda _: True)
    async def empty(*_):
        return ""
    monkeypatch.setattr(mlx_asr, "transcribe", empty)
    assert (await service._transcribe(b"test", "audio/wav"))["no_speech"]


@pytest.mark.asyncio
async def test_failure_retains_existing_configured_fallback(monkeypatch):
    service = ASRService()
    monkeypatch.setattr(service, "_is_quiet_pcm", lambda _: False)
    monkeypatch.setattr(mlx_asr, "available", lambda _: True)
    monkeypatch.setattr(service, "_whisper_available", lambda: False)
    monkeypatch.setattr(settings, "typhoon_api_key", "test-only")
    monkeypatch.setattr(settings, "asr_require_provider_agreement", False)
    monkeypatch.setattr(settings, "asr_fast_path_enabled", True)
    async def failed(*_):
        raise RuntimeError("gpu unavailable")
    async def fallback(*_):
        return "ตั้งเตือนพรุ่งนี้แปดโมง"
    monkeypatch.setattr(mlx_asr, "transcribe", failed)
    monkeypatch.setattr(service, "_typhoon", fallback)
    assert (await service._transcribe(b"test", "audio/wav"))["provider"] == "typhoon"


@pytest.mark.asyncio
async def test_timeout_kills_worker_and_cleans_input(monkeypatch, tmp_path):
    runtime = MLXASR()
    monkeypatch.setattr(runtime, "available", lambda _: True)
    monkeypatch.setattr("app.voice.mlx_asr.local_paths", lambda _: (tmp_path / "python", tmp_path / "model"))
    class Process:
        returncode = None
        def __init__(self):
            self.stdin = self
            self.stdout = self
            self.path = None
        def write(self, line):
            import json
            from pathlib import Path
            self.path = Path(json.loads(line)["audio"])
            assert self.path.exists()
        async def drain(self):
            pass
        async def readline(self):
            await asyncio.sleep(10)
        def kill(self):
            self.returncode = -9
        async def wait(self):
            return self.returncode
    process = Process()
    async def spawn(*_, **kwargs):
        assert kwargs["env"]["HF_HUB_OFFLINE"] == "1"
        return process
    monkeypatch.setattr("app.voice.mlx_asr.asyncio.create_subprocess_exec", spawn)
    with pytest.raises(TimeoutError):
        await runtime.transcribe(b"test", SimpleNamespace(mlx_asr_timeout_seconds=.01))
    assert process.returncode == -9
    assert runtime._process is None
    assert not process.path.exists()


@pytest.mark.asyncio
@pytest.mark.parametrize("broken_pipe", [False, True])
async def test_idle_worker_exit_restarts_without_dropping_utterance(monkeypatch, tmp_path, broken_pipe):
    runtime = MLXASR()
    monkeypatch.setattr(runtime, "available", lambda _: True)
    monkeypatch.setattr("app.voice.mlx_asr.local_paths", lambda _: (tmp_path / "python", tmp_path / "model"))
    monkeypatch.setenv("OPENAI_API_KEY", "must-not-reach-speech-worker")
    processes = []
    class Process:
        returncode = None
        def __init__(self, first):
            self.first = first
            self.stdin = self.stdout = self
        def write(self, _):
            if self.first and broken_pipe:
                raise BrokenPipeError()
        async def drain(self):
            pass
        async def readline(self):
            return b"" if self.first else b'{"text":"Lost Stars 30"}\n'
        def kill(self):
            self.returncode = -9
        async def wait(self):
            return self.returncode
    async def spawn(*_, **kwargs):
        assert "OPENAI_API_KEY" not in kwargs["env"]
        process = Process(not processes)
        processes.append(process)
        return process
    monkeypatch.setattr("app.voice.mlx_asr.asyncio.create_subprocess_exec", spawn)
    try:
        assert await runtime.transcribe(b"test", SimpleNamespace(mlx_asr_timeout_seconds=1)) == "Lost Stars 30"
        assert len(processes) == 2
        assert processes[0].returncode == -9
    finally:
        await runtime.close()


class IdleProcess:
    returncode = None

    def kill(self):
        self.returncode = -9

    async def wait(self):
        return self.returncode


@pytest.mark.asyncio
async def test_unused_speech_worker_releases_memory_after_idle():
    runtime = MLXASR()
    process = runtime._process = IdleProcess()
    runtime._schedule_idle(SimpleNamespace(mlx_asr_idle_seconds=.01))
    task = runtime._idle_task
    await asyncio.wait_for(task, 1)
    assert process.returncode == -9
    assert runtime._process is None
    assert runtime._idle_task is None


@pytest.mark.asyncio
async def test_new_utterance_cancels_old_idle_expiry_and_resets_deadline():
    runtime = MLXASR()
    process = runtime._process = IdleProcess()
    runtime._schedule_idle(SimpleNamespace(mlx_asr_idle_seconds=.01))
    async with runtime._lock:
        runtime._cancel_idle()
        await asyncio.sleep(.03)
        assert process.returncode is None
        runtime._schedule_idle(SimpleNamespace(mlx_asr_idle_seconds=60))
    await asyncio.sleep(.02)
    assert process.returncode is None
    await runtime.close()
    assert process.returncode == -9
    assert runtime._idle_task is None


@pytest.mark.asyncio
async def test_idle_expiry_waits_for_active_transcription_lock():
    runtime = MLXASR()
    process = runtime._process = IdleProcess()
    async with runtime._lock:
        runtime._schedule_idle(SimpleNamespace(mlx_asr_idle_seconds=.01))
        task = runtime._idle_task
        await asyncio.sleep(.03)
        assert process.returncode is None
    await asyncio.wait_for(task, 1)
    assert process.returncode == -9
