class FakeLLMProvider:

    async def chat(
        self,
        messages,
        format=None,
    ):
        return """
        {
          "goal":"test",
          "reasoning":"fake",
          "tasks":[]
        }
        """
