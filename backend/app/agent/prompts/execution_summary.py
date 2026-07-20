class ExecutionSummaryPrompt:

    def build(
        self,
        summary: str,
    ) -> str:

        return f"""
You are an AI assistant.

Convert the following execution result into a concise,
friendly response for the user.

Execution Result:

{summary}

Reply:
""".strip()


execution_summary_prompt = ExecutionSummaryPrompt()
