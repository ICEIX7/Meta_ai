from pathlib import Path

import pytest

from app.executor.models import ExecutorResult, ExecutorStatus
from app.project_agent.service import ProjectAgentService
from app.config.settings import settings


class FakeDispatcher:
    def __init__(self):
        self.actions = []

    async def dispatch(self, action, *, trusted_approval=False):
        self.actions.append(action)
        self.trusted_approval = trusted_approval
        return ExecutorResult(
            status=ExecutorStatus.SUCCESS,
            output={"path": action.input.get("path"), "ok": True},
            verification={"passed": True},
        )


class RepairDispatcher(FakeDispatcher):
    async def dispatch(self, action, *, trusted_approval=False):
        self.actions.append(action)
        self.trusted_approval = trusted_approval
        output = {"path": action.input.get("path"), "ok": True}
        if action.type == "coding.test":
            output = {"returncode": 0, "ok": True}
        return ExecutorResult(status=ExecutorStatus.SUCCESS, output=output, verification={"passed": True})


def test_project_session_persists_goal_mode_scope_and_plan(tmp_path):
    service = ProjectAgentService(tmp_path, FakeDispatcher())
    started = service.start("แก้ dashboard", mode="plan", scope=["src"], constraints=["ห้ามเพิ่ม package"])
    planned = service.plan([{"title": "ตรวจ component"}, {"title": "แก้และทดสอบ"}])

    restored = ProjectAgentService(tmp_path, FakeDispatcher()).status()["session"]
    assert started["session"]["scope"] == ["src"]
    assert planned["current_step"] == 1
    assert restored["objective"] == "แก้ dashboard"
    assert restored["constraints"] == ["ห้ามเพิ่ม package"]


@pytest.mark.asyncio
async def test_execute_mode_requests_approval_before_writing(tmp_path):
    dispatcher = FakeDispatcher()
    service = ProjectAgentService(tmp_path, dispatcher)
    service.start("แก้หน้าเว็บ", mode="execute", scope=["src"])

    result = await service.execute([{
        "type": "coding.write", "input": {"path": "src/page.tsx", "content": "export default 1", "dry_run": False},
    }])

    assert result["results"][0]["status"] == "pending_approval"
    assert dispatcher.actions == []


@pytest.mark.asyncio
async def test_model_approval_does_not_skip_owner_approval(tmp_path):
    from app.approvals import approval_service

    dispatcher = FakeDispatcher()
    service = ProjectAgentService(tmp_path, dispatcher)
    service.start("edit", mode="execute", scope=["src"])
    result = await service.execute([{
        "type": "coding.write",
        "input": {"path": "src/app.py", "content": "ok", "approved": True},
    }])
    pending = result["results"][0]
    assert pending["status"] == "pending_approval"
    item = next(item for item in approval_service.list() if item.id == pending["approval_id"])
    assert item.actions[0]["input"]["path"] == str(tmp_path / "src/app.py")
    assert "approved" not in item.actions[0]["input"]
    assert dispatcher.actions == []


@pytest.mark.asyncio
async def test_report_records_failed_checks_and_ignores_dry_run(tmp_path):
    class FailedChecks(FakeDispatcher):
        async def dispatch(self, action, *, trusted_approval=False):
            if action.type == "coding.test":
                return ExecutorResult(status=ExecutorStatus.FAILED, output="failed", error="Test failed")
            return await super().dispatch(action, trusted_approval=trusted_approval)

    service = ProjectAgentService(tmp_path, FailedChecks())
    service.start("verify", mode="autopilot", scope=["src"], autopilot_approved=True)
    await service.execute([
        {"type": "coding.write", "input": {"path": "src/app.py", "content": "ok", "dry_run": True}},
        {"type": "coding.test", "input": {}},
    ])
    report = service.finish()["completion_report"]
    assert report["changed_files"] == []
    assert report["checks"][0]["status"] == "failed"
    assert report["verification_passed"] is False


@pytest.mark.asyncio
async def test_autopilot_is_scoped_and_never_changes_protected_files(tmp_path):
    dispatcher = FakeDispatcher()
    service = ProjectAgentService(tmp_path, dispatcher)
    service.start("แก้ frontend", mode="autopilot", scope=["src"], autopilot_approved=True)

    result = await service.execute([
        {"type": "coding.write", "input": {"path": "src/page.tsx", "content": "ok", "dry_run": False}},
        {"type": "coding.write", "input": {"path": "backend/app.py", "content": "no", "dry_run": False}},
        {"type": "coding.write", "input": {"path": "package.json", "content": "{}", "dry_run": False}},
        {"type": "github.push", "input": {}},
    ])

    assert result["results"][0]["status"] == "success"
    assert result["results"][1]["status"] == "blocked"
    assert result["results"][2]["status"] == "blocked"
    assert result["results"][3]["status"] == "blocked"
    assert dispatcher.actions[0].input["approved"] is True
    assert dispatcher.trusted_approval is True
    assert service.status()["session"]["changed_files"] == ["src/page.tsx"]


def test_autopilot_requires_explicit_approval(tmp_path):
    service = ProjectAgentService(tmp_path, FakeDispatcher())
    with pytest.raises(PermissionError):
        service.start("ทำเอง", mode="autopilot")


def test_project_agent_uses_configured_workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "project_workspace_path", str(tmp_path))
    service = ProjectAgentService(dispatcher=FakeDispatcher())
    assert service.workspace == tmp_path.resolve()


@pytest.mark.asyncio
async def test_repair_loop_stops_after_verified_attempt(tmp_path):
    dispatcher = RepairDispatcher()
    service = ProjectAgentService(tmp_path, dispatcher)
    service.start("repair", mode="autopilot", scope=["src"], autopilot_approved=True)

    result = await service.repair_loop([{
        "actions": [{"type": "coding.write", "input": {"path": "src/app.py", "content": "ok", "dry_run": False}}],
        "checks": [{"type": "coding.test", "input": {"suite": "auto"}}],
    }])

    assert result["ok"] is True
    assert result["attempts"][0]["status"] == "passed"


@pytest.mark.asyncio
async def test_finish_returns_evidence_backed_completion_report(tmp_path):
    dispatcher = FakeDispatcher()
    service = ProjectAgentService(tmp_path, dispatcher)
    service.start("แก้หน้าเว็บ", mode="autopilot", scope=["src"], autopilot_approved=True)
    await service.execute([
        {"type": "coding.write", "input": {"path": "src/page.tsx", "content": "ok", "dry_run": False}},
        {"type": "coding.check", "input": {"task": "lint"}},
    ])

    finished = service.finish("แก้หน้าเว็บและตรวจ lint แล้ว")
    report = finished["completion_report"]

    assert report["objective"] == "แก้หน้าเว็บ"
    assert report["changed_files"] == ["src/page.tsx"]
    assert report["checks"][0]["suite"] == "lint"
    assert report["verification_passed"] is True
    assert report["limitations"] == []


def test_completion_report_discloses_when_no_checks_were_run(tmp_path):
    service = ProjectAgentService(tmp_path, FakeDispatcher())
    session = service.start("ตรวจโครงสร้าง", mode="plan")["session"]

    report = service.completion_report(session)

    assert report["changed_file_count"] == 0
    assert report["verification_passed"] is False
    assert report["limitations"]


@pytest.mark.parametrize("output", ["{'returncode': 0}", {"returncode": 1, "ok": True}, {"returncode": False}, {"returncode": 0, "timed_out": True}])
def test_verification_rejects_text_and_conflicting_evidence(output):
    assert ProjectAgentService._check_output_passed(output) is False


@pytest.mark.asyncio
async def test_project_action_budget_is_persistent(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "project_agent_max_actions", 1)
    dispatcher = FakeDispatcher()
    service = ProjectAgentService(tmp_path, dispatcher)
    service.start("inspect", mode="execute")
    await service.execute([{"type": "coding.inspect", "input": {"path": "."}}])
    result = await service.execute([{"type": "coding.inspect", "input": {"path": "."}}])
    assert result["results"][0]["status"] == "blocked"
    assert len(dispatcher.actions) == 1


@pytest.mark.asyncio
async def test_repair_without_checks_never_writes(tmp_path):
    dispatcher = RepairDispatcher()
    service = ProjectAgentService(tmp_path, dispatcher)
    service.start("repair", mode="autopilot", autopilot_approved=True)
    result = await service.repair_loop([{"actions": [{"type": "coding.write", "input": {"path": "app.py"}}]}])
    assert result["ok"] is False
    assert dispatcher.actions == []


@pytest.mark.asyncio
async def test_goal_loop_replans_from_evidence_and_checks_diff(tmp_path):
    from app.planner.models import Action, Plan, Task

    class Planner:
        def __init__(self):
            self.prompts = []

        async def plan(self, prompt):
            self.prompts.append(prompt)
            actions = [Action(type="coding.inspect", input={"path": "app.py"})] if len(self.prompts) == 1 else [Action(type="coding.test"), Action(type="coding.diff")]
            return Plan(goal="check", reasoning="", tasks=[Task(id=1, title="check", description="", capability="coding", actions=actions)])

    (tmp_path / "app.py").write_text("temperature = 28\n")
    planner = Planner()
    service = ProjectAgentService(tmp_path, RepairDispatcher())
    service.start("temperature", mode="execute")
    result = await service.run_goal("temperature", planner=planner)
    assert result["ok"] is True
    assert len(result["rounds"]) == 2
    assert "temperature = 28" in planner.prompts[0]
    assert "coding.inspect" in planner.prompts[1]


@pytest.mark.asyncio
async def test_goal_loop_stops_on_unchanged_plan(tmp_path):
    from app.planner.models import Action, Plan, Task

    class Planner:
        async def plan(self, prompt):
            return Plan(goal="check", reasoning="", tasks=[Task(id=1, title="check", description="", capability="coding", actions=[Action(type="coding.inspect", input={"path": "."})])])

    service = ProjectAgentService(tmp_path, RepairDispatcher())
    service.start("inspect", mode="execute")
    result = await service.run_goal("inspect", planner=Planner())
    assert result["ok"] is False
    assert result["stop_reason"] == "clarification_or_no_progress"
    assert len(result["rounds"]) == 1
