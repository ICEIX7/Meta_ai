import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


VALID_MODES = {"observe", "plan", "execute", "autopilot"}


class ProjectSessionStore:
    def __init__(self, workspace: Path):
        self.workspace = workspace.resolve()
        self.path = self.workspace / ".niva" / "project-session.json"

    def get(self) -> dict[str, Any] | None:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def start(
        self, objective: str, *, mode: str = "plan", scope: list[str] | None = None,
        constraints: list[str] | None = None, autopilot_approved: bool = False,
    ) -> dict[str, Any]:
        if mode not in VALID_MODES:
            raise ValueError(f"Unknown project mode: {mode}")
        if mode == "autopilot" and not autopilot_approved:
            raise PermissionError("Autopilot requires explicit owner approval")
        now = datetime.now(UTC).isoformat()
        session = {
            "id": str(uuid.uuid4()), "objective": objective.strip(), "mode": mode,
            "status": "active", "scope": self._normalize_scope(scope or ["."]),
            "constraints": constraints or [], "autopilot_approved": bool(autopilot_approved),
            "steps": [], "current_step": None, "changed_files": [], "test_results": [],
            "action_count": 0, "execution_seconds": 0.0,
            "created_at": now, "updated_at": now,
        }
        if not session["objective"]:
            raise ValueError("Project objective is required")
        self.save(session)
        return session

    def update(self, **changes: Any) -> dict[str, Any]:
        session = self.get()
        if not session:
            raise ValueError("No active project session")
        session.update(changes)
        session["updated_at"] = datetime.now(UTC).isoformat()
        self.save(session)
        return session

    def save(self, session: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(session, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(temporary, self.path)

    def _normalize_scope(self, scope: list[str]) -> list[str]:
        normalized = []
        for value in scope:
            path = (self.workspace / value).resolve() if not Path(value).is_absolute() else Path(value).resolve()
            try:
                normalized.append(path.relative_to(self.workspace).as_posix() or ".")
            except ValueError as exc:
                raise PermissionError("Project scope must stay inside the workspace") from exc
        return list(dict.fromkeys(normalized)) or ["."]
