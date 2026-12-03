"""Bounded local project discovery; observation never grants write authority."""
from datetime import datetime, UTC
from pathlib import Path
import re
import subprocess
import time
import os
from urllib.parse import urlsplit

MARKERS = {".git", "package.json", "pyproject.toml", "Cargo.toml", "go.mod", "pom.xml", "CMakeLists.txt", "pubspec.yaml", "*.xcodeproj"}
SENSITIVE = {".ssh", ".aws", ".gnupg", ".codex", ".config", ".git", "Library", "node_modules", ".venv"}


def project_name_key(value):
    """Project-name comparison only; never rewrite the owner's transcript."""
    value = re.sub(r"[\s_-]+", " ", value.casefold()).strip()
    value = re.sub(r"สมาร์[ทต]\s*ฟาร์ม", "smart farm", value)
    # A bounded spelling variant, not arbitrary fuzzy directory selection.
    value = re.sub(r"\bsmart fram\b", "smart farm", value)
    return re.sub(r"[\s_-]+", "", value)


def named_container_roots(folder):
    root = project_root(str(folder))
    if root and Path(root) == folder.resolve():
        return [root]
    matches = set()
    try:
        with os.scandir(folder) as entries:
            for index, entry in enumerate(entries):
                if index >= 32:
                    break
                if entry.name.startswith(".") or entry.name in SENSITIVE or not entry.is_dir(follow_symlinks=False):
                    continue
                root = project_root(entry.path)
                if root and Path(root).is_relative_to(folder.resolve()):
                    matches.add(root)
    except OSError:
        pass
    return sorted(matches)


def named_project_paths(target, recent):
    """Inspect directory names only, with bounded depth, count and time."""
    normalize = project_name_key
    wanted = normalize(target)
    if len(wanted) < 3 or any(char in target for char in "/\\\x00"):
        return []
    home = Path.home()
    roots = [home / "Desktop", home / "Documents"]
    roots.extend(Path(item["path"]).parent for item in recent[:12] if isinstance(item.get("path"), str) and Path(item["path"]).is_absolute())
    pending = [(root, 0) for root in dict.fromkeys(roots) if root != Path(root.anchor) and root != home]
    seen, matches = set(), set()
    deadline = time.monotonic() + 1
    while pending and len(seen) < 400 and time.monotonic() < deadline:
        folder, depth = pending.pop(0)
        if folder in seen or folder.is_symlink() or folder.name.startswith(".") or folder.name in SENSITIVE:
            continue
        seen.add(folder)
        if normalize(folder.name) == wanted:
            matches.update(named_container_roots(folder))
        if depth >= 3:
            continue
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    if time.monotonic() >= deadline or len(pending) >= 400:
                        break
                    if not entry.name.startswith(".") and entry.name not in SENSITIVE and entry.is_dir(follow_symlinks=False):
                        pending.append((Path(entry.path), depth + 1))
        except OSError:
            continue
    return sorted(matches)


def project_root(value):
    try:
        return _project_root(value)
    except (OSError, RuntimeError):
        return None


def _project_root(value):
    if not isinstance(value, str) or not value or len(value) > 2000 or any(ord(c) < 32 for c in value):
        return None
    path = Path(value).expanduser()
    if not path.is_absolute():
        return None
    path = path.resolve()
    if any(part.casefold() in {name.casefold() for name in SENSITIVE} or part.casefold().startswith(".env") for part in path.parts):
        return None
    if path.is_file():
        path = path.parent
    if not path.is_dir():
        return None
    home = Path.home().resolve()
    manifest_root = None
    for candidate in [path, *list(path.parents)[:8]]:
        if candidate in {home, Path(candidate.anchor), home / "Desktop", home / "Documents", home / "Downloads"}:
            break
        if (candidate / ".git").exists():
            return str(candidate)
        if manifest_root is None and (any((candidate / marker).exists() for marker in MARKERS if "*" not in marker) or next(candidate.glob("*.xcodeproj"), None)):
            manifest_root = str(candidate)
    return manifest_root


def fresh(value):
    try:
        age = (datetime.now(UTC) - datetime.fromisoformat(str(value).replace("Z", "+00:00"))).total_seconds()
        return 0 <= age <= 30
    except (ValueError, TypeError):
        return False


def repository_id(value, *, remote=False):
    value = str(value or "").strip()
    if value.startswith("git@"):
        value = "https://" + value[4:].replace(":", "/", 1)
    try:
        parsed = urlsplit(value)
    except ValueError:
        return None
    if parsed.scheme not in {"https", "http", "ssh"} or parsed.hostname not in {"github.com", "gitlab.com", "bitbucket.org"} or parsed.password:
        return None
    if parsed.username and not (parsed.scheme == "ssh" and parsed.username == "git"):
        return None
    parts = parsed.path.strip("/").split("/")
    if len(parts) < 2:
        return None
    if (remote or parsed.hostname == "gitlab.com") and len(parts) != 2:
        return None
    return parsed.hostname.lower() + "/" + "/".join(parts[:2]).removesuffix(".git").lower()


def discover_project(context, recent, editor=None, command=""):
    desktop = context.get("desktop_context") or {}
    result = {"status": "unavailable", "path": None, "source": "", "candidates": [],
              "limitations": ["Discovery reads local path/remote metadata, not project completion or write authorization."]}
    sources = context.get("context_sources") or {}
    from app.context.focus import work_review_target
    target = work_review_target(command)
    if target:
        normalize = project_name_key
        matches = {}
        for item in recent[:12]:
            root = project_root(item.get("path"))
            if root and normalize(Path(root).name) == normalize(target):
                matches[root] = {"path": root, "name": Path(root).name, "sources": ["owner_named_project"], "strong": True}
        if sources.get("foreground") is not False:
            for root in named_project_paths(target, recent):
                matches[root] = {"path": root, "name": Path(root).name, "sources": ["owner_named_project"], "strong": True}
        result["candidates"] = list(matches.values())
        if len(matches) == 1:
            result.update(status="resolved", path=next(iter(matches)), source="owner_named_project")
        elif matches:
            result["status"] = "ambiguous"
        return result
    if isinstance(sources, dict) and sources.get("foreground") is False:
        return result
    if isinstance(sources, dict) and sources.get("editor") is False:
        editor = None
    if not isinstance(desktop, dict) or not desktop.get("available") or desktop.get("redacted") or not fresh(desktop.get("observedAt")):
        result["limitations"].append("No fresh foreground observation.")
        return result
    candidates = {}

    def add(path, source, strong):
        root = project_root(path)
        if root:
            item = candidates.setdefault(root, {"path": root, "name": Path(root).name, "sources": [], "strong": False})
            item["sources"].append(source)
            item["strong"] |= strong

    paths = desktop.get("projectEvidence")
    for evidence in (paths if isinstance(paths, list) else [])[:12]:
        if isinstance(evidence, dict) and evidence.get("source") in {"terminal_cwd", "document_file", "localhost_process_cwd"}:
            add(evidence.get("path"), evidence["source"], True)
    app = str(desktop.get("appName") or "")
    if re.search(r"visual studio code|^code$|cursor|xcode|intellij|pycharm|webstorm", app, re.I):
        title = str(desktop.get("windowTitle") or "").lower()
        title_parts = [part.strip() for part in re.split(r"\s+[—–-]\s+|\s+\[|\]\s*", title)]
        if editor and editor.get("available"):
            workspace = str(editor.get("workspace") or "")
            folder = str(editor.get("folder") or workspace)
            if Path(workspace).name.lower() in title_parts or Path(folder).name.lower() in title_parts:
                add(workspace, "editor_bridge", True)
        for item in recent[:12]:
            name = str(item.get("name") or "").lower()
            if len(name) >= 3 and name in title_parts:
                add(item.get("path"), "recent_window_title_only", False)
    repo_evidence = next((item.get("url") for item in (paths if isinstance(paths, list) else [])[:12] if isinstance(item, dict) and item.get("source") == "repository_url"), None)
    page = repository_id(repo_evidence or context.get("url")) if app in {"Google Chrome", "Microsoft Edge", "Brave Browser", "Safari"} else None
    if page:
        for item in recent[:12]:
            root = project_root(item.get("path"))
            if not root:
                continue
            try:
                remote = subprocess.run(["git", "config", "--get", "remote.origin.url"], cwd=root, capture_output=True, text=True, timeout=.25, check=False).stdout
                if repository_id(remote, remote=True) == page:
                    add(root, "foreground_repository_remote", True)
            except (OSError, subprocess.TimeoutExpired):
                continue
    result["candidates"] = list(candidates.values())
    strong = [item for item in candidates.values() if item["strong"]]
    if len(strong) == 1:
        result.update(status="resolved", path=strong[0]["path"], source=", ".join(strong[0]["sources"]))
    elif strong or len(candidates) > 1:
        result["status"] = "ambiguous"
    elif candidates:
        result["status"] = "needs_confirmation"
    else:
        result["limitations"].append("No verifiable local project path. A website/document title alone cannot identify its local repository.")
    return result
