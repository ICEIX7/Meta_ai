import asyncio
from copy import deepcopy
from app.tools.registry import ToolRegistry
from app.tools.validator import ToolValidator
from app.executor.scheduler import DependencyScheduler
from app.executor.context import ExecutionContext
from app.executor.dispatcher import ExecutorDispatcher
from app.executor.models import ExecutorResult
from app.executor.resolver import VariableResolver
from app.planner.models import TaskStatus
from app.executor.events import EventBus
from app.monitoring.service import monitoring_service
from app.executor.safety import check_scope, retry_safe
from app.planner.models import (
    Action,
    Plan,
)


class Executor:

    def __init__(
        self,
        dispatcher: ExecutorDispatcher,
        registry: ToolRegistry | None = None,
        context: ExecutionContext | None = None,
        events=None,
    ):
        self.dispatcher = dispatcher
        self.registry = registry
        self.validator = ToolValidator()
        self.context = context or ExecutionContext()
        self.events = events or EventBus()
        self.scheduler = DependencyScheduler()
        self.resolver = VariableResolver(
            self.context,
        )
        self.events.subscribe(
            monitoring_service.handle_executor_event,
        )

    async def execute(
        self,
        plan: Plan,
        progress_callback=None,
    ) -> list[ExecutorResult]:
        results: list[ExecutorResult] = []
        groups = self.scheduler.group(plan)

        async def run_task(task):
            task.status = TaskStatus.RUNNING
            self.events.publish(
                "task.started",
                {
                    "task_id": task.id,
                    "title": task.title,
                },
            )
            try:
                for action in task.actions:
                    check_scope()
                    resolved_action = Action.model_validate(
                        deepcopy(action.model_dump())
                    )
                    resolved_action.input = self.resolver.resolve(
                        resolved_action.input,
                    )
                    self.events.publish(
                        "action.started",
                        {
                            "task_id": task.id,
                            "action": action.type,
                        },
                    )
                    last_error = None
                    retries = action.retry if retry_safe(resolved_action.type) else 0
                    for attempt in range(retries + 1):
                        try:
                            if self.registry is not None:
                                tool = self.registry.get(
                                    resolved_action.type,
                                )
                                if tool is None:
                                    raise KeyError(
                                        resolved_action.type,
                                    )
                                metadata = self.registry.metadata(
                                    resolved_action.type,
                                )
                                if metadata:
                                    self.validator.validate(
                                        metadata,
                                        resolved_action.input,
                                    )

                            if action.timeout:
                                result = await asyncio.wait_for(
                                    self.dispatcher.dispatch(
                                        resolved_action,
                                    ),
                                    timeout=action.timeout,
                                )
                            else:
                                result = await self.dispatcher.dispatch(
                                    resolved_action,
                                )
                            break
                        except Exception as exc:
                            last_error = exc
                            if attempt == retries:
                                raise last_error
                    results.append(result)
                    if (result.status.value != "success" or result.error
                            or result.verification.get("passed") is False
                            or isinstance(result.output, dict) and result.output.get("ok") is False):
                        task.status = TaskStatus.FAILED
                        self.events.publish("task.failed", {"task_id": task.id, "action": action.type})
                        return
                    if result.status.value == "success":
                        key = action.output or action.type
                        self.context.set(
                            key,
                            result.output,
                        )
                        self.events.publish(
                            "action.completed",
                            {
                                "task_id": task.id,
                                "action": action.type,
                            },
                        )
                task.status = TaskStatus.COMPLETED
                self.events.publish(
                    "task.completed",
                    {
                        "task_id": task.id,
                        "title": task.title,
                    },
                )
                if progress_callback is not None:
                    progress_callback(plan, results)
            except BaseException:
                task.status = TaskStatus.FAILED
                if progress_callback is not None:
                    progress_callback(plan, results)
                raise

        for group in groups:
            running = [asyncio.create_task(run_task(task)) for task in group]
            try:
                await asyncio.gather(*running)
                if any(task.status == TaskStatus.FAILED for task in group):
                    return results
            except BaseException:
                for task in running:
                    task.cancel()
                await asyncio.gather(
                    *running,
                    return_exceptions=True,
                )
                raise
        return results
