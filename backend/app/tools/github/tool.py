import asyncio
import subprocess
from pathlib import Path

from app.config.settings import settings
from app.tools.base import Tool


def _git(path: Path, *args: str):
    result = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True, timeout=60, check=False)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "Git command failed")
    return result.stdout.strip()


class GitHubTool(Tool):
    name = "github"
    capability = "github"
    description = "Inspect a Git repository, commit approved changes, and push an approved branch"
    schema = {"type": "object", "required": ["action"], "properties": {
        "action": {"enum": ["status", "commit", "push"]}, "path": {"type": "string"},
        "message": {"type": "string"}, "remote": {"type": "string"}, "branch": {"type": "string"},
        "approved": {"type": "boolean"},
    }}

    async def execute(self, arguments: dict):
        action = str(arguments.get("action") or "")
        default_path = settings.project_workspace_path or Path.cwd()
        path = Path(arguments.get("path") or default_path).expanduser().resolve()
        if action == "status":
            return await asyncio.to_thread(self._status, path)
        if action == "commit":
            if not arguments.get("approved"):
                raise PermissionError("github.commit requires explicit approval")
            message = str(arguments.get("message") or "").strip()
            if not message:
                raise ValueError("Commit message is required")
            return {"commit": await asyncio.to_thread(_git, path, "commit", "-m", message)}
        if action == "push":
            if not arguments.get("approved"):
                raise PermissionError("github.push requires explicit approval")
            remote = str(arguments.get("remote") or "origin")
            branch = str(arguments.get("branch") or _git(path, "branch", "--show-current"))
            return {"push": await asyncio.to_thread(_git, path, "push", remote, branch), "remote": remote, "branch": branch}
        raise ValueError(f"Unknown github action: {action}")

    @staticmethod
    def _status(path: Path):
        return {
            "branch": _git(path, "branch", "--show-current"),
            "status": _git(path, "status", "--short"),
            "remote": _git(path, "remote", "-v"),
        }


github_tool = GitHubTool()
