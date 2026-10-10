from typing import Any


class ToolResultVerifier:
    """Validate observable postconditions instead of trusting a tool call."""

    def verify(self, action_type: str, output: Any) -> dict[str, Any]:
        tool, _, action = action_type.partition(".")
        checks = [{"name": "output_returned", "passed": output is not None}]
        if isinstance(output, dict):
            if tool == "browser" and action in {"click", "type", "verify"}:
                key = {"click": "clicked", "type": "typed", "verify": "verified"}[action]
                checks.append({"name": f"browser_{action}_confirmed", "passed": output.get(key) is True})
            elif tool == "calendar" and action == "create":
                checks.append({"name": "calendar_event_id", "passed": bool(output.get("id"))})
            elif tool == "calendar" and action == "delete":
                checks.append({"name": "calendar_deleted", "passed": output.get("deleted") is True})
            elif tool == "github" and action in {"commit", "push"}:
                checks.append({"name": f"github_{action}_confirmed", "passed": bool(output.get(action))})
            elif tool == "system" and action == "metrics":
                checks.append({"name": "system_metrics_present", "passed": "load_average" in output})
            elif tool == "weather":
                checks.append({"name": "weather_location_present", "passed": bool(output.get("location"))})
            elif tool == "traffic":
                checks.append({"name": "traffic_source_present", "passed": bool(output.get("source") and output.get("fetched_at"))})
            elif tool == "coding" and action in {"test", "check", "sandbox", "diff"}:
                checks.append({"name": "coding_command_succeeded", "passed": output.get("returncode") == 0 and not output.get("timed_out")})
        passed = all(check["passed"] for check in checks)
        return {"passed": passed, "checks": checks, "action": action_type}


tool_result_verifier = ToolResultVerifier()
