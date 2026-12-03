"""Explicit local-recording experiment, not a live microphone or app integration."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import platform
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--engine", choices=["lfm-mlx", "typhoon-cuda"], default="lfm-mlx")
    parser.add_argument("--language", choices=["en", "th"], help="Owner-labelled recording language; not auto-detected")
    parser.add_argument("--model-directory")
    parser.add_argument("--audio")
    parser.add_argument("--output")
    parser.add_argument("--consent-audio", action="store_true")
    parser.add_argument("--allow-local-model-code", action="store_true")
    args = parser.parse_args()
    if args.check:
        print(json.dumps({"architecture": "experimental_speech_in_speech_out",
                          "platform": platform.system(), "app_integrated": False,
                          "engine": args.engine,
                          "supported_speech_languages": ["en"] if args.engine == "lfm-mlx" else ["th", "en"],
                          "dependencies": {name: importlib.util.find_spec(name) is not None
                                           for name in (("mlx", "mlx_audio") if args.engine == "lfm-mlx" else ("torch", "transformers", "fairseq"))},
                          "requires": "local LFM2.5-Audio snapshot and Apple Silicon" if args.engine == "lfm-mlx" else "reviewed local Typhoon2-Audio snapshot and CUDA",
                          "full_duplex_verified": False}, indent=2))
        return
    if not all((args.model_directory, args.audio, args.output, args.consent_audio, args.language)):
        parser.error("Provide local model, audio, output, language and audio consent, or use --check")
    if args.engine == "lfm-mlx" and args.language != "en":
        parser.error("LFM2.5-Audio does not support Thai speech; the production Thai pipeline is unchanged")
    source, output = Path(args.audio).resolve(strict=True), Path(args.output).resolve()
    if source.stat().st_size > 12 * 1024 * 1024:
        parser.error("Recording exceeds 12 MB")
    if output.exists():
        parser.error("Output already exists; no file was overwritten")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    from app.voice.native_audio import NativeAudioSession, load_local_typhoon
    from app.voice.vad import speech_detector
    if args.engine == "lfm-mlx":
        from app.voice.lfm_native import load_local_lfm
        generate = load_local_lfm(args.model_directory, language=args.language)
    else:
        generate = load_local_typhoon(args.model_directory, allow_model_code=args.allow_local_model_code)
    session = NativeAudioSession(generate, speech_detector.analyze)
    try:
        result = session.reply(source.read_bytes())
        audio = result.pop("audio", None)
        if audio:
            with output.open("xb") as destination:
                destination.write(audio)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    finally:
        session.close()


if __name__ == "__main__":
    main()
