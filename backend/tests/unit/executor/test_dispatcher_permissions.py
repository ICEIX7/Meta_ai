import pytest

from app.executor.dispatcher import ExecutorDispatcher
from app.executor.models import ExecutorStatus
from app.permissions.audit import AuditLog
from app.permissions.policy import PermissionPolicy
from app.permissions.service import PermissionService
from app.planner.models import Action
from app.tools.registry import ToolRegistry


class FakeTool:
    name = "terminal"

    async def execute(
        self,
        arguments: dict,
    ):
        raise AssertionError("Tool should not execute when permission is denied")


class EchoTool:
    name = "terminal"

    async def execute(
        self,
        arguments: dict,
    ):
        return "ok"


@pytest.mark.asyncio
@pytest.mark.parametrize("action_type", ["terminal.inspect", "terminal"])
async def test_explicit_action_cannot_bypass_permission(action_type):
    registry = ToolRegistry()
    registry.register(FakeTool())
    dispatcher = ExecutorDispatcher(
        permissions=PermissionService(policy=PermissionPolicy(), audit=AuditLog())
    )
    dispatcher.tool_registry = registry
    result = await dispatcher.dispatch(Action(
        type=action_type, input={"action": "run", "command": "printf hello"},
    ))
    assert result.status == ExecutorStatus.FAILED
    assert "requires approval: terminal.run" in result.error


@pytest.mark.asyncio
async def test_dispatcher_blocks_action_without_permission():
    registry = ToolRegistry()
    registry.register(FakeTool())

    dispatcher = ExecutorDispatcher(
        permissions=PermissionService(
            policy=PermissionPolicy(),
            audit=AuditLog(),
        )
    )
    dispatcher.tool_registry = registry

    result = await dispatcher.dispatch(
        Action(
            type="terminal.run",
            input={
                "command": "printf hello",
            },
        )
    )

    assert result.status == ExecutorStatus.FAILED
    assert "requires approval" in result.error


@pytest.mark.asyncio
async def test_dispatcher_rejects_model_supplied_approval_flag():
    registry = ToolRegistry()
    registry.register(EchoTool())

    dispatcher = ExecutorDispatcher(
        permissions=PermissionService(
            policy=PermissionPolicy(),
            audit=AuditLog(),
        )
    )
    dispatcher.tool_registry = registry

    result = await dispatcher.dispatch(
        Action(
            type="terminal.run",
            input={
                "command": "printf hello",
                "approved": True,
            },
        )
    )

    assert result.status == ExecutorStatus.FAILED
    assert "requires approval" in result.error


@pytest.mark.asyncio
async def test_dispatcher_executes_action_with_trusted_approval_capability():
    registry = ToolRegistry()
    registry.register(EchoTool())
    dispatcher = ExecutorDispatcher(
        permissions=PermissionService(policy=PermissionPolicy(), audit=AuditLog())
    )
    dispatcher.tool_registry = registry

    result = await dispatcher.dispatch(
        Action(type="terminal.run", input={"command": "printf hello"}),
        trusted_approval=True,
    )

    assert result.status == ExecutorStatus.SUCCESS
    assert result.output == "ok"


@pytest.mark.asyncio
async def test_dispatcher_applies_coding_write_policy_to_bare_write_alias():
    class CodingTool:
        name = "coding"

        async def execute(self, arguments):
            return "changed"

    registry = ToolRegistry()
    registry.register(CodingTool())
    dispatcher = ExecutorDispatcher(
        permissions=PermissionService(policy=PermissionPolicy(), audit=AuditLog())
    )
    dispatcher.tool_registry = registry

    result = await dispatcher.dispatch(Action(type="write", input={"path": "README.md", "approved": True}))

    assert result.status == ExecutorStatus.FAILED
    assert "coding.write" in result.error
