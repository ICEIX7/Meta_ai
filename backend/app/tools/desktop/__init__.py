from app.providers.desktop import desktop_provider

from .open_app import OpenAppTool
from .tool import DesktopTool


desktop_tool = DesktopTool(desktop_provider)
open_app_tool = OpenAppTool()
