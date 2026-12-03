import hmac
import json
import os
import secrets
import time
import uuid
import threading
from functools import wraps
from pathlib import Path

from app.project_intelligence.service import ProjectIntelligenceService


def synchronized(method):
    @wraps(method)
    def locked(self, *args, **kwargs):
        with self.lock:
            return method(self, *args, **kwargs)
    return locked


class EditorContextService:
    """Explicitly shared buffers stay in memory and expire; dirty-file guards persist until save."""
    def __init__(self, token_path="data/editor-token"):
        self.token_path = Path(token_path)
        self.workspace_path = self.token_path.with_name("editor-workspaces.json")
        self.snapshot = None
        self.dirty_paths = set()
        self.versions = {}
        self.session_id = ""
        self.lock = threading.RLock()
        self.last_seen = 0.0
        self.work_activity = None
        self.work_seen = 0.0
        self.observed_workspace = None
        self.observed_folder = None
        self.workspace_seen = 0.0
        self._load_workspace()

    def _load_workspace(self):
        try:
            value = json.loads(self.workspace_path.read_text())
            folder = Path(str(value.get("folder") or "")).expanduser().resolve()
            workspace = Path(str(value.get("workspace") or "")).expanduser().resolve()
            if folder.is_dir() and workspace.is_dir() and (folder == workspace or workspace in folder.parents):
                self.observed_workspace = str(workspace)
                self.observed_folder = str(folder)
        except (OSError, ValueError, TypeError):
            pass

    def _persist_workspace(self):
        self.workspace_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.workspace_path.with_suffix(".tmp")
        descriptor = os.open(temporary, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "w") as stream:
            json.dump({"workspace": self.observed_workspace, "folder": self.observed_folder}, stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, self.workspace_path)

    @synchronized
    def observe_workspace(self, workspace):
        from app.runtime.project_discovery import project_root
        root = project_root(workspace)
        if not root:
            raise ValueError("No safe local project root was found")
        self.observed_workspace = root
        self.observed_folder = str(Path(workspace).expanduser().resolve())
        self.workspace_seen = time.monotonic()
        self._persist_workspace()
        return self.workspace_metadata()

    @synchronized
    def workspace_metadata(self):
        if not self.observed_workspace:
            return {"available": False}
        connected = bool(self.workspace_seen and time.monotonic() - self.workspace_seen <= 12)
        return {"available": True, "workspace": self.observed_workspace, "folder": self.observed_folder,
                "connected": connected, "stale": not connected,
                "source": "paired_editor_workspace_metadata" if connected else "persisted_editor_workspace"}

    @synchronized
    def publish_work_activity(self, activity):
        self.work_activity = activity
        self.work_seen = time.monotonic()
        return {"available": activity is not None}

    @synchronized
    def current_work_activity(self):
        if self.work_activity is None or time.monotonic() - self.work_seen > 30:
            return {"available": False}
        return {"available": True, "source": "owner_enabled_vscode_work_coach", **self.work_activity}

    @synchronized
    def start_session(self):
        self.session_id = str(uuid.uuid4())
        self.snapshot = None
        self.versions.clear()
        self.last_seen = time.monotonic()
        return {"session_id": self.session_id}

    @synchronized
    def heartbeat(self, session_id):
        if not self.session_id or session_id != self.session_id:
            raise ValueError("Editor session was replaced; reconnect and share again")
        if time.monotonic() - self.last_seen > 12:
            self.snapshot = None
        self.last_seen = time.monotonic()
        return {"connected": True}

    @synchronized
    def revoke(self, session_id):
        if session_id != self.session_id or not session_id:
            raise ValueError("Editor session was replaced")
        self.snapshot = None
        return {"available": False}

    def token(self):
        self.token_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.token_path.exists():
            try:
                descriptor = os.open(self.token_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                with os.fdopen(descriptor, "w") as stream:
                    stream.write(secrets.token_urlsafe(32))
            except FileExistsError:
                pass
        return self.token_path.read_text().strip()

    def authenticate(self, token):
        if not token or not hmac.compare_digest(token, self.token()):
            raise PermissionError("Editor pairing token is invalid")

    @synchronized
    def publish(self, payload, workspace):
        if self.session_id and payload.get("session_id") != self.session_id:
            raise ValueError("Editor session was replaced; reconnect and share again")
        self.last_seen = time.monotonic()
        root = Path(workspace).resolve()
        if Path(payload["workspace"]).resolve() != root:
            raise PermissionError("Editor workspace does not match the owner-selected project")
        path = (root / payload["path"]).resolve()
        path.relative_to(root)
        if not ProjectIntelligenceService._is_safe(path):
            raise PermissionError("Secret, generated or unsupported editor file")
        key = str(path)
        version = int(payload.get("version", 0))
        if version < self.versions.get(key, -1):
            raise ValueError("Outdated editor update rejected; share the editor again")
        self.versions[key] = version
        if payload.get("dirty"):
            self.dirty_paths.add(key)
        else:
            self.dirty_paths.discard(key)
        self.snapshot = None
        if payload.get("metadata_only"):
            return {"available": False, "invalidated": True}
        content = str(payload.get("content") or "")
        if len(content.encode()) > 128_000:
            raise ValueError("Editor buffer exceeds 128 KB")
        evidence = {key: payload.get(key) for key in ("language", "version", "dirty", "cursor", "selection", "symbols", "definitions", "references", "diagnostics", "types")}
        if len(json.dumps(evidence)) > 40_000:
            raise ValueError("Editor language evidence exceeds limit")
        self.snapshot = {"id": str(uuid.uuid4()), "workspace": str(root), "path": path.relative_to(root).as_posix(),
                         "content": content, "expires_at": time.monotonic() + 120, **evidence}
        return self.metadata()

    @synchronized
    def metadata(self):
        value = self.snapshot
        if not value or value["expires_at"] <= time.monotonic() or (self.session_id and time.monotonic() - self.last_seen > 12):
            self.snapshot = None
            return {"available": False}
        return {"available": True, **{key: value[key] for key in ("id", "workspace", "path", "language", "version", "dirty")}}

    @synchronized
    def resolve(self, snapshot_id, workspace):
        if not self.metadata()["available"] or self.snapshot["id"] != snapshot_id or self.snapshot["workspace"] != str(Path(workspace).resolve()):
            raise ValueError("Editor context changed or expired; share the active editor again")
        return {key: value for key, value in self.snapshot.items() if key != "expires_at"}

    @synchronized
    def assert_saved(self, workspace, path):
        if self.session_id and time.monotonic() - self.last_seen > 12:
            raise RuntimeError("Editor disconnected; reconnect and share before disk edits")
        if str(Path(path).resolve()) in self.dirty_paths:
            raise RuntimeError("Editor has unsaved changes in this file; save or merge them before disk edits")


editor_context_service = EditorContextService()

if __name__ == "__main__":
    editor_context_service.token()
    print(f"Pairing token is in {editor_context_service.token_path.resolve()} (local file; do not publish)")
