from abc import ABC, abstractmethod

from app.executor.models import ExecutorResult
from app.planner.models import Action


class Tool(ABC):
    """
    Base interface สำหรับ Tool ทุกตัวใน AI OS

    BrowserTool
    TerminalTool
    VSCodeTool
    MemoryTool

    จะต้อง implement interface นี้ทั้งหมด
    """

    @property
    @abstractmethod
    def capability(self) -> str:
        """
        capability ที่ Tool นี้รองรับ

        เช่น

        browser
        terminal
        vscode
        memory
        """

        raise NotImplementedError

    @abstractmethod
    async def execute(
        self,
        action: Action,
    ) -> ExecutorResult:
        """
        Execute Action จาก Planner
        """

        raise NotImplementedError
