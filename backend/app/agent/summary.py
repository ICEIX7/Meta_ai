from app.executor.models import ExecutorResult


class AgentSummary:

    def build(
        self,
        results: list[ExecutorResult],
    ) -> str:

        lines = []

        for result in results:

            if result.error:

                lines.append(f"FAILED: {result.error}")

            else:

                lines.append(f"{result.status.value}: {result.output}")

        return "\n".join(lines)


agent_summary = AgentSummary()
