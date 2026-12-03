import json
import io
from pathlib import Path
import sys
from threading import Event

import numpy as np
import pytest

from app.voice import typhoon_mlx


def test_private_bridge_cleans_embeddings_and_excludes_provider_credentials(tmp_path, monkeypatch):
    model = tmp_path / "model"
    model.mkdir()
    (model / "config.json").write_text("{}")
    seen = {}
    monkeypatch.setenv("OPENAI_API_KEY", "must-not-forward")

    class Process:
        returncode = 0

        def __init__(self, command, **kwargs):
            seen.update(command=command, env=kwargs["env"])
            path = Path(command[command.index("--output") + 1])
            with path.open("wb") as stream:
                np.save(stream, np.ones((2, 4096), dtype=np.float16), allow_pickle=False)

        def communicate(self, timeout):
            return json.dumps({"tokens": [5], "backbone_ms": 1}).encode(), b""

        def poll(self):
            return 0

        def wait(self):
            seen["waited"] = True

    monkeypatch.setattr(typhoon_mlx.subprocess, "Popen", Process)
    result = typhoon_mlx.run_backbone(np.ones((1, 2, 4096), dtype=np.float16), python=sys.executable, model=model)
    assert result["tokens"] == [5]
    assert result["hidden"].shape == (2, 4096)
    assert "OPENAI_API_KEY" not in seen["env"]
    assert seen["env"]["HF_HUB_OFFLINE"] == "1"
    assert seen["waited"]
    assert not Path(seen["command"][seen["command"].index("--input") + 1]).exists()


def test_cancelled_turn_never_starts_worker(monkeypatch):
    event = Event()
    event.set()
    monkeypatch.setattr(typhoon_mlx.subprocess, "Popen", lambda *args, **kwargs: pytest.fail("Worker must not start"))
    with pytest.raises(InterruptedError):
        typhoon_mlx.run_backbone(np.ones((1, 2, 4096), dtype=np.float16),
                                 python=sys.executable, model="missing", cancelled=event)


def test_rejects_invalid_embeddings_before_writing_files():
    with pytest.raises(ValueError, match="Invalid backbone input"):
        typhoon_mlx.run_backbone(np.ones((1, 2, 32)), python=sys.executable, model="missing")


def test_persistent_cancel_kills_reaps_and_removes_private_files(tmp_path, monkeypatch):
    model = tmp_path / "model"
    model.mkdir()
    (model / "config.json").write_text("{}")
    python = tmp_path / "python"
    python.symlink_to(sys.executable)
    event = Event()
    seen = {}

    class Process:
        returncode = None

        def __init__(self, command, **kwargs):
            assert command[0] == str(python)
            self.stdin, self.stdout = io.BytesIO(), io.BytesIO()

        def poll(self):
            return self.returncode

        def kill(self):
            self.returncode = -9
            seen["killed"] = True

        def wait(self):
            seen["waited"] = True

    def select(*args):
        event.set()
        return [], [], []

    monkeypatch.setattr(typhoon_mlx.subprocess, "Popen", Process)
    monkeypatch.setattr(typhoon_mlx.select, "select", select)
    session = typhoon_mlx.PersistentBackbone(python=python, model=model)
    directory = Path(session.directory.name)
    with pytest.raises(InterruptedError):
        session(np.ones((1, 2, 4096), dtype=np.float16), cancelled=event)
    assert seen == {"killed": True, "waited": True}
    assert session.closed
    assert not directory.exists()
    session.close()
