import pytest

from app.context.project_review import is_project_review


@pytest.mark.parametrize("command", ["ดูงานให้หน่อย", "ตรวจงาน ai os ให้หน่อย", "ตรวจโปรเจกต์นี้ว่าขาดอะไรต้องแก้อะไรต่อ", "ดูภาพรวมโปรเจคนี้", "รีวิวโค้ดนี้"])
def test_assessment_is_read_only(command):
    assert is_project_review(command)


@pytest.mark.parametrize("command", ["ตรวจโปรเจกต์แล้วแก้ให้เลย", "ดูงานและเพิ่มการทดสอบ", "fix it", "ทำงานต่อ", "เปิดเพลง"])
def test_explicit_implementation_and_unrelated_commands_are_not_reviews(command):
    assert not is_project_review(command)
