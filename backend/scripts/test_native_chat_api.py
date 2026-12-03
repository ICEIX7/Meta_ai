"""Explicit local API smoke test using an existing consented WAV, not a microphone."""
import argparse
import asyncio
import base64
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


async def run(args):
    from fastapi import FastAPI
    from httpx import ASGITransport, AsyncClient
    from app.api.native_chat import router
    from app.api.security import LocalAPISecurity, api_token
    from app.voice.native_chat import native_chat

    app = FastAPI()
    app.add_middleware(LocalAPISecurity)
    app.include_router(router, prefix="/runtime/native-chat")
    output = Path(args.output)
    if output.exists() or output.with_suffix(".json").exists():
        raise ValueError("Output exists")
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://localhost") as client:
            assert (await client.get("/runtime/native-chat/status")).status_code == 401
            client.headers["X-Niva-API-Token"] = api_token()
            status = (await client.get("/runtime/native-chat/status")).json()
            assert status["available"] and not status["tools_enabled"]
            response = await client.post("/runtime/native-chat/start")
            response.raise_for_status()
            session = response.json()["session"]
            for index, path in enumerate(filter(None, (args.audio, args.followup_audio))):
                started = time.perf_counter()
                response = await client.post(f"/runtime/native-chat/{session}/turn", content=Path(path).read_bytes(), headers={"Content-Type": "audio/wav"})
                response.raise_for_status()
                result = response.json()
                result["api_elapsed_ms"] = (time.perf_counter() - started) * 1000
                if result["status"] != "ok":
                    raise RuntimeError(result)
                target = output if not index else output.with_stem(output.stem + "-followup")
                if result.get("kind") == "command":
                    assert result.get("requires_dispatch") is True and "audio_base64" not in result
                else:
                    with target.open("xb") as stream:
                        stream.write(base64.b64decode(result.pop("audio_base64"), validate=True))
                with target.with_suffix(".json").open("x") as stream:
                    json.dump(result, stream, ensure_ascii=False, indent=2)
                print(json.dumps(result, ensure_ascii=False), flush=True)
            worker = native_chat.process
            directory = Path(native_chat.directory.name)
            response = await client.post(f"/runtime/native-chat/{session}/stop")
            assert response.status_code == 200 and worker.returncode is not None and not directory.exists()
            print("Authenticated native API, audio reply and process cleanup verified", flush=True)
    finally:
        await native_chat.stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audio", required=True)
    parser.add_argument("--followup-audio")
    parser.add_argument("--output", required=True)
    parser.add_argument("--consent-audio", action="store_true", required=True)
    asyncio.run(run(parser.parse_args()))
