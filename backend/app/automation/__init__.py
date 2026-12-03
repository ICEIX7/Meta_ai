"""Local, data-only workflow preparation. Target adapters are separate capabilities."""

from app.automation.models import DesktopAutomationResult
from app.automation.models import DesktopAutomationStep
from app.automation.service import DesktopAutomationService
from app.automation.service import desktop_automation_service

__all__ = [
    "DesktopAutomationResult",
    "DesktopAutomationService",
    "DesktopAutomationStep",
    "desktop_automation_service",
]
