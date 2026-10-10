from pathlib import Path

import pytest

from app.agent.response_writer import ResponseWriter
from app.executor.verifier import ToolResultVerifier
from app.tools.browser.tool import BrowserTool
from app.tools.coding.tool import CodingTool
from app.tools.knowledge.tool import KnowledgeTool
from app.tools.routine.tool import RoutineTool
from app.tools.system.tool import SystemTool


class FakeBrowser:
    async def tabs(self): return []
    async def active_tab(self): return None
    async def inspect(self): return {"title": "NIVA"}
    async def click(self, selector): return {"clicked": True, "selector": selector}
    async def type_text(self, selector, text, submit=False): return {"typed": True, "text": text, "submitted": submit}
    async def verify(self, selector=None, text=None): return {"verified": True}


@pytest.mark.asyncio
async def test_browser_tool_supports_inspect_click_type_and_verify():
    tool = BrowserTool(FakeBrowser())
    assert (await tool.execute({"action": "inspect"}))["title"] == "NIVA"
    assert (await tool.execute({"action": "click", "selector": "button"}))["clicked"] is True
    assert (await tool.execute({"action": "type", "selector": "input", "text": "hello"}))["typed"] is True
    assert (await tool.execute({"action": "verify", "text": "done"}))["verified"] is True


@pytest.mark.asyncio
async def test_coding_inspect_reports_project_structure_without_dependency_trees(tmp_path):
    (tmp_path / "package.json").write_text('{"name":"demo"}', encoding="utf-8")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "page.tsx").write_text("export default function Page() {}", encoding="utf-8")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "ignored.js").write_text("ignored", encoding="utf-8")

    result = await CodingTool(tmp_path).execute({"action": "inspect", "path": "."})

    assert result["manifests"] == ["package.json"]
    assert "TypeScript/React" in result["languages"]
    assert "src/page.tsx" in result["tree"]
    assert not any("node_modules" in item for item in result["tree"])


@pytest.mark.asyncio
async def test_routine_tool_plans_and_checks_in(tmp_path):
    tool = RoutineTool(tmp_path / "routines.json")
    planned = await tool.execute({"action": "plan", "title": "เขียนโค้ด", "start": "09:00", "end": "10:00"})
    checked = await tool.execute({"action": "check_in", "routine_id": planned["id"], "status": "completed"})
    assert checked["status"] == "completed"
    assert (await tool.execute({"action": "list"}))[0]["id"] == planned["id"]


@pytest.mark.asyncio
async def test_knowledge_tool_searches_workspace_file(tmp_path, monkeypatch):
    (tmp_path / "notes.md").write_text("NIVA calendar architecture", encoding="utf-8")
    monkeypatch.setattr("app.tools.knowledge.tool.memory_service.relevant", lambda *args, **kwargs: [])
    result = await KnowledgeTool().execute({"action": "search", "query": "calendar", "path": str(tmp_path)})
    assert result[0]["source"] == "file"
    assert result[0]["path"].endswith("notes.md")


@pytest.mark.asyncio
async def test_system_tool_returns_metrics(monkeypatch):
    expected = {"load_average": {"1m": 1.0}}
    monkeypatch.setattr(SystemTool, "_metrics", lambda self: expected)
    assert await SystemTool().execute({"action": "metrics"}) == expected


def test_tool_result_verifier_checks_browser_postcondition():
    verifier = ToolResultVerifier()
    assert verifier.verify("browser.click", {"clicked": True})["passed"] is True
    assert verifier.verify("browser.click", {"clicked": False})["passed"] is False


def test_response_writer_removes_duplicate_lines():
    assert ResponseWriter().write("สำเร็จแล้วค่ะ\nสำเร็จแล้วค่ะ") == "สำเร็จแล้วค่ะ"
