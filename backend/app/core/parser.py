import json


class Parser:

    @staticmethod
    def parse(
        text: str,
    ):

        try:

            return json.loads(text)

        except Exception:

            return None
