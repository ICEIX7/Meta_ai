"""ASR hints must not seed wake words into silence or uncertain speech."""
import ast
from pathlib import Path


VOICE_DIR = Path(__file__).resolve().parents[3] / "app" / "voice"


def test_qwen_calls_do_not_seed_transcripts():
    tree = ast.parse((VOICE_DIR / "mlx_worker.py").read_text())
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
             and isinstance(node.func, ast.Attribute)
             and node.func.attr in {'transcribe', 'init_streaming'}]
    assert len(calls) == 2
    assert all('context' not in {kw.arg for kw in call.keywords} for call in calls)


def test_whisper_has_no_literal_transcript_prompt():
    tree = ast.parse((VOICE_DIR / "asr.py").read_text())
    assert not any(isinstance(node, ast.Constant) and node.value == '--prompt' for node in ast.walk(tree))
