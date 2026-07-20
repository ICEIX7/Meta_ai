from pydantic import BaseModel, Field

from app.models.browser import BrowserPage

# ==========================
# Desktop
# ==========================


class DesktopState(BaseModel):

    focused_app: str | None = None

    running_apps: list[str] = Field(default_factory=list)


# ==========================
# Browser
# ==========================


class BrowserState(BaseModel):

    pages: list[BrowserPage] = Field(default_factory=list)


# ==========================
# VSCode
# ==========================


class VSCodeState(BaseModel):

    workspace: str | None = None

    file: str | None = None

    branch: str | None = None

    errors: int = 0

    warnings: int = 0


# ==========================
# Terminal
# ==========================


class TerminalState(BaseModel):

    command: str | None = None

    cwd: str | None = None

    status: str | None = None


# ==========================
# Context State
# ==========================


class ContextState(BaseModel):

    desktop: DesktopState = Field(default_factory=DesktopState)

    browser: BrowserState = Field(default_factory=BrowserState)

    vscode: VSCodeState = Field(default_factory=VSCodeState)

    terminal: TerminalState = Field(default_factory=TerminalState)
