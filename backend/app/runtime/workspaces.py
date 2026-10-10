import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.config.settings import settings


class WorkspaceService:
    def __init__(self, state_path: str | Path = "data/project_workspaces.json"):
        self.state_path = Path(state_path)
        if not self.state_path.is_absolute():
            self.state_path = Path.cwd() / self.state_path

    def state(self) -> dict[str, Any]:
        saved = self._read()
        configured = Path(settings.project_workspace_path).expanduser().resolve() if settings.project_workspace_path else None
        if saved.get("selection_cleared") is True:
            configured = None
            settings.project_workspace_path = ""
        saved_current = Path(saved["current"]).resolve() if saved.get("current") else None
        current_path = saved_current if saved_current and saved_current.is_dir() else configured
        current = str(current_path) if current_path and current_path.is_dir() else None
        if current_path and str(current_path) != settings.project_workspace_path:
            settings.project_workspace_path = str(current_path)
            self._rebind(current_path)
        recent = [item for item in saved.get("recent", []) if Path(item.get("path", "")).is_dir()]
        if current and not any(item["path"] == current for item in recent):
            recent.insert(0, self._item(Path(current)))
        return {"current": current, "projects": recent[:12]}

    def select(self, path: str, *, approved: bool = False) -> dict[str, Any]:
        if not approved:
            raise PermissionError("Selecting a project requires explicit owner approval")
        if not path.strip():
            previous = self.state()
            self._write({"current": None, "recent": previous["projects"], "selection_cleared": True,
                         "updated_at": datetime.now(UTC).isoformat()})
            settings.project_workspace_path = ""
            from app.editor.service import editor_context_service
            with editor_context_service.lock:
                editor_context_service.snapshot = None
            return {"current": None, "projects": previous["projects"]}
        resolved = Path(path).expanduser().resolve()
        if not resolved.is_dir():
            raise ValueError("Selected project must be an existing directory")
        if resolved == Path(resolved.anchor):
            raise ValueError("The filesystem root cannot be selected as a project")

        settings.project_workspace_path = str(resolved)
        self._rebind(resolved)

        previous = self._read().get("recent", [])
        recent = [self._item(resolved)] + [item for item in previous if item.get("path") != str(resolved)]
        payload = {"current": str(resolved), "recent": recent[:12], "updated_at": datetime.now(UTC).isoformat()}
        self._write(payload)
        return {"current": str(resolved), "project": recent[0], "projects": recent[:12]}

    @staticmethod
    def _rebind(workspace: Path) -> None:
        from app.project_agent import project_agent_service
        from app.project_intelligence import project_intelligence_service
        from app.tools.coding import coding_tool

        coding_tool.select_workspace(workspace)
        project_intelligence_service.select_workspace(workspace)
        project_agent_service.select_workspace(workspace)

    @staticmethod
    def _item(path: Path) -> dict[str, Any]:
        return {
            "name": path.name or str(path), "path": str(path),
            "git": (path / ".git").exists(), "last_opened_at": datetime.now(UTC).isoformat(),
        }

    def _read(self) -> dict[str, Any]:
        try:
            return json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"current": None, "recent": []}

    def _write(self, payload: dict[str, Any]) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.state_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temporary, self.state_path)


workspace_service = WorkspaceService()
workspace_service.state()
