import json

import pytest

from app.project_intelligence.adapters import ProjectAdapterService
from app.project_intelligence.sandbox import ProjectSandbox


def test_detects_python_and_node_projects_in_monorepo(tmp_path):
    backend = tmp_path / "backend"
    frontend = tmp_path / "frontend"
    backend.mkdir()
    frontend.mkdir()
    (backend / "pyproject.toml").write_text("[project]\nname='api'\n", encoding="utf-8")
    (backend / "uv.lock").write_text("", encoding="utf-8")
    (frontend / "package.json").write_text(json.dumps({
        "scripts": {"test": "vitest", "lint": "eslint .", "build": "next build"},
        "dependencies": {"next": "1.0.0"},
    }), encoding="utf-8")

    adapters = ProjectAdapterService(tmp_path).detect()

    assert [(item["language"], item["framework"]) for item in adapters] == [
        ("python", "python"), ("typescript/javascript", "next"),
    ]
    assert adapters[0]["commands"]["test"] == ["uv", "run", "pytest"]
    assert adapters[1]["commands"]["build"] == ["npm", "run", "build"]


def test_detects_compiled_language_manifests(tmp_path):
    expected = {
        "Cargo.toml": "rust", "go.mod": "go", "pom.xml": "java",
        "Package.swift": "swift", "CMakeLists.txt": "c/c++",
    }
    for index, (manifest, language) in enumerate(expected.items()):
        root = tmp_path / f"project-{index}"
        root.mkdir()
        (root / manifest).write_text("", encoding="utf-8")
        detected = ProjectAdapterService(root).detect()
        assert detected[0]["language"] == language


def test_adapter_discovery_prunes_dependencies_and_bounds_depth(tmp_path):
    for relative in ["node_modules/vendor", ".venv/lib", "one/two/three/four", "real"]:
        root = tmp_path / relative
        root.mkdir(parents=True)
        (root / "package.json").write_text('{"scripts":{"test":"test"}}')
    (tmp_path / "alias").symlink_to(tmp_path / "real", target_is_directory=True)
    assert [item["root"] for item in ProjectAdapterService(tmp_path).detect()] == ["real"]


@pytest.mark.asyncio
async def test_sandbox_rejects_shells_and_paths_outside_workspace(tmp_path):
    sandbox = ProjectSandbox(tmp_path)

    with pytest.raises(PermissionError):
        await sandbox.run(["sh", "-c", "echo unsafe"])
    with pytest.raises(PermissionError):
        await sandbox.run(["python", "--version"], cwd=tmp_path.parent)


@pytest.mark.asyncio
async def test_sandbox_runs_allowlisted_command_without_shell(tmp_path):
    result = await ProjectSandbox(tmp_path).run(["python", "--version"], timeout=10)

    assert result["returncode"] == 0
    assert result["ok"] is True


@pytest.mark.asyncio
async def test_sandbox_does_not_forward_provider_secrets(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "must-not-leak")

    result = await ProjectSandbox(tmp_path).run([
        "python", "-c", "import os; print(os.environ.get('OPENAI_API_KEY', 'missing'))",
    ], timeout=10)

    assert result["ok"] is True
    assert result["stdout"].strip() == "missing"
