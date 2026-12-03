"""Run only owner-supplied, labelled recordings; never record the microphone."""
import argparse
import asyncio
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.config.settings import settings, isolated_settings
from app.voice.asr import ASRService
from app.voice.assessment import evaluate_cases


async def evaluate(args):
    manifest = Path(args.manifest).resolve()
    if manifest.stat().st_size > 1_000_000:
        raise ValueError("Manifest is too large")
    cases = json.loads(manifest.read_text())
    if not isinstance(cases, list) or not 1 <= len(cases) <= 100:
        raise ValueError("Provide 1 to 100 labelled recordings")
    results = []
    with isolated_settings():
        if not args.allow_cloud:
            settings.typhoon_api_key = ""
        service = ASRService()
        for case in cases:
            expected = case["expected"]
            if not isinstance(expected, str) or len(expected) > 1000:
                raise ValueError("Each recording needs an owner-verified transcript, at most 1000 characters")
            audio_path = (manifest.parent / case["file"]).resolve()
            if not audio_path.is_relative_to(manifest.parent) or audio_path.stat().st_size > 12 * 1024 * 1024:
                raise ValueError("Recording must be inside the manifest folder and at most 12 MB")
            start = time.perf_counter()
            result = await service.transcribe(audio_path.read_bytes(), "audio/wav")
            results.append({"expected": expected, "actual": result["text"],
                            "decision": result["voice_decision"],
                            "latency_ms": (time.perf_counter() - start) * 1000})
    report = evaluate_cases(results)
    report["scope"] = "owner_supplied_recordings_not_live_microphone_certification"
    report["cloud_allowed"] = args.allow_cloud
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    parser.add_argument("--consent-audio", action="store_true", required=True,
                        help="Confirm permission to process all recordings in this manifest")
    parser.add_argument("--allow-cloud", action="store_true",
                        help="Explicitly allow sending these recordings to the configured cloud ASR")
    asyncio.run(evaluate(parser.parse_args()))
