"""Private serial JSONL pipe, not a network service. Run with isolated MLX Python."""
import contextlib
import json
from pathlib import Path
import select
import sys
import time


def main():
    model = Path(sys.argv[1]).resolve(strict=True)
    if not (model / "config.json").is_file():
        raise ValueError("Local model snapshot is missing")
    output = sys.stdout
    with contextlib.redirect_stdout(sys.stderr):
        from mlx_qwen3_asr import Session
        session = Session(model=str(model))
    preview_id, preview_state, preview_samples = None, None, 0
    # Release Metal memory after an idle minute. No background model residency.
    while select.select([sys.stdin], [], [], 60)[0]:
        line = sys.stdin.readline(8193)
        if not line:
            return
        if len(line) > 8192:
            return
        try:
            request = json.loads(line)
            path = Path(request["audio"]).resolve(strict=True)
            if path.stat().st_size > 12 * 1024 * 1024:
                raise ValueError("Audio exceeds size limit")
            with contextlib.redirect_stdout(sys.stderr):
                start = time.perf_counter()
                if request.get('preview_id'):
                    import numpy as np
                    import wave
                    with wave.open(str(path), 'rb') as source:
                        if source.getnchannels()!=1 or source.getsampwidth()!=2 or source.getframerate()!=16000:
                            raise ValueError('Preview requires mono PCM16 16 kHz')
                        pcm = np.frombuffer(source.readframes(source.getnframes()), dtype='<i2').astype(np.float32)/32768
                    if len(pcm)>240000:
                        raise ValueError('Preview exceeds 15 seconds')
                    if request['preview_id']!=preview_id or len(pcm)<preview_samples or preview_state is None:
                        preview_id=request['preview_id']
                        preview_samples=0
                        preview_state=session.init_streaming(chunk_size_sec=1.2,max_context_sec=15,
                            max_new_tokens=96,finalization_mode='latency')
                    preview_state=session.feed_audio(pcm[preview_samples:],preview_state)
                    preview_samples=len(pcm)
                    text=preview_state.text
                else:
                    preview_id, preview_state, preview_samples = None, None, 0
                    result = session.transcribe(str(path), language=None, max_new_tokens=512, verbose=False)
                    text=result.text
            payload = {"text": text, "inference_ms": round((time.perf_counter() - start) * 1000)}
        except Exception:
            payload = {"error": "local_inference_failed"}
        print(json.dumps(payload, ensure_ascii=False), file=output, flush=True)


if __name__ == "__main__":
    main()
