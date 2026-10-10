from app.intent.models import IntentAction, RoutedIntent
from app.intent.router import IntentRouter
import app.intent.router as router_module
from app.rules.learner import RuleLearner
from app.runtime.intelligence import IntelligenceStore


def _intent(action_type: str, intent: str = "system_query") -> RoutedIntent:
    return RoutedIntent(
        intent=intent,
        confidence=0.96,
        reasoning="test",
        actions=[IntentAction(type=action_type, input={})],
        should_use_llm=False,
    )


def test_rule_learner_ignores_failed_or_conversational_results(tmp_path):
    learner = RuleLearner(IntelligenceStore(tmp_path / "niva.sqlite3"))

    assert learner.observe("เช็กเครื่อง", _intent("system.metrics"), verified=False, ok=True) is None
    assert learner.observe(
        "คุยกัน", RoutedIntent(intent="question", reasoning="test"), verified=True, ok=True,
    ) is None
    assert learner.store.learned_rules() == []


def test_rule_learner_accepts_model_routed_tool_action(tmp_path):
    learner = RuleLearner(IntelligenceStore(tmp_path / "niva.sqlite3"))
    intent = _intent("knowledge.search", "question")

    learned = learner.observe("ค้นเอกสารงานล่าสุด", intent, verified=True, ok=True)

    assert learned["status"] == "candidate"
    assert learned["source"] == "verified_execution"


def test_rule_learner_matches_only_active_exact_rule(tmp_path):
    learner = RuleLearner(IntelligenceStore(tmp_path / "niva.sqlite3"))
    for _ in range(5):
        learned = learner.observe("เช็ก เครื่อง!", _intent("system.metrics"), verified=True, ok=True)

    assert learner.match("เช็ก เครื่อง") is None
    learned = learner.decide(learned["id"], True)
    matched = learner.match("  เช็ก   เครื่อง  ")
    assert learned["status"] == "active"
    assert matched is not None
    assert matched.actions[0].type == "system.metrics"
    assert matched.matched_rule.startswith("learned:")
    assert learner.match("เช็กเครื่องอื่น") is None


def test_rule_learner_requires_owner_decision_for_mutating_action(tmp_path):
    learner = RuleLearner(IntelligenceStore(tmp_path / "niva.sqlite3"))
    intent = _intent("browser.click", "browser_control")
    for _ in range(3):
        learned = learner.observe("กดส่ง", intent, verified=True, ok=True)

    assert learned["status"] == "pending_approval"
    assert learner.match("กดส่ง") is None
    assert learner.decide(learned["id"], True)["status"] == "active"
    assert learner.match("กดส่ง").actions[0].requires_approval is True


def test_static_rule_has_priority_over_learned_rule(monkeypatch):
    learned = RoutedIntent(
        intent="system_query", confidence=0.9, reasoning="learned",
        actions=[IntentAction(type="system.metrics", input={})],
        should_use_llm=False, matched_rule="learned:test",
    )
    monkeypatch.setattr(router_module.rule_learner, "match", lambda _command: learned)

    routed = IntentRouter().route("ตอนนี้กี่โมง")

    assert routed.intent == "time_query"
    assert routed.matched_rule == "time_query"
