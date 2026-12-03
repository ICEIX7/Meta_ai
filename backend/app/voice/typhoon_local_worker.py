"""Private NeMo CPU process. No downloads, tools or network endpoints."""
import contextlib
import json
from pathlib import Path
import select
import sys


def main():
    checkpoint = Path(sys.argv[1]).resolve(strict=True)
    output = sys.stdout
    with contextlib.redirect_stdout(sys.stderr):
        import torch
        import nemo.collections.asr as nemo_asr
        torch.set_num_threads(4)
        model = nemo_asr.models.ASRModel.restore_from(str(checkpoint), map_location="cpu").eval()
    while select.select([sys.stdin], [], [], 300)[0]:
        line = sys.stdin.readline(8193)
        if not line or len(line) > 8192:
            return
        try:
            path = Path(json.loads(line)["audio"]).resolve(strict=True)
            if not 44 < path.stat().st_size <= 12 * 1024 * 1024:
                raise ValueError("Invalid audio")
            with contextlib.redirect_stdout(sys.stderr), torch.inference_mode():
                results = model.transcribe(audio=[str(path)], batch_size=1, verbose=False)
            if isinstance(results, tuple):
                results = results[0]
            text = results[0] if results else ""
            if not isinstance(text, str):
                text = text.text
            payload = {"text": text}
        except Exception:
            payload = {"error": "local_inference_failed"}
        print(json.dumps(payload, ensure_ascii=False), file=output, flush=True)


if __name__ == "__main__":
    main()
