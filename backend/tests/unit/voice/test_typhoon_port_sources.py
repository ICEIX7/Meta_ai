import ast
import hashlib

import pytest

from app.voice import typhoon_port_sources as sources
from app.voice.typhoon_mps import checked_json
from app.voice import typhoon_mps


def test_json_requires_exact_hash(tmp_path):
    path = tmp_path / "config.json"
    path.write_text('{"hidden_size":4096}')
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    assert checked_json(path, digest)["hidden_size"] == 4096
    with pytest.raises(ValueError, match="hash mismatch"):
        checked_json(path, "0" * 64)


def inputs(tmp_path, monkeypatch):
    snapshot, fairseq = tmp_path / "snapshot", tmp_path / "fairseq"
    snapshot.mkdir()
    fairseq.mkdir()
    contents = {
        "modeling_typhoon2audio.py": '\n'.join([
            "from fairseq.models import BaseFairseqModel",
            "from fairseq.models.text_to_speech.codehifigan import CodeGenerator as CodeHiFiGANModel",
            "def configure(self, _config):",
            '        _config._attn_implementation = "flash_attention_2"',
            "        self.vocoder.to(self.device)",
        ]),
        "configuration_typhoon2audio.py": "class Config: pass\n",
        "hifigan.py": "import torch.nn as nn\nclass Generator(nn.Module): pass\n",
        "codehifigan.py": "class CodeGenerator(Generator): pass\n",
        "fastspeech2.py": 'class VariancePredictor(nn.Module):\n    def __init__(self):\n        self.dropout = FairseqDropout(p=0.5, module_name="test")\n',
    }
    for name, text in contents.items():
        root = snapshot if "typhoon" in name else fairseq
        (root / name).write_text(text)
    monkeypatch.setattr(sources, "HASHES", {name: hashlib.sha256(text.encode()).hexdigest()
                                          for name, text in contents.items()})
    (fairseq / "LICENSE").write_text("Test license retained verbatim")
    return snapshot, fairseq


def test_source_preparation_is_hash_checked_parseable_and_retains_license(tmp_path, monkeypatch):
    snapshot, fairseq = inputs(tmp_path, monkeypatch)
    output = tmp_path / "generated"
    sources.prepare_sources(snapshot, fairseq, output)
    model = (output / "modeling_typhoon2audio.py").read_text()
    vocoder = (output / "hifigan_units.py").read_text()
    ast.parse(model)
    ast.parse(vocoder)
    assert "from fairseq" not in model
    assert '"sdpa"' in model
    assert "nn.Dropout" in vocoder and "module_name=" not in vocoder
    assert (output / "FAIRSEQ_LICENSE").read_text() == "Test license retained verbatim"
    sources.prepare_sources(snapshot, fairseq, output)


def test_refuses_changed_research_or_generated_sources(tmp_path, monkeypatch):
    snapshot, fairseq = inputs(tmp_path, monkeypatch)
    output = tmp_path / "generated"
    sources.prepare_sources(snapshot, fairseq, output)
    (output / "__init__.py").write_text("raise Exception('not executed')")
    with pytest.raises(ValueError, match="differs"):
        sources.prepare_sources(snapshot, fairseq, output)
    (snapshot / "modeling_typhoon2audio.py").write_text("raise Exception('not executed')")
    with pytest.raises(ValueError, match="hash mismatch"):
        sources.prepare_sources(snapshot, fairseq, tmp_path / "new-output")


def test_shard_validation_checks_identity_size_hash_and_workspace(tmp_path, monkeypatch):
    root = tmp_path / "snapshot"
    root.mkdir()
    name = "part.bin"
    payload = b"safe fixture, never deserialized"
    (root / name).write_bytes(payload)
    monkeypatch.setattr(typhoon_mps, "WEIGHT_SHARDS", {name: (len(payload), hashlib.sha256(payload).hexdigest())})
    assert typhoon_mps.validate_shard(root, name, verify_hash=True) == root / name
    with pytest.raises(ValueError, match="Unknown"):
        typhoon_mps.validate_shard(root, "../part.bin")
    (root / name).write_bytes(b"X" * len(payload))
    with pytest.raises(ValueError, match="hash mismatch"):
        typhoon_mps.validate_shard(root, name, verify_hash=True)
    (root / name).write_bytes(b"short")
    with pytest.raises(ValueError, match="incomplete"):
        typhoon_mps.validate_shard(root, name)
    (root / name).unlink()
    outside = tmp_path / name
    outside.write_bytes(payload)
    (root / name).symlink_to(outside)
    with pytest.raises(ValueError, match="outside"):
        typhoon_mps.validate_shard(root, name)
