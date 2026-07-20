from pydantic import BaseModel, Field


class DesktopContext(BaseModel):
    focused_app: str | None = None
    running_apps: list[str] = Field(default_factory=list)


class BrowserContext(BaseModel):
    browser: str | None = None
    active_url: str | None = None
    title: str | None = None
    tabs: list[str] = Field(default_factory=list)


class VSCodeContext(BaseModel):
    workspace: str | None = None
    file: str | None = None
    branch: str | None = None
    errors: int = 0


class TerminalContext(BaseModel):
    command: str | None = None
    status: str | None = None


class Context(BaseModel):
    desktop: DesktopContext = Field(default_factory=DesktopContext)
    browser: BrowserContext = Field(default_factory=BrowserContext)
    vscode: VSCodeContext = Field(default_factory=VSCodeContext)
    terminal: TerminalContext = Field(default_factory=TerminalContext)
