from typing import Any


class ToolResultVerifier:
    """Validate observable postconditions instead of trusting a tool call."""

    def verify(self, action_type: str, output: Any) -> dict[str, Any]:
        tool, _, action = action_type.partition(".")
        checks = [{"name": "output_returned", "passed": output is not None}]
        structured_actions = {"browser.click", "browser.type", "browser.verify", "browser.navigate_to_url", "calendar.create", "calendar.delete",
                              "github.commit", "github.push", "coding.test", "coding.check", "coding.sandbox", "coding.diff", "canva.generate", "canva.generation_status"}
        if action_type in structured_actions:
            checks.append({"name": "structured_evidence", "passed": isinstance(output, dict)})
        if isinstance(output, dict):
            if tool == "canva" and action == "generate":
                checks.append({"name": "canva_job_accepted", "passed": bool(output.get("job_id")) and output.get("status") in {"in_progress", "success"}})
            if tool == "canva" and action == "generation_status" and output.get("status") == "success":
                checks.append({"name": "canva_artifact_exists", "passed": output.get("design_created") is True and bool((output.get("design") or {}).get("id"))})
            checks.append({"name": "no_reported_failure", "passed": not output.get("error")
                           and output.get("ok") is not False and output.get("success") is not False})
            if tool == "browser" and action in {"click", "type", "verify"}:
                key = {"click": "clicked", "type": "typed", "verify": "verified"}[action]
                checks.append({"name": f"browser_{action}_confirmed", "passed": output.get(key) is True})
            elif tool == "browser" and action == "navigate_to_url":
                checks.append({"name": "browser_navigation_observed", "passed": bool(output.get("url"))})
                requested_music = output.get("musicRequest") is True or output.get("playback_required") is True
                if requested_music:
                    checks.extend([
                        {"name": "media_is_playing", "passed": output.get("playing") is True or output.get("playbackStarted") is True},
                        {"name": "media_title_observed", "passed": bool(output.get("mediaTitle") or output.get("selectedTitle"))},
                        {"name": "audible_output_observed", "passed": output.get("audible") is not False and output.get("muted") is not True},
                    ])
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
        return {"passed": passed, "checks": checks, "action": action_type,
                "evidence_level": "action_postcondition" if action_type in structured_actions else "output_only",
                "objective_complete": False}


tool_result_verifier = ToolResultVerifier()
