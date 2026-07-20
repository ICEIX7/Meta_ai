from app.agent.models import AgentReflection
from app.executor.models import ExecutorResult, ExecutorStatus


class AgentReflectionService:

    def reflect(
        self,
        results: list[ExecutorResult],
    ) -> AgentReflection:

        failures = [
            result.error or str(result.output)
            for result in results
            if result.status == ExecutorStatus.FAILED
        ]

        if failures:
            return AgentReflection(
                success=False,
                should_retry=True,
                failures=failures,
                summary="Execution finished with failed actions.",
            )

        return AgentReflection(
            success=True,
            should_retry=False,
            failures=[],
            summary="Execution completed successfully.",
        )


agent_reflection = AgentReflectionService()
