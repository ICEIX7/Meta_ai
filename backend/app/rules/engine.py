from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Generic, TypeVar


T = TypeVar("T")
RuleMatcher = Callable[[str, dict[str, Any], str], T | None]


@dataclass(frozen=True)
class Rule(Generic[T]):
    name: str
    priority: int
    matcher: RuleMatcher[T]


@dataclass(frozen=True)
class RuleMatch(Generic[T]):
    rule: Rule[T]
    value: T


class RuleEngine(Generic[T]):
    """Deterministic, priority-ordered decision layer before model routing."""

    def __init__(self, rules: list[Rule[T]] | None = None):
        self._rules: list[Rule[T]] = []
        for rule in rules or []:
            self.register(rule)

    def register(self, rule: Rule[T]) -> None:
        if any(current.name == rule.name for current in self._rules):
            raise ValueError(f"Duplicate rule name: {rule.name}")
        self._rules.append(rule)
        self._rules.sort(key=lambda current: (-current.priority, current.name))

    def evaluate(self, command: str, context: dict[str, Any] | None = None, source: str = "text") -> RuleMatch[T] | None:
        safe_context = context or {}
        for rule in self._rules:
            value = rule.matcher(command, safe_context, source)
            if value is not None:
                return RuleMatch(rule=rule, value=value)
        return None

    def describe(self) -> list[dict[str, int | str]]:
        return [{"name": rule.name, "priority": rule.priority} for rule in self._rules]
