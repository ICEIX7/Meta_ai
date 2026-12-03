import json
import os
import threading
import time
from functools import wraps
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.config.settings import settings


def synchronized(method):
    @wraps(method)
    def locked(self, *args, **kwargs):
        with self.lock:
            return method(self, *args, **kwargs)
    return locked


class WorkspaceService:
    def __init__(self, state_path: str | Path = "data/project_workspaces.json"):
        self.lock = threading.RLock()
        self.automatic = {}
        self.state_path = Path(state_path)
        if not self.state_path.is_absolute():
            self.state_path = Path.cwd() / self.state_path

    @synchronized
    def state(self, chat_id: str = "") -> dict[str, Any]:
        saved = self._read()
        if chat_id:
            bindings = saved.get("chat_bindings") or {}
            default_bound = bindings.get("default")
            default_current = (str(Path(default_bound).resolve())
                               if default_bound and Path(default_bound).is_dir() else None)
            if chat_id in self.automatic:
                record = self.automatic[chat_id]
                if record.get("path") and time.monotonic()-record.get("seen", 0)>90:
                    record.update(path=None, reason="observation_expired")
                current = record.get("path")
                if current and not Path(current).is_dir():
                    record.update(path=None, reason="path_unavailable")
                    current = None
                if not current and default_current:
                    current = default_current
                recent=[item for item in saved.get("recent", []) if Path(item.get("path", "")).is_dir()][:12]
                if current and not any(item.get("path")==current for item in recent):
                    recent=[self._item(Path(current)),*recent][:12]
                using_default = not record.get("path") and bool(default_current)
                return {"current": current, "projects": recent,
                        "association": {"mode": "default" if using_default else "automatic",
                                        "reason": "owner_default_project" if using_default else record.get("reason"),
                                        "app": record.get("app")}}
            bound = bindings.get(chat_id) or default_current
            current = str(Path(bound).resolve()) if bound and Path(bound).is_dir() else None
            return {"current": current, "projects": [item for item in saved.get("recent", []) if Path(item.get("path", "")).is_dir()][:12]}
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

    @synchronized
    def bind_chat(self, chat_id: str, path: str, *, approved: bool = False):
        if not approved:
            raise PermissionError("Binding a chat project requires owner approval")
        if not chat_id.strip() or len(chat_id) > 100:
            raise ValueError("Invalid chat ID")
        resolved = Path(path).expanduser().resolve() if path.strip() else None
        if resolved and (not resolved.is_dir() or resolved == Path(resolved.anchor)):
            raise ValueError("Select an existing project directory, not the filesystem root")
        saved = self._read()
        self.automatic.pop(chat_id, None)
        bindings = dict(saved.get("chat_bindings") or {})
        if chat_id not in bindings and len(bindings) >= 100:
            raise ValueError("Chat project limit reached")
        bindings[chat_id] = str(resolved) if resolved else None
        saved["chat_bindings"] = bindings
        if resolved:
            saved["recent"] = [self._item(resolved)] + [item for item in saved.get("recent", []) if item.get("path") != str(resolved)]
            saved["recent"] = saved["recent"][:12]
        self._write(saved)
        return self.state(chat_id)

    @synchronized
    def is_authorized(self, path):
        requested = str(Path(path).expanduser().resolve())
        saved = self._read()
        for chat in list(self.automatic):
            if self.state(chat).get("current")==requested:
                return True
        return requested in {str(value) for chat, value in (saved.get("chat_bindings") or {}).items() if value and chat not in self.automatic} or requested == self.state().get("current")

    @synchronized
    def select(self, path: str, *, approved: bool = False) -> dict[str, Any]:
        if not approved:
            raise PermissionError("Selecting a project requires explicit owner approval")
        if not path.strip():
            previous = self.state()
            self._write({"chat_bindings": self._read().get("chat_bindings", {}), "current": None, "recent": previous["projects"], "selection_cleared": True,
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
        payload = {"chat_bindings": self._read().get("chat_bindings", {}), "current": str(resolved), "recent": recent[:12], "updated_at": datetime.now(UTC).isoformat()}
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
