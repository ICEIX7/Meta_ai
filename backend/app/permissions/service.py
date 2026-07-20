from app.permissions.audit import AuditLog, audit_log
from app.permissions.models import AuditEvent, PermissionDecision
from app.permissions.policy import PermissionPolicy, permission_policy


class PermissionService:

    def __init__(
        self,
        policy: PermissionPolicy | None = None,
        audit: AuditLog | None = None,
    ):
        self.policy = policy or permission_policy
        self.audit = audit or audit_log

    def check(
        self,
        action_type: str,
        arguments: dict,
    ) -> PermissionDecision:

        decision = self.policy.evaluate(
            action_type,
            arguments,
        )

        self.audit.record(
            AuditEvent(
                action_type=action_type,
                arguments=self._redact(arguments),
                allowed=decision.allowed,
                reason=decision.reason,
                risk=decision.risk,
            )
        )

        return decision

    def _redact(
        self,
        arguments: dict,
    ) -> dict:

        redacted = dict(arguments)

        for key in [
            "api_key",
            "password",
            "secret",
            "token",
        ]:
            if key in redacted:
                redacted[key] = "***"

        return redacted


permission_service = PermissionService()
