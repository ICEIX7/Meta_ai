import asyncio
import os
import hashlib
import signal
import tempfile
import stat
from pathlib import Path
from typing import Any

from app.config.settings import settings
from app.project_intelligence.adapters import ProjectAdapterService
from app.project_intelligence.sandbox import ProjectSandbox
from app.tools.base import Tool


class CodingTool(Tool):
    name = "coding"
    capability = "coding"
    description = "Inspect, search, edit, test, and diff code inside the configured workspace"
    schema = {"required": ["action"]}

    def __init__(self, workspace: Path | None = None):
        configured = Path(settings.project_workspace_path).expanduser() if settings.project_workspace_path else None
        self.workspace = (workspace or configured or Path.cwd().parent).resolve()
        self._backups: dict[str, str | None] = {}
        self._revisions: dict[str, str] = {}
        self._written_revisions: dict[str, str] = {}

    def select_workspace(self, workspace: str | Path) -> Path:
        resolved = Path(workspace).expanduser().resolve()
        if not resolved.is_dir():
            raise ValueError("Project workspace must be an existing directory")
        if resolved == self.workspace:
            return resolved
        self.workspace = resolved
        self._backups.clear()
        self._revisions.clear()
        self._written_revisions.clear()
        return resolved

    async def execute(self, arguments: dict[str, Any]):
        action = str(arguments.get("action") or "")
        if action == "inspect":
            path = self._path(arguments.get("path", "."))
            if path.is_dir():
                ignored = {".git", ".niva", ".next", ".venv", "__pycache__", "node_modules", "dist", "build", "out"}
                ignored_files = {
                    ".env", "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock", "bun.lockb",
                    "uv.lock", "cargo.lock", "go.sum", "composer.lock", "poetry.lock",
                }
                entries = sorted(item.name for item in path.iterdir() if item.name not in ignored and item.name.casefold() not in ignored_files)[:500]
                manifests = [
                    name for name in (
                        "package.json", "pyproject.toml", "requirements.txt", "uv.lock", "Cargo.toml",
                        "go.mod", "pom.xml", "docker-compose.yml", "Dockerfile", "README.md",
                    ) if (path / name).is_file()
                ]
                tree: list[str] = []
                for root, directories, files in os.walk(path):
                    relative_root = Path(root).relative_to(path)
                    directories[:] = sorted(name for name in directories if name not in ignored)
                    if len(relative_root.parts) >= 3:
                        directories[:] = []
                    for name in directories:
                        tree.append(f"{(relative_root / name).as_posix()}/")
                    for name in sorted(files):
                        if name.casefold() in ignored_files or name.casefold().startswith(".env."):
                            continue
                        tree.append((relative_root / name).as_posix())
                    if len(tree) >= 800:
                        tree = tree[:800]
                        break
                languages: set[str] = set()
                language_by_suffix = {
                    ".py": "Python", ".ts": "TypeScript", ".tsx": "TypeScript/React",
                    ".js": "JavaScript", ".jsx": "JavaScript/React", ".rs": "Rust",
                    ".go": "Go", ".java": "Java", ".swift": "Swift", ".ino": "Arduino",
                    ".c": "C", ".cc": "C++", ".cpp": "C++", ".h": "C/C++ header", ".hpp": "C++ header",
                }
                for relative in tree:
                    suffix = Path(relative.rstrip("/")).suffix.lower()
                    if suffix in language_by_suffix:
                        languages.add(language_by_suffix[suffix])
                return {
                    "path": str(path),
                    "entries": entries,
                    "manifests": manifests,
                    "languages": sorted(languages),
                    "tree": tree,
                    "truncated": len(tree) >= 800,
                }
            raw = path.read_bytes()
            content = raw.decode("utf-8")
            digest = hashlib.sha256(raw).hexdigest()
            self._revisions[str(path)] = digest
            return {"path": str(path), "content": content[:100_000], "digest": digest}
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
                self._revisions[str(path)] = self.revision(path)
                return {"dry_run": True, "path": str(path), "expected_digest": self._revisions[str(path)], "before_bytes": len(before.encode()),
                        "after_bytes": len(str(content).encode()), "changed": before != str(content)}
            self._check_revision(path, arguments)
            self._backups[str(path)] = before if path.exists() else None
            self._commit(path, str(content), arguments)
            self._written_revisions[str(path)] = self.revision(path)
            self._revisions[str(path)] = self.revision(path)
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
                self._revisions[str(path)] = self.revision(path)
                return {"dry_run": True, "path": str(path), "expected_digest": self._revisions[str(path)], "replacements": before.count(old), "changed": before != after}
            self._check_revision(path, arguments)
            self._backups[str(path)] = before
            self._commit(path, after, arguments)
            self._written_revisions[str(path)] = self.revision(path)
            self._revisions[str(path)] = self.revision(path)
            return {"dry_run": False, "path": str(path), "changed": True}
        if action == "rollback":
            path = self._path(arguments.get("path"))
            key = str(path)
            if key not in self._backups:
                raise ValueError("No in-session backup exists for this file")
            if self.revision(path) != self._written_revisions.get(key):
                raise RuntimeError("File changed since NIVA wrote it; rollback would overwrite owner edits")
            expected = {"expected_digest": self._written_revisions[key]}
            self._check_revision(path, expected)
            backup = self._backups[key]
            if backup is None:
                path.unlink(missing_ok=True)
            else:
                self._commit(path, backup, expected)
            self._backups.pop(key)
            self._revisions[key] = self.revision(path)
            return {"path": str(path), "rolled_back": True}
        if action == "test":
            suite = str(arguments.get("suite") or "auto")
            if suite in {"backend", "frontend"}:
                command = self._test_command(suite)
                return await ProjectSandbox(self.workspace).run(command, cwd=self.workspace, timeout=int(arguments.get("timeout", 120)))
            root, command = ProjectAdapterService(self.workspace).command("test", "" if suite == "auto" else suite)
            return await ProjectSandbox(self.workspace).run(command, cwd=root, timeout=int(arguments.get("timeout", 120)))
        if action == "check":
            task = str(arguments.get("task") or "lint")
            root, command = ProjectAdapterService(self.workspace).command(task, str(arguments.get("adapter") or ""))
            return await ProjectSandbox(self.workspace).run(command, cwd=root, timeout=int(arguments.get("timeout", 120)))
        if action == "sandbox":
            command = [str(part) for part in arguments.get("command") or []]
            cwd = self._path(arguments.get("cwd") or ".")
            return await ProjectSandbox(self.workspace).run(command, cwd=cwd, timeout=int(arguments.get("timeout", 120)))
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

    @staticmethod
    def revision(path: Path) -> str:
        return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else "missing"

    def expected_revision(self, value) -> str:
        path = self._path(value)
        expected = self._revisions.get(str(path))
        if expected is None:
            raise RuntimeError("Inspect or preview the file before proposing a write")
        return expected

    def _check_revision(self, path: Path, arguments):
        from app.executor.safety import check_scope
        check_scope(self.workspace, editing=True)
        from app.editor.service import editor_context_service
        editor_context_service.assert_saved(self.workspace, path)
        expected = arguments.get("expected_digest") or self._revisions.get(str(path))
        if expected is None or expected != self.revision(path):
            raise RuntimeError("File changed or was not inspected; read it again before writing")

    def _test_command(self, suite: str) -> list[str]:
        if suite == "backend" or (suite == "auto" and (self.workspace / "backend/pyproject.toml").exists()):
            return ["uv", "run", "pytest"]
        if suite == "frontend" or (suite == "auto" and (self.workspace / "frontend/package.json").exists()):
            return ["npm", "run", "typecheck"]
        raise ValueError("No supported test suite found")

    def _commit(self, path: Path, content: str, arguments):
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, staging = tempfile.mkstemp(prefix=".niva-write-", dir=path.parent)
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            if path.exists():
                os.chmod(staging, stat.S_IMODE(path.stat().st_mode))
            self._check_revision(path, arguments)
            os.replace(staging, path)
        finally:
            Path(staging).unlink(missing_ok=True)

    async def _run(self, command: list[str], cwd: Path | None = None, timeout: int = 30):
        process = await asyncio.create_subprocess_exec(
            *command,
            cwd=str(cwd or self.workspace),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            start_new_session=True,
        )
        try:
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)
        except (TimeoutError, asyncio.CancelledError):
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            await process.wait()
            raise
        return {"command": command, "returncode": process.returncode,
                "stdout": stdout.decode(errors="replace")[-100_000:], "stderr": stderr.decode(errors="replace")[-40_000:]}


coding_tool = CodingTool()
