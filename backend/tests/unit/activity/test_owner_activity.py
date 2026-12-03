from datetime import datetime, timedelta, timezone

from app.activity import OwnerActivityStore


def test_owner_activity_survives_store_recreation(tmp_path):
    start = datetime(2026, 10, 28, 1, 0, tzinfo=timezone.utc)
    store = OwnerActivityStore(tmp_path)
    first = store.record_interaction("สวัสดีนีว่า", start)
    assert first["has_previous_interaction"] is False

    later = start + timedelta(days=2, hours=3, minutes=4)
    second = OwnerActivityStore(tmp_path).record_interaction("กลับมาแล้ว", later)
    assert second["has_previous_interaction"] is True
    assert second["away_seconds"] == 2 * 86400 + 3 * 3600 + 4 * 60
    assert second["away_human"] == "2 วัน 3 ชั่วโมง"
    assert second["total_interactions"] == 2


def test_duration_label_is_human_readable():
    assert OwnerActivityStore.duration_label(None) == "ยังไม่มีประวัติการคุยก่อนหน้านี้"
    assert OwnerActivityStore.duration_label(59) == "ไม่ถึง 1 นาที"
    assert OwnerActivityStore.duration_label(90) == "1 นาที"
    assert OwnerActivityStore.duration_label(3660) == "1 ชั่วโมง 1 นาที"


def test_routine_memory_keeps_categories_not_raw_commands(tmp_path):
    import json

    store = OwnerActivityStore(tmp_path)
    start = datetime(2026, 10, 29, 3, 0, tzinfo=timezone.utc)
    store.record_interaction("ช่วยตรวจโค้ดโปรเจกต์ลับมาก", start)
    store.record_interaction("ช่วย debug code ต่อ", start + timedelta(hours=1))
    result = store.record_interaction("ตรวจบั๊กโปรเจกต์นี้", start + timedelta(days=1))

    raw = (tmp_path / "owner-activity.json").read_text("utf-8")
    assert "โปรเจกต์ลับมาก" not in raw
    assert "last_command_preview" not in json.loads(raw)
    assert result["observed_routine"]["frequent_categories"][0]["category"] == "coding"


def test_clear_routine_preserves_interaction_continuity(tmp_path):
    store = OwnerActivityStore(tmp_path)
    store.record_interaction("เปิดเพลง")
    cleared = store.clear_routine()
    assert cleared["total_interactions"] == 1
    assert cleared["observed_routine"]["evidence_count"] == 0
