class PromptRenderer:

    def render(
        self,
        system: str,
        guidance: str,
        context: str,
        history: str,
        tool_results: str,
        user: str,
    ):
        messages = [
            {
                "role": "system",
                "content": system,
            },
        ]

        for content in (guidance, context, history, tool_results):
            if content.strip():
                messages.append(
                    {
                        "role": "system",
                        "content": content,
                    }
                )

        messages.append(
            {
                "role": "user",
                "content": user,
            }
        )
        return messages


prompt_renderer = PromptRenderer()
