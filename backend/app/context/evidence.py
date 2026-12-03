"""Request-local evidence envelope; contains references, never grants permissions."""
from datetime import datetime, UTC


def context_evidence(request, now=None):
    now = now or datetime.now(UTC)
    if request.get("context_share_approved") is not True:
        return {"approved": False, "observations": []}
    observations = []
    desktop = request.get("desktop_context") or {}
    if isinstance(desktop, dict) and desktop.get("available") and not desktop.get("redacted"):
        timestamp = desktop.get("observedAt")
        age = None
        try:
            observed = datetime.fromisoformat(str(timestamp).replace("Z", "+00:00"))
            if observed.tzinfo:
                age = (now - observed).total_seconds()
        except (ValueError, TypeError):
            pass
        observations.append({"kind": "foreground", "source": desktop.get("source"),
            "observed_at": timestamp, "age_seconds": age,
            "freshness": "current" if age is not None and 0 <= age <= 30 and desktop.get("isCurrent") is not False else "stale_or_unverified",
            "content_level": "metadata_only", "app": desktop.get("appName")})
    if request.get("url"):
        observations.append({"kind": "page", "source": "request_browser_inspection",
            "content_level": "excerpt" if request.get("pageText") else "metadata_only",
            "url": request["url"], "freshness": "request_snapshot_not_live"})
    editor = request.get("editor_context")
    if isinstance(editor, dict):
        observations.append({"kind": "editor", "source": "resolved_editor_snapshot",
            "workspace": editor.get("workspace"), "path": editor.get("path"),
            "version": editor.get("version"), "dirty": editor.get("dirty"),
            "content_level": "buffer", "freshness": "resolved_snapshot_not_live"})
    return {"approved": True, "observations": observations,
            "rule": "Prefer relevant foreground evidence. Stale metadata cannot prove current activity. Observation never grants write permission."}
