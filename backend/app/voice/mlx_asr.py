"""Optional isolated Apple Silicon worker. No audio leaves the machine."""
import asyncio
import json
import os
from pathlib import Path
import platform
import tempfile


def local_paths(settings):
    root = Path(__file__).resolve().parents[2]
    config = {}
    try:
        manifest = root / "local-voice.json"
        if manifest.stat().st_size <= 4096:
            config = json.loads(manifest.read_text())
            if not isinstance(config, dict):
                config = {}
    except (OSError, ValueError):
        pass
    python = Path(settings.mlx_asr_python or config.get("python") or root / ".venv-mlx-asr/bin/python")
    model = Path(settings.mlx_asr_model_path or config.get("model") or root / "models/qwen3-asr-0.6b-8bit")
    return python, model


class MLXASR:
    worker_name = "mlx_worker.py"

    def runtime_paths(self, settings):
        return local_paths(settings)

    def __init__(self):
        self._process = None
        self._lock = asyncio.Lock()
        self._configuration = None
        self._idle_task = None

    def idle_seconds(self, settings):
        return float(getattr(settings, 'mlx_asr_idle_seconds', 60))

    def _cancel_idle(self):
        task, self._idle_task = self._idle_task, None
        if task is not None and task is not asyncio.current_task():
            task.cancel()

    async def _release_after_idle(self, seconds):
        await asyncio.sleep(seconds)
        async with self._lock:
            await self._stop()

    def _schedule_idle(self, settings):
        self._cancel_idle()
        self._idle_task = asyncio.create_task(self._release_after_idle(self.idle_seconds(settings)))

    def available(self, settings):
        if not settings.mlx_asr_enabled or platform.system() != "Darwin" or platform.machine() != "arm64":
            return False
        python, model = self.runtime_paths(settings)
        return python.is_absolute() and model.is_absolute() and python.is_file() and (model / "config.json").is_file()

    async def _stop(self):
        self._cancel_idle()
        process, self._process = self._process, None
        if process and process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            await process.wait()

    async def close(self):
        async with self._lock:
            await self._stop()

    async def preview(self, audio, settings, utterance_id):
        # Preview never loads another model or queues behind an active final decode.
        if self._lock.locked() or self._process is None or self._process.returncode is not None:
            return None
        return await self.transcribe(audio, settings, preview_id=utterance_id)

    async def transcribe(self, audio, settings, *, preview_id=None):
        if not self.available(settings):
            raise RuntimeError("Local MLX speech runtime is not installed")
        if not 0 < len(audio) <= 12 * 1024 * 1024:
            raise ValueError("Invalid audio size")
        async with self._lock:
            self._cancel_idle()
            python, model = self.runtime_paths(settings)
            configuration = (str(python), str(model))
            if configuration != self._configuration:
                await self._stop()
                self._configuration = configuration
            with tempfile.TemporaryDirectory(prefix="niva-mlx-asr-") as folder:
                path = Path(folder) / "input.wav"
                path.write_bytes(audio)
                try:
                    async with asyncio.timeout(settings.mlx_asr_timeout_seconds):
                        for attempt in range(2):
                            if self._process is None or self._process.returncode is not None:
                                env = {key: value for key, value in os.environ.items()
                                       if key in {"PATH", "HOME", "TMPDIR", "LANG", "LC_ALL"}}
                                env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                                           HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false")
                                self._process = await asyncio.create_subprocess_exec(
                                    str(python), "-u", str(Path(__file__).with_name(self.worker_name)), str(model),
                                    stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                                    stderr=asyncio.subprocess.DEVNULL, env=env, limit=32768)
                            process = self._process
                            try:
                                request = {"audio": str(path)}
                                if preview_id is not None:
                                    request['preview_id'] = preview_id
                                process.stdin.write((json.dumps(request) + "\n").encode())
                                await process.stdin.drain()
                                line = await process.stdout.readline()
                                if line:
                                    break
                            except (BrokenPipeError, ConnectionResetError):
                                pass
                            await self._stop()
                            if attempt:
                                raise RuntimeError("Local speech worker exited")
                        result = json.loads(line)
                        text = result.get("text")
                        if result.get("error") or not isinstance(text, str) or len(text) > 8000:
                            raise RuntimeError("Local speech worker returned invalid output")
                        self._schedule_idle(settings)
                        return text.strip()
                except BaseException:
                    await self._stop()
                    raise


mlx_asr = MLXASR()
