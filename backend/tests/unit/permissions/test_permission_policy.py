from pathlib import Path

from app.permissions.policy import PermissionPolicy


def test_policy_allows_low_risk_action():
    policy = PermissionPolicy()

    decision = policy.evaluate(
        "browser.tabs",
        {
            "action": "tabs",
        },
    )

    assert decision.allowed is True
    assert decision.risk == "low"


def test_policy_requires_approval_for_terminal_run():
    policy = PermissionPolicy()

    decision = policy.evaluate(
        "terminal.run",
        {
            "command": "printf hello",
        },
    )

    assert decision.allowed is False
    assert "requires approval" in decision.reason


def test_policy_allows_approved_terminal_run():
    policy = PermissionPolicy()

    decision = policy.evaluate(
        "terminal.run",
        {
            "command": "printf hello",
            "approved": True,
        },
    )

    assert decision.allowed is True
    assert decision.risk == "high"


def test_policy_denies_dangerous_terminal_even_when_approved():
    policy = PermissionPolicy()

    decision = policy.evaluate(
        "terminal.run",
        {
            "command": "rm -rf /",
            "approved": True,
        },
    )

    assert decision.allowed is False
    assert decision.risk == "critical"


def test_policy_denies_filesystem_escape_without_approval(tmp_path):
    policy = PermissionPolicy(
        workspace_root=tmp_path,
    )

    decision = policy.evaluate(
        "filesystem.read",
        {
            "path": str(Path("/tmp/outside.txt")),
        },
    )

    assert decision.allowed is False
    assert "outside the workspace" in decision.reason


def test_policy_allows_workspace_filesystem_path(tmp_path):
    policy = PermissionPolicy(
        workspace_root=tmp_path,
    )

    decision = policy.evaluate(
        "filesystem.read",
        {
            "path": str(tmp_path / "inside.txt"),
        },
    )

    assert decision.allowed is True
