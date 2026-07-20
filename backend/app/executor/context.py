class ExecutionContext:

    def __init__(self):
        self._data: dict[str, object] = {}

    def set(
        self,
        key: str,
        value,
    ) -> None:
        self._data[key] = value

    def get(
        self,
        key: str,
        default=None,
    ):
        return self._data.get(
            key,
            default,
        )

    def has(
        self,
        key: str,
    ) -> bool:
        return key in self._data

    def clear(
        self,
    ) -> None:
        self._data.clear()

    @property
    def data(
        self,
    ) -> dict[str, object]:
        return self._data
