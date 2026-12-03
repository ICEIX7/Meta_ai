"""Convert only Typhoon Audio's learned Llama weights, one tensor at a time."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--config", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    if output.exists():
        parser.error("Output already exists; no checkpoint was overwritten")
    import torch
    import mlx.core as mx
    from app.voice.typhoon_mps import checked_json, validate_shard, WEIGHT_SHARDS
    from app.voice.typhoon_weights import REVISION

    root = Path(args.snapshot).resolve(strict=True)
    config = checked_json(args.config, "810ec102655cae83c4d09263b8437b8961d33905d1ffaed8f180b64da5aa88d7")
    index = checked_json(root / "pytorch_model.bin.index.json", "0d52a573083b283b19b7ae150329cb00bcf16eb80c4fbd62972cfa6611b8dbe4")
    mx.set_memory_limit(3 * 1024**3)
    mx.set_cache_limit(128 * 1024**2)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix=".niva-converting-") as temporary:
        destination = Path(temporary) / "model"
        destination.mkdir()
        count = 0
        for shard in WEIGHT_SHARDS:
            path = validate_shard(root, shard, verify_hash=True)
            state = torch.load(path, weights_only=True, mmap=True, map_location="cpu")
            for name in sorted(key for key, owner in index["weight_map"].items()
                               if owner == shard and key.startswith("llama_model.")):
                key = name.removeprefix("llama_model.")
                tensor = state[name]
                array = mx.array(tensor.numpy())
                if tensor.ndim == 2 and key != "model.embed_tokens.weight":
                    packed, scales, biases = mx.quantize(array, group_size=64, bits=4)
                    values = {key: packed, key.removesuffix("weight") + "scales": scales,
                              key.removesuffix("weight") + "biases": biases}
                else:
                    values = {key: array}
                mx.eval(values)
                mx.save_safetensors(str(destination / f"model-{count:05d}.safetensors"), values)
                count += 1
                del values, array, tensor
                if "packed" in locals():
                    del packed, scales, biases
                mx.clear_cache()
                if count % 32 == 0:
                    print(f"Converted {count} Llama tensors", flush=True)
            del state
        if count != 291:
            raise ValueError(f"Unexpected Llama tensor count: {count}")
        config["quantization"] = {"group_size": 64, "bits": 4, "mode": "affine"}
        (destination / "config.json").write_text(json.dumps(config, indent=2))
        (destination / "niva-provenance.json").write_text(json.dumps({
            "source_revision": REVISION, "source_component": "Typhoon2 Audio Llama backbone",
            "tensor_count": count, "group_size": 64, "bits": 4,
            "embedding_quantized": False, "native_thai_quality_verified": False,
        }, indent=2))
        destination.rename(output)
    print(str(output), flush=True)


if __name__ == "__main__":
    main()
