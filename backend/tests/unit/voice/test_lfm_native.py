import json
from pathlib import Path
import subprocess
import sys

import pytest

from app.voice.lfm_native import validate_lfm_snapshot


def snapshot(tmp_path, model_type="lfm_audio"):
    (tmp_path / "audio_detokenizer").mkdir()
    for name in ("model.safetensors", "tokenizer.json", "audio_detokenizer/config.json",
                 "audio_detokenizer/model.safetensors"):
        (tmp_path / name).write_text("test fixture, not real weights")
    (tmp_path / "config.json").write_text(json.dumps({"model_type": model_type}))
    return tmp_path


@pytest.mark.parametrize("language", ["th", "auto", "", None])
def test_unsupported_language_fails_before_loading_model(tmp_path, language):
    with pytest.raises(ValueError, match="English speech only"):
        validate_lfm_snapshot(tmp_path, language)


def test_complete_local_snapshot_can_be_selected(tmp_path):
    assert validate_lfm_snapshot(snapshot(tmp_path), "en") == tmp_path.resolve()


def test_missing_voice_decoder_does_not_claim_native_ready(tmp_path):
    snapshot(tmp_path)
    (tmp_path / "audio_detokenizer/model.safetensors").unlink()
    with pytest.raises(ValueError, match="detokenizer"):
        validate_lfm_snapshot(tmp_path, "en")


def test_wrong_model_type_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="Not an LFM2 audio"):
        validate_lfm_snapshot(snapshot(tmp_path, "qwen3_asr"), "en")


def test_native_import_does_not_load_asr_or_cloud_stack():
    root = Path(__file__).resolve().parents[3]
    process = subprocess.run([sys.executable, "-c", "import sys; import app.voice.native_audio; "
                              "assert 'app.voice.asr' not in sys.modules; "
                              "assert 'app.memory.service' not in sys.modules"], cwd=root,
                             capture_output=True, text=True, timeout=10)
    assert process.returncode == 0, process.stderr
