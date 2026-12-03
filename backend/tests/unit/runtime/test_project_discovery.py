from datetime import datetime, UTC, timedelta
from types import SimpleNamespace

import pytest

from app.runtime import project_discovery as module


@pytest.fixture(autouse=True)
def isolated_discovery_home(tmp_path, monkeypatch):
    monkeypatch.setattr(module.Path, "home", lambda: tmp_path)


def observation(app="Code", **values):
    return {"desktop_context": {"available": True, "appName": app, "observedAt": datetime.now(UTC).isoformat(), **values}}


def repo(tmp_path, name="project"):
    root = tmp_path / name
    root.mkdir()
    (root / ".git").mkdir()
    return root


def test_owner_named_project_resolves_without_foreground(tmp_path):
    root = repo(tmp_path, "ai-os")
    result = module.discover_project({}, [{"path": str(root)}], command="ตรวจงาน ai os ให้หน่อย")
    assert result["path"] == str(root)
    assert result["source"] == "owner_named_project"


def test_named_project_found_without_recent_binding(tmp_path, monkeypatch):
    monkeypatch.setattr(module.Path, "home", lambda: tmp_path)
    desktop = tmp_path / "Desktop"
    desktop.mkdir()
    root = repo(desktop, "smart-farm")
    result = module.discover_project({}, [], command="ดู code โปรเจค smart farm ให้หน่อย")
    assert result["path"] == str(root)
    assert result["status"] == "resolved"


def test_spoken_thai_project_name_matches_bounded_folder_variant(tmp_path):
    desktop = tmp_path / "Desktop"
    desktop.mkdir()
    work = desktop / "all work"
    work.mkdir()
    root = repo(work, "Smart_Fram_IOT")
    result = module.discover_project({}, [], command="นี่ว่าช่วยดูโค้ดในสมาร์ทฟาร์ม IOT หน่อย")
    assert result["status"] == "resolved"
    assert result["path"] == str(root)


def test_named_wrapper_resolves_single_real_repository(tmp_path):
    wrapper = tmp_path / "Desktop" / "all work" / "Smart_Fram_IOT"
    wrapper.mkdir(parents=True)
    root = repo(wrapper, "ICT22467_SmartEggFarm")
    result = module.discover_project({}, [], command="นี่ว่าช่วยดูโค้ดในสมาร์ทฟาร์ม IOT หน่อย")
    assert result["path"] == str(root)
    repo(wrapper, "another-project")
    result = module.discover_project({}, [], command="นี่ว่าช่วยดูโค้ดในสมาร์ทฟาร์ม IOT หน่อย")
    assert result["status"] == "ambiguous"
    assert result["path"] is None


def test_thai_alias_collision_requires_choice_and_preserves_iot_suffix(tmp_path):
    roots = [repo(tmp_path, "Smart_Fram_IOT"), repo(tmp_path, "smart-farm-iot")]
    recent = [{"path": str(root)} for root in roots]
    result = module.discover_project({}, recent, command="ดูโค้ดในสมาร์ทฟาร์ม IOT หน่อย")
    assert result["status"] == "ambiguous"
    assert result["path"] is None
    assert module.discover_project({}, recent, command="ดูโค้ดในสมาร์ทฟาร์ม หน่อย")["path"] is None


def test_named_search_does_not_follow_links_or_secret_folders(tmp_path, monkeypatch):
    monkeypatch.setattr(module.Path, "home", lambda: tmp_path)
    desktop = tmp_path / "Desktop"
    desktop.mkdir()
    secret = desktop / ".ssh"
    secret.mkdir()
    root = repo(secret, "smart-farm")
    (desktop / "shortcut").symlink_to(secret, target_is_directory=True)
    assert module.named_project_paths("smart farm", []) == []
    assert module.named_project_paths("../smart-farm", []) == []


def test_discovered_duplicate_names_are_not_automatically_selected(tmp_path, monkeypatch):
    monkeypatch.setattr(module.Path, "home", lambda: tmp_path)
    for name in ("Desktop", "Documents"):
        folder = tmp_path / name
        folder.mkdir()
        repo(folder, "smart-farm")
    result = module.discover_project({}, [], command="ดู code โปรเจค smart farm ให้หน่อย")
    assert result["status"] == "ambiguous"
    assert result["path"] is None


def test_unknown_named_project_never_falls_back_to_foreground(tmp_path):
    root = repo(tmp_path, "other")
    result = module.discover_project(observation("Terminal", projectEvidence=[{"source": "terminal_cwd", "path": str(root)}]),
                                     [{"path": str(root)}], command="ตรวจงาน ai os ให้หน่อย")
    assert result["status"] == "unavailable"
    assert result["path"] is None


def test_duplicate_named_roots_require_confirmation(tmp_path):
    roots = [repo(tmp_path, "ai-os"), repo(tmp_path, "ai_os")]
    result = module.discover_project({}, [{"path": str(root)} for root in roots], command="ตรวจงาน ai os ให้หน่อย")
    assert result["status"] == "ambiguous"
    assert result["path"] is None


def test_path_detection_prefers_git_root_of_monorepo(tmp_path):
    root = repo(tmp_path)
    child = root / "frontend"
    child.mkdir()
    (child / "package.json").write_text("{}")
    file = child / "app.ts"
    file.write_text("code")
    assert module.project_root(str(file)) == str(root)


@pytest.mark.parametrize("value", [".", "/", "/missing-niva-project", "/tmp/invalid\npath"])
def test_invalid_or_broad_paths_rejected(value):
    assert module.project_root(value) is None


@pytest.mark.parametrize("source", ["terminal_cwd", "document_file", "localhost_process_cwd"])
def test_native_paths_resolve_without_scanning_disk(tmp_path, source):
    root = repo(tmp_path)
    result = module.discover_project(observation("Terminal", projectEvidence=[{"source": source, "path": str(root)}]), [])
    assert result["status"] == "resolved"
    assert result["path"] == str(root)


def test_conflicting_foreground_roots_require_choice(tmp_path):
    roots = [repo(tmp_path, "one"), repo(tmp_path, "two")]
    context = observation("Terminal", projectEvidence=[{"source": "terminal_cwd", "path": str(root)} for root in roots])
    result = module.discover_project(context, [])
    assert result["status"] == "ambiguous"
    assert result["path"] is None


def test_paired_editor_must_match_foreground_window(tmp_path):
    root = repo(tmp_path)
    editor = {"available": True, "workspace": str(root)}
    assert module.discover_project(observation(windowTitle="app.py - project - Visual Studio Code"), [], editor)["status"] == "resolved"
    assert module.discover_project(observation(windowTitle="app.py - different"), [], editor)["status"] == "unavailable"
    assert module.discover_project(observation("Google Chrome", windowTitle="project"), [], editor)["status"] == "unavailable"


def test_recent_title_is_not_sufficient_for_automatic_binding(tmp_path):
    root = repo(tmp_path)
    result = module.discover_project(observation(windowTitle="main.py - project"), [{"name": "project", "path": str(root)}])
    assert result["status"] == "needs_confirmation"
    assert result["path"] is None


def test_stale_redacted_or_page_body_paths_are_not_evidence(tmp_path):
    root = repo(tmp_path)
    context = observation(projectEvidence=[{"source": "terminal_cwd", "path": str(root)}])
    context["desktop_context"]["observedAt"] = (datetime.now(UTC) - timedelta(seconds=31)).isoformat()
    assert module.discover_project(context, [])["path"] is None
    context = observation(redacted=True, projectEvidence=[{"source": "terminal_cwd", "path": str(root)}])
    assert module.discover_project(context, [])["path"] is None
    context = observation("Google Chrome")
    context["pageText"] = "Open " + str(root)
    assert module.discover_project(context, [])["path"] is None


def test_repository_url_matches_known_git_remote_only(tmp_path, monkeypatch):
    root = repo(tmp_path)
    monkeypatch.setattr(module.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout="git@github.com:owner/project.git\n"))
    context = {**observation("Google Chrome"), "url": "https://github.com/owner/project/issues/3"}
    result = module.discover_project(context, [{"path": str(root), "name": "project"}])
    assert result["status"] == "resolved"
    assert "foreground_repository_remote" in result["source"]
    assert module.discover_project(context, [])["status"] == "unavailable"


def test_symlink_into_secret_directory_rejected(tmp_path):
    secret = tmp_path / ".ssh"
    secret.mkdir()
    (secret / "package.json").write_text("{}")
    link = tmp_path / "link"
    link.symlink_to(secret, target_is_directory=True)
    assert module.project_root(str(link)) is None


def test_repository_identity_rejects_nested_group_guess_and_invalid_protocol():
    assert module.repository_id('ssh://git@github.com/owner/project.git', remote=True) == 'github.com/owner/project'
    assert module.repository_id('https://gitlab.com/group/subgroup/project') is None
    assert module.repository_id('https://gitlab.com/group/subgroup/project.git', remote=True) is None
    assert module.repository_id('javascript://github.com/owner/project') is None
    assert module.repository_id('https://user:secret@github.com/owner/project') is None


def test_disabled_sources_cannot_bind_an_editor(tmp_path):
    root = repo(tmp_path)
    context = observation(windowTitle='main.py - project')
    context['context_sources'] = {'editor': False}
    assert module.discover_project(context, [], {'available': True, 'workspace': str(root)})['path'] is None
    context['context_sources'] = {'foreground': False}
    assert module.discover_project(context, [], {'available': True, 'workspace': str(root)})['path'] is None


def test_subfolder_editor_title_can_resolve_its_git_root(tmp_path):
    root = repo(tmp_path)
    folder = root / 'frontend'
    folder.mkdir()
    editor = {'available': True, 'workspace': str(root), 'folder': str(folder)}
    assert module.discover_project(observation(windowTitle='app.ts - frontend'), [], editor)['path'] == str(root)
