from app.permissions.audit import AuditLog
from app.permissions.policy import PermissionPolicy
from app.permissions.service import PermissionService


def test_permission_service_records_audit_event():
    audit = AuditLog()
    service = PermissionService(
        policy=PermissionPolicy(),
        audit=audit,
    )

    decision = service.check(
        "browser.tabs",
        {
            "action": "tabs",
            "token": "secret-token",
        },
    )

    events = audit.events()

    assert decision.allowed is True
    assert len(events) == 1
    assert events[0].action_type == "browser.tabs"
    assert events[0].arguments["token"] == "***"
