from app.executor.models import ExecutorResult


class ExecutionSummaryBuilder:

    def build(
        self,
        results: list[ExecutorResult],
    ) -> str:

        summaries: list[str] = []

        for result in results:

            if result.error:

                summaries.append(f"[{result.status.name}] {result.error}")

            else:

                summaries.append(f"[{result.status.name}] {result.output}")

        return "\n".join(summaries)


execution_summary_builder = ExecutionSummaryBuilder()
