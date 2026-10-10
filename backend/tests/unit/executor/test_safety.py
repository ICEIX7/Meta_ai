import pytest
import asyncio
import sys

from app.executor.safety import EffectLedger, RunScope, check_scope, retry_safe, run_scope
from app.editor.service import EditorContextService
from app.tools.coding.tool import CodingTool
from app.project_intelligence.service import ProjectIntelligenceService


def test_effect_receipts_block_completed_and_uncertain_replays(tmp_path):
    ledger = EffectLedger(tmp_path / "receipts.sqlite3")
    receipt = ledger.claim("run", "coding.write", {"content": "private"})
    ledger.finish(receipt, "verified")
    with pytest.raises(RuntimeError, match="Duplicate"):
        EffectLedger(ledger.path).claim("run", "coding.write", {"content": "private"})
    assert b"private" not in ledger.path.read_bytes()


def test_scope_blocks_cancellation_and_workspace_switch(tmp_path):
    scope = RunScope("run", str(tmp_path))
    token = run_scope.set(scope)
    try:
        with pytest.raises(PermissionError):
            check_scope(tmp_path / "other")
        scope.cancelled = True
        with pytest.raises(RuntimeError, match="cancelled"):
            check_scope(tmp_path)
    finally:
        run_scope.reset(token)


def test_mutations_are_never_automatically_retried():
    assert retry_safe("coding.inspect")
    assert not retry_safe("coding.write")
    assert not retry_safe("browser.click_text")
    assert not retry_safe("unknown.action")


def test_editor_auth_and_invalidation(tmp_path):
    service = EditorContextService(tmp_path / "token")
    with pytest.raises(PermissionError):
        service.authenticate("incorrect")
    service.authenticate(service.token())
    path = tmp_path / "main.py"
    path.write_text("print(1)")
    payload = {"workspace": str(tmp_path), "path": "main.py", "version": 2, "content": "print(2)", "dirty": True}
    result = service.publish(payload, tmp_path)
    assert service.resolve(result["id"], tmp_path)["content"] == "print(2)"
    with pytest.raises(RuntimeError, match="unsaved"):
        service.assert_saved(tmp_path, path)
    with pytest.raises(ValueError, match="Outdated"):
        service.publish({**payload, "version": 1, "dirty": False}, tmp_path)
    service.publish({**payload, "metadata_only": True}, tmp_path)
    with pytest.raises(ValueError, match="changed"):
        service.resolve(result["id"], tmp_path)


@pytest.mark.asyncio
async def test_write_does_not_overwrite_owner_change(tmp_path):
    path = tmp_path / "main.py"
    path.write_text("original")
    tool = CodingTool(tmp_path)
    await tool.execute({"action": "inspect", "path": "main.py"})
    path.write_text("owner edit")
    with pytest.raises(RuntimeError, match="changed"):
        await tool.execute({"action": "write", "path": "main.py", "content": "model edit", "dry_run": False})
    assert path.read_text() == "owner edit"


def test_relative_import_resolution():
    files = [{"path": "src/shared.ts"}]
    assert ProjectIntelligenceService._resolve_import("src/components/view.ts", "../shared", files) == "src/shared.ts"


def test_index_does_not_follow_external_file_symlink(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    private = tmp_path / "private.py"
    private.write_text("SECRET = 1")
    (root / "link.py").symlink_to(private)
    assert list(ProjectIntelligenceService(root)._source_files()) == []


@pytest.mark.asyncio
async def test_cancel_kills_real_coding_subprocess(tmp_path, monkeypatch):
    original = asyncio.create_subprocess_exec
    started = asyncio.Event()
    processes = []
    async def capture(*args, **kwargs):
        process = await original(*args, **kwargs)
        processes.append(process)
        started.set()
        return process
    monkeypatch.setattr(asyncio, "create_subprocess_exec", capture)
    task = asyncio.create_task(CodingTool(tmp_path)._run([sys.executable, "-c", "import time; time.sleep(60)"]))
    await asyncio.wait_for(started.wait(), 2)
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert processes[0].returncode is not None


def test_python_relative_import_resolution():
    files = [{"path": "app/shared.py"}]
    symbols, imports = ProjectIntelligenceService._analyze(__import__('pathlib').Path("view.py"), "from ..shared import value")
    assert "..shared" in imports
    assert ProjectIntelligenceService._resolve_import("app/ui/view.py", "..shared", files) == "app/shared.py"


@pytest.mark.asyncio
async def test_atomic_commit_keeps_permissions_and_cleans_staging(tmp_path):
    path = tmp_path / "main.py"
    path.write_text("original")
    path.chmod(0o750)
    tool = CodingTool(tmp_path)
    await tool.execute({"action": "inspect", "path": "main.py"})
    await tool.execute({"action": "write", "path": "main.py", "content": "changed", "dry_run": False})
    assert path.read_text() == "changed"
    assert path.stat().st_mode & 0o777 == 0o750
    assert not list(tmp_path.glob(".niva-write-*"))
    await tool.execute({"action": "rollback", "path": "main.py"})
    assert path.read_text() == "original"
