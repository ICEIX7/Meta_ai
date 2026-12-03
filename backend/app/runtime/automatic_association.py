"""Ephemeral read context follows observed work, never global executor state."""
from datetime import datetime, UTC
import time
from app.runtime.project_discovery import fresh


def stamp(value):
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except (ValueError, TypeError):
        return 0


def presence(record, inventory):
    if not isinstance(inventory, dict) or not inventory.get("available") or not fresh(inventory.get("observedAt")):
        return "unknown"
    apps = inventory.get("applications")
    if not isinstance(apps, list):
        return "unknown"
    app = next((item for item in apps if isinstance(item, dict) and item.get("appName")==record.get("app")), None)
    if not app:
        return "closed" if inventory.get("applicationsComplete") is True else "unknown"
    target = record.get("target") or {}
    if target.get("tabId") and record.get("app") in inventory.get("tabsComplete", []):
        tabs = inventory.get("tabs") or []
        return "open" if any(t.get("browser")==record["app"] and t.get("windowId")==target.get("windowId") and t.get("tabId")==target["tabId"] for t in tabs if isinstance(t, dict)) else "closed"
    windows = app.get("windows")
    if not isinstance(windows, list):
        return "unknown"
    if record.get("windowId") and any(w.get("windowId")==record["windowId"] for w in windows if isinstance(w, dict)):
        return "open"
    if record.get("title") and any(w.get("title")==record["title"] for w in windows if isinstance(w, dict)):
        return "open"
    if app.get("windowsComplete") is True and (not windows or record.get("windowId")):
        return "closed"
    return "unknown"


def synchronize(service, chat, discovery, context):
    """Caller holds WorkspaceService.lock; no disk writes or global tool rebinding."""
    desktop = context.get("desktop_context") or {}
    inventory = context.get("context_inventory") or {}
    sources = context.get("context_sources") or {}
    if not isinstance(desktop, dict):
        desktop = {}
    if not isinstance(inventory, dict):
        inventory = {}
    if not isinstance(sources, dict):
        sources = {}
    if chat not in service.automatic and len(service.automatic)>=100:
        raise ValueError("Automatic work-context session limit reached")
    if sources.get("inventory") is False:
        inventory = {}
    if sources.get("foreground") is False:
        desktop = {}
    record = service.automatic.setdefault(chat, {"path": None, "reason": "waiting_for_observation"})
    if sources.get("foreground") is False:
        record.update(path=None, reason="context_disabled", disabled_after=datetime.now(UTC).timestamp())
        return {**discovery, "status":"unavailable", "path":None}
    service.state(chat)  # Expire old observation leases before considering new evidence.
    observed = max(stamp(desktop.get("observedAt")) if fresh(desktop.get("observedAt")) else 0,
                   stamp(inventory.get("observedAt")) if fresh(inventory.get("observedAt")) else 0)
    if observed and observed < record.get("last_sync", 0):
        return {**discovery, "status": "unavailable", "path": None, "source": "stale_observation"}
    record["last_sync"] = max(observed, record.get("last_sync", 0))
    genuine = (desktop.get("available") and not desktop.get("redacted") and fresh(desktop.get("observedAt"))
               and desktop.get("isCurrent") is not False and desktop.get("source") != "last-owner-window")
    foreground_observed=genuine
    if stamp(desktop.get("observedAt"))<=record.get("disabled_after", 0):
        genuine=False
    candidate={"app":desktop.get("appName"), "windowId":desktop.get("windowId"), "target":desktop.get("target"), "title":desktop.get("windowTitle")}
    if stamp(inventory.get("observedAt"))>stamp(desktop.get("observedAt")) and presence(candidate, inventory)=="closed":
        genuine=False
    if genuine and discovery.get("status")=="resolved":
        record.update(path=discovery["path"], app=desktop.get("appName"), windowId=desktop.get("windowId"),
                      title=desktop.get("windowTitle"), target=desktop.get("target"), seen=time.monotonic(),
                      reason="observed_work", focused=True, missing=0, inventory_at="")
        return discovery
    if discovery.get("status") == "resolved" and discovery.get("source") == "owner_named_project":
        # Explicit, server-resolved project naming grants an expiring read
        # context for this chat, not foreground evidence or write permission.
        record.update(path=discovery["path"], app=None, windowId=None, title=None,
                      target=None, seen=time.monotonic(), reason="owner_named_project",
                      focused=False, missing=0, inventory_at="")
        return discovery
    if foreground_observed or desktop.get("redacted"):
        record["focused"]=False
    if not record.get("path"):
        return discovery if discovery.get("source")=="owner_named_project" else {**discovery, "status":"unavailable", "path":None}
    state = presence(record, inventory)
    inventory_at = inventory.get("observedAt")
    if state=="open":
        record.update(seen=time.monotonic(), missing=0, inventory_at=inventory_at)
    elif state=="closed" and inventory_at!=record.get("inventory_at"):
        record.update(missing=record.get("missing", 0)+1, inventory_at=inventory_at)
        if record["missing"]>=2:
            record.update(path=None, reason="work_closed")
    if state=="open" and not genuine and record.get("focused") and discovery.get("status") not in {"ambiguous", "needs_confirmation"}:
        return {**discovery, "status":"resolved", "path":record["path"], "source":"verified_open_work_context"}
    if not genuine and discovery.get("source")!="owner_named_project":
        return {**discovery, "status":"unavailable", "path":None}
    return discovery
