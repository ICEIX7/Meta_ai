from app.permissions.models import AuditEvent


class AuditLog:

    def __init__(
        self,
    ):
        self._events: list[AuditEvent] = []

    def record(
        self,
        event: AuditEvent,
    ):

        self._events.append(event)

    def events(
        self,
    ) -> list[AuditEvent]:

        return self._events.copy()

    def clear(
        self,
    ):

        self._events.clear()


audit_log = AuditLog()
