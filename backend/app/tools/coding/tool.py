import asyncio
from pathlib import Path
from typing import Any

from app.tools.base import Tool


class CodingTool(Tool):
    name = "coding"
    capability = "coding"
    description = "Inspect, search, edit, test, and diff code inside the configured workspace"
    schema = {"required": ["action"]}

    def __init__(self, workspace: Path | None = None):
        self.workspace = (workspace or Path.cwd().parent).resolve()
        self._backups: dict[str, str | None] = {}

    async def execute(self, arguments: dict[str, Any]):
        action = str(arguments.get("action") or "")
        if action == "inspect":
            path = self._path(arguments.get("path", "."))
            if path.is_dir():
                return {"path": str(path), "entries": sorted(item.name for item in path.iterdir())[:500]}
            return {"path": str(path), "content": path.read_text(encoding="utf-8")[:100_000]}
        if action == "search":
            query = str(arguments.get("query") or "").strip()
            if not query:
                raise ValueError("Search query is required")
            return await self._run(["rg", "-n", "--hidden", "--glob", "!.git", query, str(self.workspace)])
        if action == "write":
            path = self._path(arguments.get("path"))
            content = arguments.get("content")
            if content is None:
                raise ValueError("File content is required")
            before = path.read_text(encoding="utf-8") if path.exists() else ""
            if arguments.get("dry_run", True):
                return {"dry_run": True, "path": str(path), "before_bytes": len(before.encode()),
                        "after_bytes": len(str(content).encode()), "changed": before != str(content)}
            self._backups[str(path)] = before if path.exists() else None
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(str(content), encoding="utf-8")
            return {"dry_run": False, "path": str(path), "bytes": len(str(content).encode())}
        if action == "patch":
            path = self._path(arguments.get("path"))
            before = path.read_text(encoding="utf-8")
            old = str(arguments.get("old") or "")
            new = str(arguments.get("new") or "")
            if not old or old not in before:
                raise ValueError("Patch anchor was not found; file was not changed")
            after = before.replace(old, new, int(arguments.get("count", 1)))
            if arguments.get("dry_run", True):
                return {"dry_run": True, "path": str(path), "replacements": before.count(old), "changed": before != after}
            self._backups[str(path)] = before
            path.write_text(after, encoding="utf-8")
            return {"dry_run": False, "path": str(path), "changed": True}
        if action == "rollback":
            path = self._path(arguments.get("path"))
            key = str(path)
            if key not in self._backups:
                raise ValueError("No in-session backup exists for this file")
            backup = self._backups.pop(key)
            if backup is None:
                path.unlink(missing_ok=True)
            else:
                path.write_text(backup, encoding="utf-8")
            return {"path": str(path), "rolled_back": True}
        if action == "test":
            suite = str(arguments.get("suite") or "auto")
            command = self._test_command(suite)
            return await self._run(command, cwd=self.workspace, timeout=int(arguments.get("timeout", 120)))
        if action == "diff":
            return await self._run(["git", "diff", "--", str(arguments.get("path") or ".")], cwd=self.workspace)
        raise ValueError(f"Unknown coding action: {action}")

    def _path(self, value) -> Path:
        if not value:
            raise ValueError("Path is required")
        path = Path(str(value)).expanduser()
        resolved = path.resolve() if path.is_absolute() else (self.workspace / path).resolve()
        try:
            resolved.relative_to(self.workspace)
        except ValueError as exc:
            raise PermissionError("Coding tool cannot access paths outside the workspace") from exc
        return resolved

    def _test_command(self, suite: str) -> list[str]:
        if suite == "backend" or (suite == "auto" and (self.workspace / "backend/pyproject.toml").exists()):
            return ["uv", "run", "pytest"]
        if suite == "frontend" or (suite == "auto" and (self.workspace / "frontend/package.json").exists()):
            return ["npm", "run", "typecheck"]
        raise ValueError("No supported test suite found")

    async def _run(self, command: list[str], cwd: Path | None = None, timeout: int = 30):
        process = await asyncio.create_subprocess_exec(
            *command,
            cwd=str(cwd or self.workspace),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)
        except TimeoutError:
            process.kill()
            await process.wait()
            raise TimeoutError(f"Coding command timed out after {timeout} seconds")
        return {"command": command, "returncode": process.returncode,
                "stdout": stdout.decode(errors="replace")[-100_000:], "stderr": stderr.decode(errors="replace")[-40_000:]}


coding_tool = CodingTool()
