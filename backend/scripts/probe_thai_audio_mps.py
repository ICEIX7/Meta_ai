"""Bounded real-weight MPS compatibility check, not Thai speech inference."""
import argparse
import json
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--report", required=True)
    args = parser.parse_args()
    destination = Path(args.report).resolve()
    if destination.exists():
        parser.error("Report already exists; no file was overwritten")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    import torch
    from optimum.quanto import freeze, qint4, quantize
    from app.voice.quanto_mps import mps_unpack_compatibility, unpack_bits
    from app.voice.typhoon_weights import REVISION, tensor_location

    name = "llama_model.model.layers.0.self_attn.q_proj.weight"
    path = tensor_location(args.snapshot, name)
    if not torch.backends.mps.is_available():
        raise RuntimeError("MPS is unavailable")
    torch.mps.set_per_process_memory_fraction(0.25)
    state = torch.load(path, weights_only=True, mmap=True, map_location="cpu")
    weight = state[name]
    if (not isinstance(weight, torch.Tensor) or weight.shape != (4096, 4096)
            or not weight.is_floating_point() or not torch.isfinite(weight).all()):
        raise ValueError("Unexpected checkpoint weight")
    torch.manual_seed(17)
    inputs = torch.randn(8, weight.shape[1])
    with torch.inference_mode():
        reference = torch.nn.functional.linear(inputs, weight.float())
        model = torch.nn.Sequential(torch.nn.Linear(4096, 4096, bias=False))
        model[0].weight.copy_(weight)
        quantize(model, weights=qint4)
        freeze(model)
        with mps_unpack_compatibility():
            quantized_cpu = model(inputs)
            model.eval().to("mps")
            # Exhaustively verify unpacking every byte, not just random weights.
            packed = torch.arange(256).to(torch.uint8).reshape(16, 16)
            for bits in (2, 4):
                actual = unpack_bits(packed.to("mps"), bits).cpu()
                if not torch.equal(actual, unpack_bits(packed, bits)):
                    raise ValueError("CPU/MPS packed-bit parity failed")
            device_inputs = inputs.to("mps")
            times = []
            for _ in range(3):
                torch.mps.synchronize()
                started = time.monotonic()
                actual = model(device_inputs).cpu()
                torch.mps.synchronize()
                times.append((time.monotonic() - started) * 1000)
            relative_l2 = ((actual - reference).norm() / reference.norm()).item()
            cpu_mps_l2 = ((actual - quantized_cpu).norm() / quantized_cpu.norm()).item()
            if cpu_mps_l2 > 1e-4:
                raise ValueError("Quantized CPU/MPS numerical parity failed")
            if not torch.isfinite(actual).all() or relative_l2 > 0.20:
                raise ValueError("Coarse numerical corruption gate failed")
    report = {
        "scope": "one_real_linear_layer_not_thai_speech_inference",
        "native_thai_ready": False,
        "revision": REVISION,
        "tensor": name,
        "bits": 4,
        "relative_l2": relative_l2,
        "quantized_cpu_mps_relative_l2": cpu_mps_l2,
        "forward_ms": times,
        "unpack_all_bytes_cpu_mps_parity": True,
        "mps_current_allocated_bytes": torch.mps.current_allocated_memory(),
        "memory_scope": "current_MPS_allocator_not_total_process_or_peak",
        "torch": torch.__version__,
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("x") as file:
        json.dump(report, file, indent=2)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
