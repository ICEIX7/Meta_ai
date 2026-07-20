class PromptRenderer:

    def render(
        self,
        system: str,
        context: str,
        history: str,
        tool_results: str,
        user: str,
    ):

        return [
            {
                "role": "system",
                "content": system,
            },
            {
                "role": "system",
                "content": context,
            },
            {
                "role": "system",
                "content": history,
            },
            {
                "role": "system",
                "content": tool_results,
            },
            {
                "role": "user",
                "content": user,
            },
        ]


prompt_renderer = PromptRenderer()
