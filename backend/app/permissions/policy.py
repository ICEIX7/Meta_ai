from pathlib import Path

from app.permissions.models import PermissionDecision


class PermissionPolicy:

    high_risk_actions = {
        "canva.generate",
        "desktop.clipboard_get",
        "desktop.clipboard_set",
        "desktop.close_app",
        "desktop.close_all_apps",
        "desktop.hotkey",
        "desktop.keystroke",
        "desktop.mouse_click",
        "filesystem.write",
        "terminal.run",
        "coding.write",
        "coding.patch",
        "coding.rollback",
        "coding.sandbox",
        "rubase.generate",
        "calendar.create",
        "calendar.update",
        "calendar.delete",
        "github.commit",
        "github.push",
        "browser.click",
        "browser.type",
    }

    dangerous_terminal_fragments = {
        " rm ",
        "rm -",
        "sudo ",
        "shutdown",
        "reboot",
        "mkfs",
        ":(){",
        "dd ",
        "> /dev/",
    }

    def __init__(
        self,
        workspace_root: Path | None = None,
    ):
        self.workspace_root = (
            workspace_root or Path.cwd()
        ).resolve()

    def evaluate(
        self,
        action_type: str,
        arguments: dict,
    ) -> PermissionDecision:

        if action_type == "terminal.run":
            denied = self._deny_dangerous_terminal(arguments)

            if denied:
                return denied

        if action_type.startswith("filesystem."):
            denied = self._deny_filesystem_escape(arguments)

            if denied:
                return denied

        if action_type in self.high_risk_actions:
            return self._require_approval(action_type, arguments)

        return PermissionDecision(
            allowed=True,
            reason="Action allowed by default policy.",
            risk="low",
        )

    def _require_approval(
        self,
        action_type: str,
        arguments: dict,
    ) -> PermissionDecision:

        if arguments.get("approved") is True:
            return PermissionDecision(
                allowed=True,
                reason="Action approved by user or trusted caller.",
                risk="high",
            )

        return PermissionDecision(
            allowed=False,
            reason=f"Action requires approval: {action_type}",
            risk="high",
        )

    def _deny_dangerous_terminal(
        self,
        arguments: dict,
    ) -> PermissionDecision | None:

        command = f" {arguments.get('command', '')} "

        normalized = command.lower()

        if any(fragment in normalized for fragment in self.dangerous_terminal_fragments):
            return PermissionDecision(
                allowed=False,
                reason="Terminal command denied by safety policy.",
                risk="critical",
            )

        return None

    def _deny_filesystem_escape(
        self,
        arguments: dict,
    ) -> PermissionDecision | None:

        path = arguments.get("path")

        if not path:
            return None

        resolved = Path(path).expanduser().resolve()

        try:
            resolved.relative_to(self.workspace_root)
        except ValueError:
            if arguments.get("approved") is True:
                return None

            return PermissionDecision(
                allowed=False,
                reason="Filesystem path is outside the workspace.",
                risk="high",
            )

        return None


permission_policy = PermissionPolicy()
