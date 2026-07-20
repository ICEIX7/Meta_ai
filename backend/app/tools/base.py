from abc import ABC
from abc import abstractmethod


class Tool(ABC):

    # Unique tool id
    name: str = ""

    # Human description
    description: str = ""

    # JSON Schema of arguments
    schema: dict = {}

    @abstractmethod
    async def execute(
        self,
        arguments: dict,
    ):
        """
        Execute tool.
        """
        raise NotImplementedError
