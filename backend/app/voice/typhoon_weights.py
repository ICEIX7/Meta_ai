"""Bounded checkpoint probe for the Thai audio port, not an inference engine."""
import json
import os
from pathlib import Path
import re


REPOSITORY = "typhoon-ai/llama3.1-typhoon2-audio-8b-instruct"
REVISION = "3bf1f90e3d85297fcc8773bac15eb152c60bd72d"
SHARD_NAME = re.compile(r"pytorch_model-\d{5}-of-\d{5}\.bin")
LINEAR_NAME = re.compile(r"llama_model\.model\.layers\.\d+\.(?:self_attn\.(?:q_proj|k_proj|v_proj|o_proj)|mlp\.(?:gate_proj|up_proj|down_proj))\.weight")


def tensor_location(directory, name):
    if not LINEAR_NAME.fullmatch(name):
        raise ValueError("Only explicitly named Llama linear weights are supported by this probe")
    root = Path(directory).resolve(strict=True)
    index_path = root / "pytorch_model.bin.index.json"
    if index_path.stat().st_size > 2 * 1024 * 1024:
        raise ValueError("Checkpoint index is too large")
    index = json.loads(index_path.read_text())
    shard = index.get("weight_map", {}).get(name)
    if not isinstance(shard, str) or not SHARD_NAME.fullmatch(shard):
        raise ValueError("Tensor is missing or shard path is invalid")
    path = (root / shard).resolve(strict=True)
    if path.parent != root or path.stat().st_size > 6 * 1024**3:
        raise ValueError("Checkpoint shard is outside the snapshot or exceeds size limit")
    return path


def probe_linear(directory, name, output, *, bits=4):
    """Compare real source weights, full-precision Metal and four-bit Metal."""
    import platform
    if bits not in {4, 8}:
        raise ValueError("Probe supports four or eight bits only")
    if os.environ.get("MLX_ENABLE_TF32") != "0":
        raise RuntimeError("Launch with MLX_ENABLE_TF32=0 for the numerical baseline")
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        raise RuntimeError("This numerical probe requires Apple Silicon")
    path = tensor_location(directory, name)
    destination = Path(output).resolve()
    if destination.exists():
        raise FileExistsError("Output already exists")
    import numpy as np
    import torch
    import mlx.core as mx

    mx.set_memory_limit(2 * 1024**3)
    mx.set_cache_limit(128 * 1024**2)
    # mmap avoids materializing every tensor in a roughly five-GB shard.
    # Never retry with weights_only=False or without mmap.
    state = torch.load(path, map_location="cpu", weights_only=True, mmap=True)
    tensor = state.get(name)
    if not isinstance(tensor, torch.Tensor) or tensor.ndim != 2 or not tensor.is_floating_point():
        raise ValueError("Expected a floating point linear weight")
    if tensor.numel() > 32_000_000 or tensor.shape[1] % 64:
        raise ValueError("Tensor exceeds probe budget or group alignment")
    weight = tensor.float()
    if not torch.isfinite(weight).all():
        raise ValueError("Source contains nonfinite weights")
    generator = np.random.default_rng(17)
    inputs = generator.standard_normal((8, weight.shape[1])).astype(np.float32)
    with torch.inference_mode():
        reference = torch.nn.functional.linear(torch.from_numpy(inputs), weight).numpy()
    metal_weight = mx.array(weight.numpy())
    metal_inputs = mx.array(inputs)
    full = np.array(metal_inputs @ metal_weight.T)
    packed, scales, biases = mx.quantize(metal_weight, group_size=64, bits=bits)
    quantized = np.array(mx.quantized_matmul(metal_inputs, packed, scales, biases,
                                           transpose=True, group_size=64, bits=bits))
    denominator = max(float(np.linalg.norm(reference)), 1e-12)
    full_error = float(np.linalg.norm(reference - full) / denominator)
    quantized_error = float(np.linalg.norm(reference - quantized) / denominator)
    if not np.isfinite([full_error, quantized_error]).all() or full_error > 1e-4 or quantized_error > .20:
        raise ValueError(f"Numerical gate failed: fp32={full_error}, int4={quantized_error}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    report = {"repository": REPOSITORY, "revision": REVISION, "tensor": name,
              "shape": list(tensor.shape), "source_tensor_bytes": tensor.numel() * tensor.element_size(),
              "quantized_tensor_bytes": packed.nbytes + scales.nbytes + biases.nbytes,
              "full_precision_relative_l2": full_error, "quantized_relative_l2": quantized_error,
              "metal_peak_bytes": mx.get_peak_memory(), "bits": bits, "group_size": 64,
              "baseline_tf32_enabled": False,
              "scope": "one_linear_layer_numerical_probe_not_thai_speech_quality",
              "native_thai_ready": False}
    # Exclusive creation prevents accidental replacement of owner artifacts.
    import io
    buffer = io.BytesIO()
    mx.save_safetensors(buffer, {"weight": packed, "scales": scales, "biases": biases},
                        metadata={"tensor": name, "scope": report["scope"], "revision": REVISION,
                                  "bits": str(bits), "group_size": "64"})
    with destination.open("xb") as file:
        file.write(buffer.getvalue())
    return report
