from enum import Enum


class EventType(str, Enum):

    DESKTOP_CHANGED = "desktop.changed"

    BROWSER_CHANGED = "browser.changed"

    VSCODE_CHANGED = "vscode.changed"

    TERMINAL_CHANGED = "terminal.changed"

    CONTEXT_UPDATED = "context.updated"
    
    