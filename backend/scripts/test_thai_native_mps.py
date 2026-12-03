"""Explicit offline whole-model Thai audio experiment; not a live app mode."""
import argparse
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True)
    parser.add_argument("--tokenizer", required=True)
    parser.add_argument("--fairseq", required=True)
    parser.add_argument("--generated", required=True)
    parser.add_argument("--allow-reviewed-model-code", action="store_true")
    parser.add_argument("--check-build", action="store_true")
    parser.add_argument("--audio")
    parser.add_argument("--followup-audio")
    parser.add_argument("--output")
    parser.add_argument("--consent-audio", action="store_true")
    parser.add_argument("--mlx-python")
    parser.add_argument("--mlx-model")
    args = parser.parse_args()
    if not args.allow_reviewed_model_code:
        parser.error("Explicit approval to execute the pinned model code is required")
    if bool(args.mlx_python) != bool(args.mlx_model):
        parser.error("Provide both MLX Python and MLX model, or neither")
    for name in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_HUB_DISABLE_TELEMETRY"):
        os.environ[name] = "1"
    os.environ["HF_HOME"] = str(Path(args.generated).resolve().parent / "hf-cache")
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    if not args.check_build and not all((args.audio, args.output, args.consent_audio)):
        parser.error("Provide local audio, a new output path and audio consent")
    if args.output and (Path(args.output).exists() or Path(args.output).with_suffix(".json").exists()):
        parser.error("Output already exists")
    if args.followup_audio and args.output:
        followup = Path(args.output).with_stem(Path(args.output).stem + "-followup")
        if followup.exists() or followup.with_suffix(".json").exists():
            parser.error("Follow-up output already exists")
    import torch
    from app.voice.typhoon_mps import build_empty, load_weights, reply
    from app.voice.quanto_mps import mps_unpack_compatibility

    model = build_empty(args.snapshot, args.tokenizer, args.fairseq, args.generated)
    print(json.dumps({"parameters": sum(parameter.numel() for parameter in model.parameters()),
                      "meta_parameters": sum(parameter.numel() for parameter in model.parameters() if parameter.is_meta),
                      "native_thai_verified": False}), flush=True)
    if args.check_build:
        return
    if not torch.backends.mps.is_available():
        raise RuntimeError("MPS unavailable")
    # Stay below Apple's recommended GPU working set; never disable the MPS
    # high-watermark protection to force a model through an allocation failure.
    torch.mps.set_per_process_memory_fraction(0.50 if args.mlx_model else 0.90)
    import soundfile as sf
    import numpy as np
    import resource

    paths = [Path(value).resolve(strict=True) for value in (args.audio, args.followup_audio) if value]
    for audio_path in paths:
        samples, rate = sf.read(audio_path)
        if rate != 16000 or samples.ndim != 1 or not 1600 <= len(samples) <= 16000 * 20 or not np.isfinite(samples).all():
            raise ValueError("Use finite mono 16-kHz audio between 0.1 and 20 seconds")
    backbone = None
    audio_cache = {}
    try:
        with mps_unpack_compatibility():
            model = load_weights(model, args.snapshot, audio_only=bool(args.mlx_model))
            if args.mlx_model:
                from app.voice.typhoon_mlx import PersistentBackbone
                backbone = PersistentBackbone(python=args.mlx_python, model=args.mlx_model)
            conversation = [{"role": "system", "content": "คุณคือนีว่า ตอบเป็นภาษาไทยสั้น ๆ ไม่เกินหนึ่งประโยค"}]
            for turn, audio_path in enumerate(paths):
                conversation.append({"role": "user", "content": [{"type": "audio", "audio_url": str(audio_path)}]})
                result = reply(model, conversation, backbone=backbone, audio_cache=audio_cache)
                conversation.append({"role": "assistant", "content": result["text"]})
                output = Path(args.output)
                if turn:
                    output = output.with_stem(output.stem + "-followup")
                output_audio = result.pop("audio")
                samples = np.asarray(output_audio["array"], dtype=np.float32)
                rate = output_audio["sampling_rate"]
                if samples.ndim != 1 or not 0 < len(samples) <= rate * 60 or not np.isfinite(samples).all():
                    raise ValueError("Invalid generated audio")
                with output.open("xb") as stream:
                    sf.write(stream, samples, rate, format="WAV", subtype="PCM_16")
                result["metrics"]["process_max_rss_bytes_macos"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                result["metrics"]["mps_driver_bytes_at_end"] = torch.mps.driver_allocated_memory()
                result["metrics"]["mps_allocated_bytes_at_end"] = torch.mps.current_allocated_memory()
                result.update(architecture="direct_audio_embeddings_to_hidden_states_to_speech_units",
                              app_integrated=False, full_duplex_verified=False, turn=turn + 1)
                with output.with_suffix(".json").open("x") as stream:
                    json.dump(result, stream, ensure_ascii=False, indent=2)
                print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
                torch.mps.empty_cache()
    finally:
        audio_cache.clear()
        if backbone is not None:
            backbone.close()


if __name__ == "__main__":
    main()
