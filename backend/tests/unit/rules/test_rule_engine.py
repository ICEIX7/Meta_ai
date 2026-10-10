from app.rules import Rule, RuleEngine


def test_rule_engine_uses_highest_priority_match_and_reports_rule():
    engine = RuleEngine([
        Rule("fallback", 10, lambda command, context, source: "fallback"),
        Rule("specific", 100, lambda command, context, source: "specific" if "เวลา" in command else None),
    ])

    match = engine.evaluate("ตอนนี้เวลาอะไร")

    assert match is not None
    assert match.rule.name == "specific"
    assert match.value == "specific"


def test_rule_engine_rejects_duplicate_rule_names():
    engine = RuleEngine([Rule("same", 1, lambda command, context, source: None)])

    try:
        engine.register(Rule("same", 2, lambda command, context, source: None))
    except ValueError as exc:
        assert "Duplicate rule name" in str(exc)
    else:
        raise AssertionError("duplicate rule name should fail")
