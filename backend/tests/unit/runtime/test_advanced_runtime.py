from app.runtime.advanced import AdvancedRuntimeService


def test_attention_policy_protects_meetings():
    policy = AdvancedRuntimeService().attention_policy({"appName": "Zoom", "windowTitle": "Team meeting"})
    assert policy["mode"] == "inbox"
    assert policy["may_speak"] is False


def test_sandbox_preview_marks_side_effects():
    preview = AdvancedRuntimeService().sandbox_preview(
        "update code",
        [{"type": "coding.write", "input": {"path": "app.py", "content": "secret"}}],
    )
    assert preview["dry_run"] is True
    assert preview["risk"] == "high"
    assert preview["actions"][0]["requires_approval"] is True
