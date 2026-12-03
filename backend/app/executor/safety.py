"""Request-scoped cancellation, workspace binding and durable effect receipts."""
import hashlib
import json
import sqlite3
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path


@dataclass
class RunScope:
    run_id: str
    workspace: str = ""
    cancelled: bool = False
    editor_snapshot_id: str = ""


run_scope: ContextVar[RunScope | None] = ContextVar("niva_run_scope", default=None)
READ_ACTIONS = {
    "canva.status", "canva.list", "canva.get", "canva.generation_status",
    "coding.inspect", "coding.search", "coding.diff",
    "browser.tabs", "browser.active_tab", "browser.inspect", "browser.verify",
    "project.index", "project.context", "project.architecture", "project.status", "project.search",
    "project.symbols", "project.dependencies", "project.impact_analysis", "project.code_health",
    "system.metrics", "weather.current", "traffic.current",
}


def retry_safe(action: str) -> bool:
    return action in READ_ACTIONS


def check_scope(workspace=None, *, editing=False):
    scope = run_scope.get()
    if scope and scope.cancelled:
        raise RuntimeError("Run cancelled; no more actions may start")
    if scope and scope.workspace and workspace and Path(workspace).resolve() != Path(scope.workspace).resolve():
        raise PermissionError("Workspace changed during execution; select context again")
    if editing and scope and scope.editor_snapshot_id:
        from app.editor.service import editor_context_service
        editor_context_service.resolve(scope.editor_snapshot_id, scope.workspace)


class EffectLedger:
    def __init__(self, path="data/effect-receipts.sqlite3"):
        self.path = Path(path)

    def claim(self, run_id, action, arguments):
        digest = hashlib.sha256(json.dumps([run_id, action, arguments], sort_keys=True, default=str).encode()).hexdigest()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS effects (id TEXT PRIMARY KEY, state TEXT NOT NULL)")
            try:
                db.execute("INSERT INTO effects VALUES (?, 'started')", (digest,))
            except sqlite3.IntegrityError:
                raise RuntimeError("Duplicate or uncertain operation blocked; inspect actual state before retrying") from None
        return digest

    def finish(self, receipt, state):
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE effects SET state=? WHERE id=?", (state, receipt))


effect_ledger = EffectLedger()
