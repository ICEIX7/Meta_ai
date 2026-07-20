from dataclasses import dataclass

from app.context.models import (
    DesktopState,
    BrowserState,
    VSCodeState,
    TerminalState,
)


@dataclass
class AIContext:

    desktop: DesktopState

    browser: BrowserState

    vscode: VSCodeState

    terminal: TerminalState

    memory: list[str]
