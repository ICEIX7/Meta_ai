import re
from typing import Any

from app.approvals import approval_service
from app.approvals.models import ApprovalCreateRequest
from app.intent.models import IntentAction, RoutedIntent
from app.permissions.policy import permission_policy
from app.runtime.intelligence import IntelligenceStore, intelligence_store


class RuleLearner:
    """Learns exact declarative command rules from verified successful executions."""

    auto_action_allowlist = {
        "browser.inspect_context", "knowledge.search", "notifications.read",
        "routine.check_in", "routine.list", "screen.accessibility_snapshot",
        "system.metrics", "weather.alerts", "weather.current", "weather.forecast",
        "traffic.events", "traffic.current", "traffic.route", "traffic.map",
    }
    excluded_intents = {"unknown", "remember", "conversation_control"}

    def __init__(self, store: IntelligenceStore | None = None):
        self.store = store or intelligence_store

    @staticmethod
    def normalize_trigger(command: str) -> str:
        normalized = re.sub(r"[\s\u200b]+", " ", command.casefold().strip())
        return re.sub(r"[.!?,;:]+$", "", normalized)[:500]

    def observe(self, command: str, intent: RoutedIntent, *, verified: bool, ok: bool) -> dict[str, Any] | None:
        if not verified or not ok or intent.intent in self.excluded_intents or not intent.actions:
            return None
        trigger = self.normalize_trigger(command)
        if len(trigger) < 3 or (intent.matched_rule or "").startswith("learned:"):
            return None
        actions = [action.model_dump(mode="json") for action in intent.actions]
        action_types = {action["type"] for action in actions}
        risk = "low" if action_types.issubset(self.auto_action_allowlist) else "high"
        for action in actions:
            decision = permission_policy.evaluate(action["type"], dict(action.get("input") or {}))
            if decision.risk in {"high", "critical"}:
                risk = "high"
            action["requires_approval"] = risk == "high" or bool(action.get("requires_approval"))
        learned = self.store.upsert_learned_rule(
            trigger=trigger, intent=intent.intent, actions=actions,
            risk=risk, confidence=float(intent.confidence),
        )
        if learned["status"] == "pending_approval" and learned["observations"] == 3:
            approval_service.create(ApprovalCreateRequest(
                title="อนุมัติกฎที่นีว่าเรียนรู้",
                description=f"เมื่อได้ยิน “{trigger}” ให้ทำ {intent.intent}",
                actions=[{"type": "rule.activate", "input": {"rule_id": learned["id"]}}],
                source="rule_learner",
            ))
        return learned

    def match(self, command: str) -> RoutedIntent | None:
        rule = self.store.find_active_learned_rule(self.normalize_trigger(command))
        if not rule:
            return None
        try:
            return RoutedIntent(
                intent=rule["intent"], confidence=max(0.85, float(rule["confidence"])),
                reasoning="An owner-reviewed or repeatedly verified learned rule matched exactly.",
                actions=[IntentAction.model_validate(action) for action in rule["actions"]],
                should_use_llm=False, matched_rule=rule["name"], rule_priority=int(rule["priority"]),
            )
        except (TypeError, ValueError):
            self.store.set_learned_rule_status(rule["id"], "disabled")
            return None

    def decide(self, rule_id: str, approved: bool) -> dict[str, Any]:
        if not any(rule["id"] == rule_id for rule in self.store.learned_rules()):
            raise KeyError(f"Unknown learned rule id: {rule_id}")
        return self.store.set_learned_rule_status(rule_id, "active" if approved else "rejected")

    def guidance(self, limit: int = 12) -> str:
        rules = self.store.learned_rules(status="active")[:limit]
        if not rules:
            return ""
        lines = [f"- {rule['trigger']} -> {rule['intent']}" for rule in rules]
        return "Active owner rules (follow these preferences; never invent tool results):\n" + "\n".join(lines)


rule_learner = RuleLearner()
