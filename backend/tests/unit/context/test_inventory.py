from datetime import datetime, UTC, timedelta

import pytest

from app.context.inventory import current_inventory


@pytest.mark.parametrize("age,accepted", [(0, True), (15, True), (30, True), (31, False), (-1, False)])
def test_inventory_freshness(age, accepted):
    now = datetime(2026, 10, 18, tzinfo=UTC)
    value = {"available": True, "observedAt": (now - timedelta(seconds=age)).isoformat()}
    assert (current_inventory(value, now) is not None) is accepted


@pytest.mark.parametrize("value", [None, {}, [], {"available": False}, {"available": True, "observedAt": "bad"}, {"available": True, "observedAt": "2026-10-18T00:00:00"}])
def test_unknown_or_naive_inventory_is_not_current(value):
    assert current_inventory(value) is None
