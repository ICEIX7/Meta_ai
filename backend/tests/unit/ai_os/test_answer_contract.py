import pytest
from app.ai_os.service import AIOSService
from app.intent.models import RoutedIntent


def test_action_error_is_not_verified_from_a_nonempty_reply():
    intent = RoutedIntent(intent="browser_control", reasoning="test")
    report = AIOSService()._verify_result(intent, "เปิดแล้วค่ะ", [
        {"status": "success", "output": {"ok": False, "error": "tab unavailable"}}])
    assert not report["passed"]
    assert report["requires_review"]
    assert not report["objective_complete"]


def test_casual_guidance_continues_subject_without_implied_search_permission():
    guidance = AIOSService()._niva_conversation_guidance({}, "อยากกินหมูกรอบ")
    assert "same subject naturally" in guidance
    assert "not permission to search" in guidance


class ContractAgent:
    def __init__(self, replies):
        self.replies = iter(replies)
        self.guidance = []

    async def ask_with_guidance(self, command, guidance):
        self.guidance.append(guidance)
        return next(self.replies)


@pytest.mark.asyncio
async def test_placeholder_gets_one_bounded_repair_with_subject_contract():
    service = AIOSService()
    service.agent = ContractAgent(["รับทราบค่ะ", "Python เป็นภาษาโปรแกรมค่ะ"])
    result = await service._ask_with_guidance("Python คืออะไร", "ตอบจากข้อมูลที่ทราบ")
    assert result == "Python เป็นภาษาโปรแกรมค่ะ"
    assert len(service.agent.guidance) == 2
    assert all("Do not substitute subjects" in item for item in service.agent.guidance)


@pytest.mark.asyncio
async def test_two_placeholder_answers_fail_instead_of_claiming_success():
    service = AIOSService()
    service.agent = ContractAgent(["รับทราบค่ะ", "จะตรวจสอบให้ค่ะ"])
    with pytest.raises(ValueError, match="ยังไม่ตอบคำถาม"):
        await service._ask_with_guidance("Python คืออะไร", "ตอบตรงคำถาม")
    assert len(service.agent.guidance) == 2


@pytest.mark.asyncio
async def test_substantive_answer_needs_no_extra_model_call():
    service = AIOSService()
    service.agent = ContractAgent(["CSV เก็บข้อมูลเป็นข้อความ ส่วน Excel รองรับสูตรและหลายแผ่นงานค่ะ"])
    result = await service._ask_with_guidance("Excel กับ CSV ต่างกันยังไง", "ตอบตรงคำถาม")
    assert "CSV" in result
    assert len(service.agent.guidance) == 1
