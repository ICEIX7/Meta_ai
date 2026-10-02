from app.planner.models import Action

from app.executor.models import (
    ExecutorResult,
    ExecutorStatus,
)

from app.executor.context import ExecutionContext
from app.executor.resolver import VariableResolver

from app.permissions.service import PermissionService, permission_service
from app.tools.registry import tool_registry


class ExecutorDispatcher:

    def __init__(
        self,
        permissions: PermissionService | None = None,
    ):

        self.tool_registry = tool_registry

        self.permissions = permissions or permission_service

        self.context = ExecutionContext()

        self.resolver = VariableResolver(
            self.context,
        )

    async def dispatch(
        self,
        action: Action,
    ) -> ExecutorResult:

        parts = action.type.split(".", 1)

        tool_name = parts[0]

        tool_action = parts[1] if len(parts) > 1 else None

        coding_actions = {"inspect", "search", "write", "patch", "rollback", "test", "diff"}
        if tool_name in coding_actions and tool_action is None:
            tool_action = tool_name
            tool_name = "coding"

        tool = self.tool_registry.get(tool_name)

        if tool is None:

            return ExecutorResult(
                status=ExecutorStatus.FAILED,
                output="",
                error=f"Unknown tool: {tool_name}",
            )

        try:

            arguments = self.resolver.resolve(
                action.input,
            )

            if tool_action and "action" not in arguments:
                arguments = {
                    **arguments,
                    "action": tool_action,
                }

            decision = self.permissions.check(
                action.type,
                arguments,
            )

            if not decision.allowed:
                return ExecutorResult(
                    status=ExecutorStatus.FAILED,
                    output="",
                    error=decision.reason,
                )

            output = await tool.execute(
                arguments,
            )

            return ExecutorResult(
                status=ExecutorStatus.SUCCESS,
                output=str(output),
            )

        except Exception as e:

            return ExecutorResult(
                status=ExecutorStatus.FAILED,
                output="",
                error=str(e),
            )


executor_dispatcher = ExecutorDispatcher()
