"""Bounded per-request context: references are not execution permissions."""
from urllib.parse import urlparse
from datetime import datetime, UTC


def clean_application_contexts(values, now=None):
    now = now or datetime.now(UTC)
    result = []
    if not isinstance(values, list):
        return result
    for value in values[:3]:
        if not isinstance(value, dict) or value.get("available") is not True:
            continue
        app_name = value.get("appName")
        if not isinstance(app_name, str) or not app_name.strip() or len(app_name) > 150 or any(ord(c) < 32 for c in app_name):
            continue
        if any(name in app_name.lower() for name in ("1password", "bitwarden", "keychain", "lastpass", "keepass", "passwords")):
            continue
        try:
            age = (now - datetime.fromisoformat(str(value.get("observedAt")).replace("Z", "+00:00"))).total_seconds()
        except (ValueError, TypeError):
            continue
        if not 0 <= age <= 30:
            continue
        result.append({"appName": value["appName"], "title": str(value.get("title") or "")[:300],
                       "text": str(value.get("text") or "")[:12000], "observedAt": value["observedAt"],
                       "coverage": "visible_accessibility_excerpt_not_full_document"})
    return result


def task_bundle(request):
    task_id = str(request.get("context_task_id") or "current-request")[:100]
    bundle = {"task_id": task_id, "sources": [], "links": [], "permissions": "read_context_only",
              "limitations": [], "shared": request.get("context_share_approved") is True}
    if not bundle["shared"]:
        return bundle
    editor = request.get("editor_context")
    page_url = str(request.get("url") or "")
    page = urlparse(page_url)
    if page.scheme in {"http", "https"} and page.hostname:
        bundle["sources"].append({"id": "page", "kind": "browser", "url": page_url[:2000],
                                  "title": str(request.get("title") or "")[:300],
                                  "coverage": "excerpt" if request.get("pageText") else "metadata_only",
                                  "freshness": "request_snapshot_not_live"})
    if isinstance(editor, dict) and editor.get("id"):
        bundle["sources"].append({"id": "editor", "kind": "editor", "snapshot_id": editor["id"],
                                  "workspace": editor.get("workspace"), "file": editor.get("path"),
                                  "version": editor.get("version"), "dirty": editor.get("dirty"),
                                  "coverage": "resolved_buffer", "freshness": "resolved_snapshot_not_live"})
    work = request.get("work_activity")
    if isinstance(work, dict) and work.get("available"):
        bundle["sources"].append({"id": "work", "kind": "vscode_activity", "project": work.get("project"),
                                  "coverage": "activity_metadata_only", "freshness": "heartbeat_under_30_seconds"})
    for index, app in enumerate(request.get("application_contexts") or []):
        bundle["sources"].append({"id": f"app-{index}", "kind": "application", "app": app.get("appName"),
                                  "title": app.get("title"), "coverage": "visible_accessibility_excerpt_not_full_document",
                                  "freshness": "observed_within_30_seconds"})
    if len({source["id"] for source in bundle["sources"]} & {"page", "editor"}) == 2:
        if request.get("link_page_to_editor_approved") is True:
            bundle["links"].append({"from": "page", "to": "editor", "relation": "owner_selected_task_reference",
                                    "relevance_verified": False})
        else:
            bundle["limitations"].append("Browser and editor are separate sources; relevance has not been confirmed.")
    bundle["limitations"].extend([
        "Sources may be incomplete. A shared reference does not prove that its advice fits the code.",
        "Task ID scopes this request only; no cross-chat context store or concurrent write permission is created.",
    ])
    return bundle
