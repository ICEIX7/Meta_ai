"""One offline MLX backbone turn over private local embedding files, not ASR."""
import argparse
import json
import os
from pathlib import Path
import select
import sys
import time


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--max-tokens", type=int, default=64)
    parser.add_argument("--keep-alive", action="store_true")
    parser.add_argument("--forced-tokens", default="null")
    parser.add_argument("--speech-only", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.max_tokens <= 80:
        raise ValueError("Invalid token limit")
    for name in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_HUB_DISABLE_TELEMETRY"):
        os.environ[name] = "1"
    import numpy as np
    import mlx.core as mx
    from mlx_lm.utils import load_model

    mx.set_memory_limit(6 * 1024**3)
    mx.set_cache_limit(256 * 1024**2)
    started = time.monotonic()
    model, _ = load_model(Path(args.model).resolve(strict=True), trust_remote_code=False)
    loaded_at = time.monotonic()
    root = Path(args.input).resolve(strict=True).parent
    request = {"input": args.input, "output": args.output, "max_tokens": args.max_tokens,
               "forced_tokens": json.loads(args.forced_tokens), "speech_only": args.speech_only}
    load_ms = (loaded_at - started) * 1000
    while True:
        source = Path(request["input"]).resolve(strict=True)
        output = Path(request["output"]).resolve()
        max_tokens = request["max_tokens"]
        forced = request.get("forced_tokens")
        speech_only = request.get("speech_only") is True
        if forced is not None and (not isinstance(forced, list) or not 1 <= len(forced) <= 80
                or any(type(token) is not int or not 0 <= token < 128000 for token in forced)):
            raise ValueError("Invalid forced speech content")
        if (source.parent != root or output.parent != root or source.stat().st_size > 34 * 1024**2
                or output.exists() or not 1 <= max_tokens <= 80):
            raise ValueError("Invalid embedding input or output")
        embeddings = np.load(source, allow_pickle=False)
        if (embeddings.dtype != np.float16 or embeddings.ndim != 3 or embeddings.shape[0] != 1
                or not 1 <= embeddings.shape[1] <= 4096 or embeddings.shape[2] != 4096
                or not np.isfinite(embeddings).all()):
            raise ValueError("Invalid audio-context embeddings")
        turn_started = time.monotonic()
        cache = model.make_cache()
        inputs = mx.array([[0]])
        encoded = mx.array(embeddings)
        tokens, states = [], []
        if speech_only:
            if forced is None or embeddings.shape[1] > 80:
                raise ValueError("Invalid direct speech context")
            # The trained synthesizer consumes every assistant-text hidden state,
            # not the previous-token predictor states used during generation.
            hidden = model.model(inputs, cache=cache, input_embeddings=encoded)
            mx.eval(hidden)
            states = [np.array(hidden[0])]
            tokens = forced
        for step in range(0 if speech_only else len(forced) if forced is not None else max_tokens):
            hidden = model.model(inputs, cache=cache, input_embeddings=encoded)[:, -1:, :]
            token = mx.array([forced[step]]) if forced is not None else mx.argmax(model.lm_head(hidden)[:, -1], axis=-1)
            mx.eval(token, hidden)
            states.append(np.array(hidden[0]))
            number = token.item()
            if number in {128001, 128008, 128009}:
                break
            tokens.append(number)
            inputs = token.reshape(1, 1)
            encoded = None
        if not tokens:
            raise ValueError("Backbone produced no answer")
        with output.open("xb") as stream:
            np.save(stream, np.concatenate(states, axis=0).astype(np.float16), allow_pickle=False)
        print(json.dumps({"tokens": tokens, "model_load_ms": load_ms,
                          "backbone_ms": (time.monotonic() - turn_started) * 1000,
                          "metal_peak_bytes": mx.get_peak_memory()}), flush=True)
        del cache, embeddings, hidden, states
        mx.clear_cache()
        if not args.keep_alive or not select.select([sys.stdin], [], [], 60)[0]:
            break
        line = sys.stdin.readline(8193)
        if not line or len(line) > 8192:
            break
        request = json.loads(line)
        load_ms = 0


if __name__ == "__main__":
    main()
