"""Bounded private-process MLX backbone bridge; no text/audio network requests."""
import json
import os
from pathlib import Path
import subprocess
import select
import tempfile
import time


class PersistentBackbone:
    """Serial experimental session; explicit close releases GPU and private files."""

    def __init__(self, *, python, model):
        self.python = Path(python).expanduser().absolute()
        self.model = Path(model).resolve(strict=True)
        if not self.python.is_file() or not (self.model / "config.json").is_file():
            raise ValueError("Local MLX runtime or checkpoint is missing")
        self.directory = tempfile.TemporaryDirectory(prefix="niva-mlx-native-session-")
        self.process = None
        self.errors = None
        self.counter = 0
        self.closed = False

    def __call__(self, embeddings, *, max_tokens=64, cancelled=None, forced_tokens=None, speech_only=False):
        import numpy as np

        embeddings = np.asarray(embeddings)
        if (self.closed or embeddings.dtype != np.float16 or embeddings.ndim != 3
                or embeddings.shape[0] != 1 or not 1 <= embeddings.shape[1] <= 4096
                or embeddings.shape[2] != 4096 or not np.isfinite(embeddings).all()
                or not 1 <= max_tokens <= 80):
            raise ValueError("Invalid or closed native session")
        if cancelled is not None and cancelled.is_set():
            raise InterruptedError("Native audio turn interrupted")
        if forced_tokens is not None and (not isinstance(forced_tokens, list) or not 1 <= len(forced_tokens) <= max_tokens
                or any(type(token) is not int or not 0 <= token < 128000 for token in forced_tokens)):
            raise ValueError("Invalid forced speech tokens")
        if speech_only and (forced_tokens is None or embeddings.shape[1] > 80):
            raise ValueError("Invalid direct speech embeddings")
        self.counter += 1
        root = Path(self.directory.name)
        source, output = root / f"input-{self.counter}.npy", root / f"output-{self.counter}.npy"
        try:
            np.save(source, embeddings, allow_pickle=False)
            if self.process is None or self.process.poll() is not None:
                if self.process:
                    self.process.wait()
                if self.errors:
                    self.errors.close()
                self.errors = tempfile.TemporaryFile()
                env = {key: value for key, value in os.environ.items()
                       if key in {"PATH", "HOME", "TMPDIR", "LANG", "LC_ALL"}}
                env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                           HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false")
                self.process = subprocess.Popen([
                    str(self.python), str(Path(__file__).with_name("typhoon_mlx_worker.py")),
                    "--model", str(self.model), "--input", str(source), "--output", str(output),
                    "--max-tokens", str(max_tokens), "--keep-alive",
                    "--forced-tokens", json.dumps(forced_tokens),
                    *(["--speech-only"] if speech_only else []),
                ], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.errors, env=env)
            else:
                self.process.stdin.write((json.dumps({"input": str(source), "output": str(output),
                                                      "max_tokens": max_tokens, "forced_tokens": forced_tokens,
                                                      "speech_only": speech_only}) + "\n").encode())
                self.process.stdin.flush()
            deadline = time.monotonic() + 120
            while True:
                if cancelled is not None and cancelled.is_set():
                    raise InterruptedError("Native audio turn interrupted")
                if time.monotonic() > deadline:
                    raise TimeoutError("MLX backbone exceeded 120 seconds")
                if select.select([self.process.stdout], [], [], 0.1)[0]:
                    line = self.process.stdout.readline(16001)
                    if not line or len(line) > 16000:
                        self.errors.seek(0)
                        raise RuntimeError("MLX session failed: " + self.errors.read().decode(errors="replace")[-2000:])
                    break
            response = json.loads(line)
            if not output.is_file() or output.stat().st_size > 1024**2:
                raise ValueError("Missing or oversized native hidden states")
            hidden = np.load(output, allow_pickle=False)
            tokens = response.get("tokens")
            if (not isinstance(tokens, list) or not 1 <= len(tokens) <= max_tokens
                    or any(type(value) is not int or not 0 <= value < 128256 for value in tokens)
                    or hidden.dtype != np.float16 or hidden.shape not in ({(embeddings.shape[1], 4096)} if speech_only else {(len(tokens), 4096), (len(tokens) + 1, 4096)})
                    or not np.isfinite(hidden).all()):
                raise ValueError("Invalid generated hidden states")
            if forced_tokens is not None and tokens != forced_tokens:
                raise ValueError("Speech content changed")
            return {"tokens": tokens, "hidden": hidden, "metrics": {
                key: response[key] for key in ("model_load_ms", "backbone_ms", "metal_peak_bytes")
                if isinstance(response.get(key), (int, float)) and np.isfinite(response[key]) and response[key] >= 0}}
        except BaseException:
            self.close()
            raise
        finally:
            source.unlink(missing_ok=True)
            output.unlink(missing_ok=True)

    def close(self):
        self.closed = True
        if self.process:
            if self.process.poll() is None:
                self.process.kill()
            self.process.wait()
            for stream in (self.process.stdin, self.process.stdout):
                if stream:
                    stream.close()
        if self.errors:
            self.errors.close()
        self.directory.cleanup()


def run_backbone(embeddings, *, python, model, max_tokens=64, cancelled=None):
    import numpy as np

    embeddings = np.asarray(embeddings)
    if (embeddings.dtype != np.float16 or embeddings.ndim != 3 or embeddings.shape[0] != 1
            or not 1 <= embeddings.shape[1] <= 4096 or embeddings.shape[2] != 4096
            or not np.isfinite(embeddings).all() or not 1 <= max_tokens <= 80):
        raise ValueError("Invalid backbone input")
    if cancelled is not None and cancelled.is_set():
        raise InterruptedError("Native audio turn interrupted")
    # Preserve the venv executable path: resolving its symlink selects the base
    # interpreter and silently loses the isolated environment's dependencies.
    executable, snapshot = Path(python).expanduser().absolute(), Path(model).resolve(strict=True)
    if not executable.is_file() or not (snapshot / "config.json").is_file():
        raise ValueError("Local MLX runtime or checkpoint is missing")
    env = {key: value for key, value in os.environ.items()
           if key in {"PATH", "HOME", "TMPDIR", "LANG", "LC_ALL"}}
    env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
               TOKENIZERS_PARALLELISM="false")
    with tempfile.TemporaryDirectory(prefix="niva-audio-embeddings-") as folder:
        source, destination = Path(folder) / "input.npy", Path(folder) / "hidden.npy"
        np.save(source, embeddings, allow_pickle=False)
        process = subprocess.Popen([
            str(executable), str(Path(__file__).with_name("typhoon_mlx_worker.py")),
            "--model", str(snapshot), "--input", str(source), "--output", str(destination),
            "--max-tokens", str(max_tokens),
        ], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        deadline = time.monotonic() + 120
        try:
            while True:
                if cancelled is not None and cancelled.is_set():
                    raise InterruptedError("Native audio turn interrupted")
                if time.monotonic() > deadline:
                    raise TimeoutError("MLX backbone exceeded 120 seconds")
                try:
                    output, error = process.communicate(timeout=0.1)
                    break
                except subprocess.TimeoutExpired:
                    continue
            if process.returncode:
                raise RuntimeError("MLX backbone failed: " + error.decode(errors="replace")[-2000:])
            if len(output) > 16000 or not destination.is_file() or destination.stat().st_size > 1024**2:
                raise ValueError("Invalid MLX backbone response")
            response = json.loads(output)
            tokens = response.get("tokens")
            hidden = np.load(destination, allow_pickle=False)
            if (not isinstance(tokens, list) or not 1 <= len(tokens) <= max_tokens
                    or any(type(value) is not int or not 0 <= value < 128256 for value in tokens)
                    or hidden.dtype != np.float16 or hidden.shape not in {(len(tokens), 4096), (len(tokens) + 1, 4096)}
                    or not np.isfinite(hidden).all()):
                raise ValueError("Invalid generated hidden states")
            return {"tokens": tokens, "hidden": hidden, "metrics": {
                key: response[key] for key in ("model_load_ms", "backbone_ms", "metal_peak_bytes")
                if isinstance(response.get(key), (int, float)) and np.isfinite(response[key]) and response[key] >= 0}}
        finally:
            if process.poll() is None:
                process.kill()
            process.wait()
