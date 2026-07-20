class StreamingService:

    async def stream_text(
        self,
        text: str,
    ):

        for chunk in self._chunks(text):
            yield chunk

    def _chunks(
        self,
        text: str,
    ) -> list[str]:

        if not text:
            return []

        words = text.split(" ")

        return [
            word if index == len(words) - 1 else f"{word} "
            for index, word in enumerate(words)
        ]


streaming_service = StreamingService()
