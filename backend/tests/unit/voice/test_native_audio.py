import io
from pathlib import Path
import wave

import numpy as np
import pytest

from app.voice.native_audio import NativeAudioSession, load_local_typhoon


def recording():
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as writer:
        writer.setnchannels(1)
        writer.setsampwidth(2)
        writer.setframerate(16000)
        writer.writeframes(np.zeros(1600, dtype="<i2").tobytes())
    return buffer.getvalue()


def response(**kwargs):
    return {"text": "NIVA 30", "audio": {"sampling_rate": 16000, "array": np.zeros(1600)}}


def verified(_audio):
    return {"verified": True, "speech": True}


def test_native_input_is_audio_and_continuity_is_session_local():
    calls = []
    def generate(**kwargs):
        calls.append(kwargs["conversation"])
        return response()
    first = NativeAudioSession(generate, verified)
    second = NativeAudioSession(generate, verified)
    try:
        result = first.reply(recording())
        assert result["audio"].startswith(b"RIFF")
        assert result["tools_executed"] is False
        assert calls[0][-1]["content"][0]["type"] == "audio"
        assert Path(calls[0][-1]["content"][0]["audio_url"]).exists()
        first.reply(recording())
        assert len(calls[1]) == 4
        assert calls[1][-2]["role"] == "assistant"
        second.reply(recording())
        assert len(calls[2]) == 2
    finally:
        first.close()
        second.close()
    assert not Path(calls[0][-1]["content"][0]["audio_url"]).exists()


def test_unverified_sound_never_reaches_model():
    def forbidden(**kwargs):
        raise AssertionError("Model must not run")
    session = NativeAudioSession(forbidden, lambda _: {"verified": False, "speech": True})
    try:
        assert session.reply(recording())["status"] == "discarded"
    finally:
        session.close()


def test_interruption_discards_late_response_and_uncommitted_audio():
    session = None
    def generate(**kwargs):
        session.interrupt()
        return response()
    session = NativeAudioSession(generate, verified)
    try:
        assert session.reply(recording())["status"] == "interrupted"
        assert session._history == []
        assert list(Path(session._directory.name).iterdir()) == []
    finally:
        session.close()


@pytest.mark.parametrize("audio", [None, {"sampling_rate": 16000, "array": [float("nan")]},
                                    {"sampling_rate": 16000, "array": [[0.1]]},
                                    {"sampling_rate": 999999, "array": [0.1]}])
def test_invalid_output_never_commits_history(audio):
    session = NativeAudioSession(lambda **_: {"text": "hello", "audio": audio}, verified)
    try:
        with pytest.raises(ValueError):
            session.reply(recording())
        assert not session._history
        assert not list(Path(session._directory.name).iterdir())
    finally:
        session.close()


def test_bounded_history_removes_old_audio_files():
    session = NativeAudioSession(response, verified)
    try:
        for _ in range(7):
            session.reply(recording())
        assert len(session._history) == 8
        assert len(list(Path(session._directory.name).iterdir())) == 4
    finally:
        session.close()
    with pytest.raises(RuntimeError, match="closed"):
        session.reply(recording())


def test_model_code_needs_explicit_approval_before_loading():
    with pytest.raises(ValueError, match="approval"):
        load_local_typhoon("/missing-model")


def test_cancellable_engine_stops_without_committing_interrupted_history():
    from threading import Event
    cancelled = Event()
    session = None

    def generate(**kwargs):
        session.interrupt()
        assert cancelled.is_set()
        raise InterruptedError("Engine stopped")

    session = NativeAudioSession(generate, verified, cancel=cancelled.set)
    try:
        assert session.reply(recording())["status"] == "interrupted"
        assert not session._history
        assert not list(Path(session._directory.name).iterdir())
    finally:
        session.close()
