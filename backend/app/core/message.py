class MessageBuilder:

    @staticmethod
    def create(
        system,
        history,
    ):

        messages = [{"role": "system", "content": system}]

        messages.extend(history)

        return messages
