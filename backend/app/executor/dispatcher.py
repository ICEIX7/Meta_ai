from app.planner.models import Action

from app.executor.models import (
    ExecutorResult,
    ExecutorStatus,
)

from app.executor.context import ExecutionContext
from app.executor.resolver import VariableResolver

from app.permissions.service import PermissionService, permission_service
from app.tools.registry import tool_registry
from app.executor.verifier import tool_result_verifier
from app.tools.runtime import tool_runtime
from app.streaming.progress import report_progress
from app.executor.safety import check_scope, run_scope, retry_safe, effect_ledger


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
        *,
        trusted_approval: bool = False,
    ) -> ExecutorResult:

        parts = action.type.split(".", 1)
        step_id = f"tool:{action.type}"
        await report_progress(step_id, f"กำลังใช้ {action.type}", "กำลังเตรียมและตรวจสิทธิ์เครื่องมือ", "running")

        tool_name = parts[0]

        tool_action = parts[1] if len(parts) > 1 else None

        coding_actions = {"inspect", "search", "write", "patch", "rollback", "test", "diff"}
        if tool_name in coding_actions and tool_action is None:
            tool_action = tool_name
            tool_name = "coding"

        normalized_action_type = f"{tool_name}.{tool_action}" if tool_action else tool_name

        tool = self.tool_registry.get(tool_name)

        if tool is None:
            await report_progress(step_id, f"ใช้ {action.type} ไม่สำเร็จ", "ไม่พบเครื่องมือที่ต้องการ", "failed")
            return ExecutorResult(
                status=ExecutorStatus.FAILED,
                output="",
                error=f"Unknown tool: {tool_name}",
            )

        receipt = None
        try:
            check_scope(getattr(tool, "workspace", None))

            arguments = self.resolver.resolve(
                action.input,
            )

            # Approval is a transport-level capability, not a value the model
            # may grant itself inside tool arguments.
            if trusted_approval:
                arguments["approved"] = True
            else:
                arguments.pop("approved", None)

            if tool_action and "action" not in arguments:
                arguments = {
                    **arguments,
                    "action": tool_action,
                }

            tool_runtime.validate(tool, arguments)

            # Authorize the operation actually passed to the tool, including
            # legacy callers that provide an explicit action override.
            effective_action = arguments.get("action")
            if effective_action:
                normalized_action_type = f"{tool_name}.{effective_action}"

            decision = self.permissions.check(
                normalized_action_type,
                arguments,
            )

            if not decision.allowed:
                await report_progress(step_id, f"ใช้ {action.type} ไม่สำเร็จ", decision.reason, "failed")
                return ExecutorResult(
                    status=ExecutorStatus.FAILED,
                    output="",
                    error=decision.reason,
                )

            scope = run_scope.get()
            if scope and not retry_safe(normalized_action_type) and not (tool_name == "coding" and arguments.get("dry_run", True) and tool_action in {"write", "patch"}):
                receipt = effect_ledger.claim(scope.run_id, normalized_action_type, arguments)
            output = await tool.execute(
                arguments,
            )

            verification = tool_result_verifier.verify(normalized_action_type, output)
            if receipt:
                effect_ledger.finish(receipt, "verified" if verification["passed"] else "needs_review")
            if not verification["passed"]:
                await report_progress(step_id, f"ตรวจ {action.type} ไม่ผ่าน", "ผลลัพธ์ไม่ผ่านเงื่อนไขตรวจสอบ", "failed")
                return ExecutorResult(
                    status=ExecutorStatus.FAILED,
                    output=output,
                    error=f"Tool postcondition verification failed: {action.type}",
                    verification=verification,
                )

            await report_progress(step_id, f"ใช้ {action.type} แล้ว", "ผลลัพธ์ผ่านการตรวจสอบ", "success")
            return ExecutorResult(
                status=ExecutorStatus.SUCCESS,
                output=output if normalized_action_type in {"coding.test", "coding.check", "coding.sandbox", "coding.diff"} else str(output),
                verification=verification,
            )

        except BaseException as e:
            if receipt:
                effect_ledger.finish(receipt, "needs_review")
            if not isinstance(e, Exception):
                raise
            await report_progress(step_id, f"ใช้ {action.type} ไม่สำเร็จ", str(e), "failed")
            return ExecutorResult(
                status=ExecutorStatus.FAILED,
                output="",
                error=str(e),
            )


executor_dispatcher = ExecutorDispatcher()
