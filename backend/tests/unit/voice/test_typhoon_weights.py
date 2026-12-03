import json

import pytest

from app.voice.typhoon_weights import tensor_location, probe_linear


NAME = "llama_model.model.layers.0.self_attn.q_proj.weight"
SHARD = "pytorch_model-00001-of-00004.bin"


def test_unsupported_quantization_fails_before_loading_torch(tmp_path):
    with pytest.raises(ValueError, match="four or eight"):
        probe_linear(tmp_path, NAME, tmp_path / "output", bits=2)


def index(root, shard):
    (root / "pytorch_model.bin.index.json").write_text(json.dumps({"weight_map": {NAME: shard}}))


def test_only_explicit_linear_weights_are_accepted(tmp_path):
    with pytest.raises(ValueError, match="explicitly named"):
        tensor_location(tmp_path, "vocoder.model.weight")


def test_valid_local_shard_is_selected_without_loading_it(tmp_path):
    index(tmp_path, SHARD)
    shard = tmp_path / SHARD
    shard.write_bytes(b"not executable, not loaded by path validation")
    assert tensor_location(tmp_path, NAME) == shard


@pytest.mark.parametrize("path", ["../outside.bin", "/outside.bin", "pytorch_model.bin", None])
def test_untrusted_index_cannot_select_arbitrary_path(tmp_path, path):
    index(tmp_path, path)
    with pytest.raises(ValueError, match="invalid"):
        tensor_location(tmp_path, NAME)


def test_shard_symlink_cannot_escape_snapshot(tmp_path):
    folder = tmp_path / "snapshot"
    folder.mkdir()
    outside = tmp_path / "outside.bin"
    outside.write_bytes(b"not loaded")
    (folder / SHARD).symlink_to(outside)
    index(folder, SHARD)
    with pytest.raises(ValueError, match="outside"):
        tensor_location(folder, NAME)
