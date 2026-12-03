"""Local-only fast speech recognition measurement; never dispatch tools."""
import asyncio
import json
from pathlib import Path
import sys
import time
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


async def main():
    from app.config.settings import settings, isolated_settings
    from app.voice.asr import asr_service
    from app.voice.mlx_asr import mlx_asr
    try:
        with isolated_settings():
            settings.typhoon_api_key = ""
            settings.mlx_asr_enabled = True
            if not mlx_asr.available(settings):
                raise RuntimeError("Local MLX recognizer required")
            for name in sys.argv[1:]:
                started = time.perf_counter()
                result = await asr_service.transcribe(Path(name).read_bytes(), "audio/wav")
                print(json.dumps({"text": result.get("text"), "decision": result.get("voice_decision"),
                      "provider": result.get("provider"), "elapsed_ms": (time.perf_counter() - started) * 1000,
                      "tools_executed": False}, ensure_ascii=False), flush=True)
    finally:
        await asr_service.close()


if __name__ == "__main__":
    asyncio.run(main())
