"""Explicit, offline numerical port experiment; never runs downloaded model code."""
import argparse
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--tensor", default="llama_model.model.layers.0.self_attn.q_proj.weight")
    parser.add_argument("--output", required=True)
    parser.add_argument("--bits", choices=[4, 8], type=int, default=4)
    parser.add_argument("--report")
    args = parser.parse_args()
    # M5 defaults can use reduced-precision FP32 matmul. Establish the port's
    # full-precision baseline before comparing quantization error.
    os.environ["MLX_ENABLE_TF32"] = "0"
    if args.report and Path(args.report).exists():
        parser.error("Report already exists; no files were overwritten")
    from app.voice.typhoon_weights import probe_linear
    report = probe_linear(args.snapshot, args.tensor, args.output, bits=args.bits)
    serialized = json.dumps(report, indent=2)
    if args.report:
        with Path(args.report).open("x") as output:
            output.write(serialized + "\n")
    print(serialized)


if __name__ == "__main__":
    main()
