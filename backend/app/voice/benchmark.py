"""Explicit local replay: python -m app.voice.benchmark owner-cases.json."""
import argparse
import asyncio
import json
from pathlib import Path
import time

from app.voice.assessment import evaluate_cases


async def replay(path):
    from app.config.settings import settings
    from app.voice.asr import asr_service
    if not settings.voice_local_only:
        raise ValueError('Enable voice_local_only before replay; no remote ASR is permitted')
    path = Path(path).resolve()
    if path.stat().st_size > 1000000:
        raise ValueError('Manifest too large')
    cases = json.loads(path.read_text())
    if not isinstance(cases, list) or not 1 <= len(cases) <= 100:
        raise ValueError('Provide 1-100 owner-labelled cases')
    rows = []
    try:
        for case in cases:
            clip = (path.parent / case['wav']).resolve()
            if clip.suffix.lower() != '.wav' or clip.stat().st_size > 12000000:
                raise ValueError('Use bounded PCM16 WAV recordings')
            if not isinstance(case.get('expected'), str) or len(case['expected']) > 1000:
                raise ValueError('Provide a bounded owner-labelled reference')
            started = time.monotonic()
            result = await asr_service.transcribe(clip.read_bytes(), 'audio/wav')
            rows.append({'expected': case['expected'], 'actual': result.get('raw_text') or result.get('text', ''),
                'condition': case.get('condition', 'unspecified'), 'decision': result.get('voice_decision', 'discard'),
                'latency_ms': round((time.monotonic()-started)*1000), 'audio_quality': result.get('audio_quality')})
        return evaluate_cases(rows)
    finally:
        await asr_service.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Local, owner-labelled audio replay; never executes commands or saves audio.')
    parser.add_argument('manifest')
    args = parser.parse_args()
    print(json.dumps(asyncio.run(replay(args.manifest)), ensure_ascii=False, indent=2))
