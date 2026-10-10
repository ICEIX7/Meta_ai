import asyncio
import os
import shutil
import signal
import sys
from pathlib import Path
from typing import Any


ALLOWED_EXECUTABLES = {
    "uv", "pytest", "python", "python3", "ruff", "mypy",
    "npm", "pnpm", "yarn", "node", "npx",
    "cargo", "go", "mvn", "gradle", "./gradlew", "swift",
    "cmake", "ctest", "make", "git", "tsc",
}


class ProjectSandbox:
    """Bounded, shell-free command runner for project checks."""

    def __init__(self, workspace: str | Path):
        self.workspace = Path(workspace).resolve()

    async def run(self, command: list[str], *, cwd: str | Path | None = None, timeout: int = 120) -> dict[str, Any]:
        if not command or command[0] not in ALLOWED_EXECUTABLES:
            raise PermissionError("Sandbox command is not in the project allowlist")
        working = Path(cwd or self.workspace).resolve()
        try:
            working.relative_to(self.workspace)
        except ValueError as exc:
            raise PermissionError("Sandbox working directory is outside the project") from exc
        safe_timeout = max(1, min(int(timeout), 600))
        executable = command[0]
        resolved_executable = shutil.which(executable)
        if resolved_executable is None and executable in {"python", "python3"}:
            resolved_executable = sys.executable
        if resolved_executable is None and executable.startswith("./"):
            candidate = (working / executable).resolve()
            try:
                candidate.relative_to(self.workspace)
            except ValueError as exc:
                raise PermissionError("Sandbox executable is outside the project") from exc
            if candidate.is_file() and os.access(candidate, os.X_OK):
                resolved_executable = str(candidate)
        if resolved_executable is None:
            raise FileNotFoundError(f"Sandbox executable is unavailable: {executable}")
        safe_env_names = {"PATH", "HOME", "TMPDIR", "LANG", "LC_ALL", "VIRTUAL_ENV", "SYSTEMROOT", "COMSPEC", "PATHEXT"}
        env = {key: value for key, value in os.environ.items() if key in safe_env_names}
        env.update({"CI": "1", "NIVA_SANDBOX": "1", "PYTHONUNBUFFERED": "1"})
        process = await asyncio.create_subprocess_exec(
            resolved_executable, *command[1:], cwd=str(working), env=env,
            stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            start_new_session=True,
        )
        timed_out = False
        try:
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=safe_timeout)
        except TimeoutError:
            timed_out = True
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            stdout, stderr = await process.communicate()
        except asyncio.CancelledError:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            await process.communicate()
            raise
        return {
            "command": command, "executable": resolved_executable, "cwd": str(working), "returncode": process.returncode,
            "ok": process.returncode == 0 and not timed_out, "timed_out": timed_out,
            "stdout": stdout.decode(errors="replace")[-100_000:],
            "stderr": stderr.decode(errors="replace")[-40_000:],
        }
