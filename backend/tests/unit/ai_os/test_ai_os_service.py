import asyncio

import pytest
import httpx
from types import SimpleNamespace

from app.ai_os.service import AIOSService
from app.checkpoints.models import CheckpointStatus
from app.checkpoints.store import CheckpointStore
from app.config.settings import settings
from app.executor.models import ExecutorResult
from app.executor.models import ExecutorStatus
from app.intent.models import IntentAction, RoutedIntent
from app.language.thai_assistant import ThaiUnderstanding
from app.memory.models import MemoryMessage
from app.planner.models import Plan


class FakeAgent:
    async def run(self, command):
        return f"ran: {command}"

    async def ask(self, command):
        return f"ran: {command}"

    async def execute(self, plan):
        return [
            ExecutorResult(
                status=ExecutorStatus.SUCCESS,
                output=plan.goal,
            )
        ]


class FailingAgent:
    async def run(self, command):
        raise RuntimeError("provider unavailable")

    async def ask(self, command):
        raise RuntimeError("provider unavailable")

    async def execute(self, plan):
        return []


@pytest.mark.asyncio
async def test_audio_delivery_context_is_bound_to_this_transcript(monkeypatch):
    from app.voice.acoustics import voice_observations
    text = 'วันนี้เหนื่อยจัง'
    token = voice_observations.issue(text, {'warnings': [], 'delivery_cues': ['frequent_pauses']})
    class Agent:
        async def ask_with_guidance(self, command, guidance, **kwargs):
            assert command == text
            assert 'frequent_pauses' in guidance
            assert 'heuristics, not emotion recognition' in guidance
            assert 'never change names, numbers, negation' in guidance
            return 'วันนี้มีเรื่องอะไรหนักใจ เล่าได้เลยนะ'
    service = AIOSService(agent=Agent(), context=FakeContext(), memory=FakeMemory())
    result = await service.run_text(text, request_context={'input_mode':'voice','voice_context_id':token})
    assert result.context['voice_observation']['emotion'] == 'unknown'
    assert voice_observations.consume(token,text) is None


@pytest.mark.asyncio
async def test_explicit_hermes_uses_existing_executor_and_evidence(monkeypatch):
    from app.ai_os import service as module
    from app.agent import hermes
    from unittest.mock import AsyncMock
    agent = SimpleNamespace(execute=AsyncMock(), ask_with_guidance=AsyncMock(return_value='ยังต้องตรวจผลค่ะ'))
    monkeypatch.setattr(module, 'agent_service', agent)
    monkeypatch.setattr(hermes, 'hermes_status', lambda: {'configured': True})
    proposed = Plan(goal='Read report', reasoning='Need a report path')
    planning = AsyncMock(return_value=proposed)
    monkeypatch.setattr(hermes.hermes_planner, 'plan', planning)
    service = AIOSService(agent=agent, context=FakeContext(), memory=FakeMemory())
    result = await service.run_text('ใช้ Hermes อ่านรายงานแล้วสรุป')
    assert result.context['planner_engine'] == 'hermes'
    assert result.context['goal_execution']['objective_complete'] is False
    planning.assert_awaited_once()
    agent.execute.assert_not_awaited()
    agent.ask_with_guidance.assert_awaited_once()


@pytest.mark.asyncio
async def test_normal_chat_does_not_start_hermes(monkeypatch):
    from app.agent import hermes
    from unittest.mock import AsyncMock
    planning = AsyncMock(side_effect=AssertionError('Chat must not invoke Hermes'))
    monkeypatch.setattr(hermes.hermes_planner, 'plan', planning)
    class ChatAgent:
        async def ask_with_guidance(self, *args, **kwargs):
            return 'สวัสดีค่ะ'
    service = AIOSService(agent=ChatAgent(), context=FakeContext(), memory=FakeMemory())
    await service.run_text('สวัสดี')
    planning.assert_not_awaited()


@pytest.mark.asyncio
async def test_screenshot_reaction_skips_semantic_confirmation_and_tools(monkeypatch):
    command = 'สมน้ำหน้า สมน้ำหน้า สมน้ำหน้าใคร สมน้ำหน้า'
    class NoUnderstanding:
        async def understand(self, *args):
            pytest.fail('A social reaction must not wait for target confirmation')
    class SocialAgent:
        calls = 0
        async def ask_with_guidance(self, text, guidance):
            self.calls += 1
            assert text == command
            assert 'not an incomplete computer command' in guidance
            return 'สะใจอะไรขนาดนั้น เล่ามาซิ'
        async def execute(self, *args):
            pytest.fail('A social reaction does not authorize tools')
    agent = SocialAgent()
    service = AIOSService(agent=agent, context=FakeContext(), memory=FakeMemory(), language_assistant=NoUnderstanding())
    def unexpected_shortcut(*args):
        pytest.fail('A learned shortcut cannot turn this reaction into an action')
    monkeypatch.setattr(service, '_resolve_learned_command', unexpected_shortcut)
    result = await service.run_text(command, source='voice-desktop')
    assert result.ok
    assert not result.actions
    assert result.error is None
    assert agent.calls == 1
    assert result.command == command


@pytest.mark.asyncio
async def test_kitkat_answer_repairs_subject_not_the_correct_transcript():
    class SubjectAgent:
        calls = 0
        async def ask_with_guidance(self, command, guidance):
            self.calls += 1
            assert command == 'นี่ว่าคิทแคทมีกี่ประเภท'
            assert 'คิทแคท' in guidance
            return 'แคท Cat ในระบบคอมพิวเตอร์มีสองประเภท' if self.calls == 1 else 'คิทแคทแบ่งได้หลายมุม ทั้งรูปแบบสินค้า รสชาติ และขนาด จึงต้องกำหนดเกณฑ์ก่อนนับค่ะ'
    agent = SubjectAgent()
    reply = await AIOSService(agent=agent)._ask_with_guidance('นี่ว่าคิทแคทมีกี่ประเภท', '')
    assert agent.calls == 2
    assert 'คิทแคท' in reply
    assert 'คอมพิวเตอร์' not in reply


@pytest.mark.asyncio
async def test_repeated_subject_loss_is_not_returned_as_success():
    class SubjectAgent:
        calls = 0
        async def ask_with_guidance(self, command, guidance):
            self.calls += 1
            return 'Cat เป็นคำสั่งในระบบคอมพิวเตอร์'
    agent = SubjectAgent()
    with pytest.raises(ValueError, match='คิทแคท'):
        await AIOSService(agent=agent)._ask_with_guidance('คิทแคทมีกี่ประเภท', '')
    assert agent.calls == 2


@pytest.mark.asyncio
@pytest.mark.parametrize('command', ['เปรียบเทียบ Chrome กับ Firefox', 'เปิด Chrome ยังไง', 'ไม่ต้องส่งเมลนี้'])
async def test_clear_discussions_skip_extra_model_and_learned_actions(command, monkeypatch):
    class NoUnderstanding:
        async def understand(self, *args):
            pytest.fail('Clear discussion uses the answer model directly')
    class DiscussionAgent:
        async def ask_with_guidance(self, text, guidance):
            assert text == command
            assert 'trade-offs' in guidance
            assert 'latest_request' in guidance
            return 'นี่เป็นคำอธิบายจากบริบทที่ให้มา ยังไม่ได้เปิดโปรแกรมหรือส่งข้อมูลออกไปค่ะ'
        async def execute(self, *args):
            pytest.fail('Discussion must not execute a learned shortcut')
    service = AIOSService(agent=DiscussionAgent(), context=FakeContext(), memory=FakeMemory(), language_assistant=NoUnderstanding())
    def unexpected_shortcut(*args):
        pytest.fail('A learned shortcut must not override a discussion')
    monkeypatch.setattr(service, '_resolve_learned_command', unexpected_shortcut)
    result = await service.run_text(command)
    assert result.ok
    assert result.actions == []
    assert result.context['request_understanding']['mode_hint'] == 'explain'


@pytest.mark.asyncio
@pytest.mark.parametrize('command', ['ตอนนี้กี่โมง', 'ตอนนี้เปิดโปรแกรมอะไรบ้าง'])
async def test_deterministic_queries_do_not_wait_for_language_models(command):
    class NoUnderstanding:
        async def understand(self,*args):
            pytest.fail('Deterministic requests must not invoke a language model')
    service=AIOSService(agent=FailingAgent(),context=FakeContext(),memory=FakeMemory(),language_assistant=NoUnderstanding())
    result=await service.run_text(command)
    assert result.intent['should_use_llm'] is False
    assert result.error != 'provider unavailable'


@pytest.mark.asyncio
@pytest.mark.parametrize('source', ['text', 'voice'])
async def test_free_time_chat_does_not_make_a_second_language_model_pass(source):
    class NoUnderstanding:
        async def understand(self, *args):
            pytest.fail('Ordinary chat must not wait for a semantic preprocessing model')
    class ChatAgent:
        async def ask_with_guidance(self, command, guidance):
            assert command == 'มีเวลาว่างแล้วทำอะไรดี'
            return 'ลองเดินเล่นสักครู่ หรือเปิดเพลงโปรดฟังสบาย ๆ ก็ได้ค่ะ'
    service = AIOSService(agent=ChatAgent(), context=FakeContext(), memory=FakeMemory(),
                          language_assistant=NoUnderstanding())
    result = await service.run_text('มีเวลาว่างแล้วทำอะไรดี', source=source)
    assert result.ok
    assert result.command == 'มีเวลาว่างแล้วทำอะไรดี'
    assert not result.actions


@pytest.mark.asyncio
@pytest.mark.parametrize('command',['ดูอะไรดีวะ ใช่หนูยังมีคิดอยู่คู่อะไรเนาะ','ดูหนังอะไรดี','ฟังเพลงอะไรดี','หาอะไรเล่นดีกว่า ไม่เรอตัวเบอร์'])
async def test_casual_recommendations_skip_semantic_roundtrip_and_execute_nothing(command):
    class NoUnderstanding:
        async def understand(self,*args):pytest.fail('Recommendation must not wait for semantic paraphrases')
    class ChatAgent:
        async def ask_with_guidance(self,text,guidance):
            assert text==command
            return 'อยากดูหนังสบาย ๆ หรือแนวตื่นเต้นดีล่ะ'
        async def execute(self,*args):pytest.fail('Recommendation does not authorize tools')
    service=AIOSService(agent=ChatAgent(),context=FakeContext(),memory=FakeMemory(),language_assistant=NoUnderstanding())
    result=await service.run_text(command,source='voice')
    assert result.ok
    assert result.command==command
    assert not result.actions
    assert 'หมายถึงแบบไหน' not in result.response


def test_current_music_recommendation_requires_fresh_research_not_casual_guessing():
    command = "มีเพลงอะไรน่าฟังบ้างแนะนำหน่อย"
    assert AIOSService._requires_web_research(command)
    assert not AIOSService._is_casual_conversation(command)


@pytest.mark.asyncio
async def test_real_ambiguity_asks_one_question_without_listing_model_paraphrases():
    command='ประโยคที่พูดหมายความว่ายังไง'
    class AmbiguousUnderstanding:
        async def understand(self,text,conversation):
            return ThaiUnderstanding(original=text,normalized=text,confidence=.5,ambiguous=True,
                alternatives=['ประโยคที่พูดหมายถึงอะไร','ประโยคเมื่อกี้หมายความว่าอะไร'],provider='test')
    service=AIOSService(agent=FailingAgent(),context=FakeContext(),memory=FakeMemory(),language_assistant=AmbiguousUnderstanding())
    result=await service.run_text(command)
    assert result.error=='clarification_required'
    assert result.response=='เมื่อกี้หมายถึงเรื่องไหนคะ? บอกหัวข้อเพิ่มอีกนิดได้ไหม'
    assert result.command==command
    assert not result.actions


@pytest.mark.asyncio
async def test_interrupted_understanding_stops_old_request_before_agent_dispatch():
    from app.llm.local_queue import LocalInferenceInterrupted
    class InterruptedUnderstanding:
        async def understand(self,*args):
            raise LocalInferenceInterrupted('voice')
    service=AIOSService(agent=FailingAgent(),context=FakeContext(),memory=FakeMemory(),language_assistant=InterruptedUnderstanding())
    result=await service.run_text('เรื่องเครือข่ายที่พูดเมื่อกี้')
    assert result.ok is False
    assert 'เพื่อรับเสียงใหม่' in result.response
    assert 'provider unavailable' not in result.response


class TimeoutAgent:
    async def run(self, command):
        raise httpx.ReadTimeout("provider timed out")

    async def ask(self, command):
        raise httpx.ReadTimeout("provider timed out")

    async def execute(self, plan):
        return []


class OllamaNotFoundAgent:
    async def run(self, command):
        request = httpx.Request("POST", "http://127.0.0.1:11434/api/chat")
        response = httpx.Response(404, request=request)
        raise httpx.HTTPStatusError("not found", request=request, response=response)

    async def ask(self, command):
        request = httpx.Request("POST", "http://127.0.0.1:11434/api/chat")
        response = httpx.Response(404, request=request)
        raise httpx.HTTPStatusError("not found", request=request, response=response)

    async def execute(self, plan):
        return []


class TrackingAgent:
    def __init__(self):
        self.asked = 0
        self.ran = 0

    async def ask(self, command):
        self.asked += 1
        return f"answer: {command}"

    async def run(self, command):
        self.ran += 1
        return [
            ExecutorResult(
                status=ExecutorStatus.FAILED,
                error="Unknown tool: set_alarm",
            )
        ]

    async def execute(self, plan):
        return []


class GuidanceAgent:
    def __init__(self):
        self.command = ""
        self.guidance = ""

    async def ask_with_guidance(self, command, guidance):
        self.command = command
        self.guidance = guidance
        return "เข้าใจแล้วค่ะ"


class RepeatingGuidanceAgent:
    def __init__(self):
        self.calls = 0

    async def ask_with_guidance(self, command, guidance):
        self.calls += 1
        if self.calls == 1:
            return "มึงพูดอะไรกันแน่ ฉันไม่ได้เป็นนักแปล มึงพูดอะไรกันแน่ ฉันไม่ได้เป็นนักแปล มึงพูดอะไรกันแน่"
        return "ประโยคเมื่อกี้ฟังไม่ชัดค่ะ ลองพูดอีกครั้งสั้น ๆ นะ"


class CrossTurnRepeatingAgent:
    def __init__(self):
        self.calls = 0

    async def ask_with_guidance(self, command, guidance):
        self.calls += 1
        return "ตัวแสบแน่นอน มึงไม่ได้มาหาฉันตั้งแต่เมื่อวาน ฉันนั่งรอจนแสบตัวแล้วนะ"


class ChineseGuidanceAgent:
    async def ask_with_guidance(self, command, guidance):
        return "ตรวจพบ helper ที่ไม่ได้ใช้งาน 建议删除这个函数 เพื่อให้โค้ดกระชับขึ้นค่ะ"


class FakeContext:
    async def snapshot(self):
        return {
            "desktop": {
                "focused_app": "Codex",
            }
        }


@pytest.mark.asyncio
async def test_project_scoped_commands_are_serialized_to_protect_global_workspace_binding():
    service = AIOSService(agent=FakeAgent(), context=FakeContext(), checkpoints=CheckpointStore())
    active = 0
    maximum_active = 0

    async def fake_run(command, checkpoint=False, request_context=None, source="text"):
        nonlocal active, maximum_active
        active += 1
        maximum_active = max(maximum_active, active)
        await asyncio.sleep(0.01)
        active -= 1
        return command

    service._run_text_unlocked = fake_run
    await asyncio.gather(
        service.run_text("งานหนึ่ง", request_context={"assistant_mode": "code", "project_workspace": "/tmp/one"}),
        service.run_text("งานสอง", request_context={"assistant_mode": "code", "project_workspace": "/tmp/two"}),
    )

    assert maximum_active == 1


class FailingContext:
    async def snapshot(self):
        raise RuntimeError("desktop permission denied")


class ThaiUnderstandingAssistant:
    async def understand(self, text, conversation):
        return ThaiUnderstanding(
            original=text,
            normalized="ตอนนี้กี่โมง",
            confidence=0.95,
            provider="test",
        )


class ThaiRerouteRouter:
    def __init__(self):
        self.commands = []

    def route(self, command, context=None, source="text"):
        self.commands.append(command)
        if command == "ตอนนี้กี่โมง":
            return RoutedIntent(
                intent="time_query", confidence=0.99, reasoning="normalized Thai",
                should_use_llm=False,
            )
        return RoutedIntent(intent="question", confidence=0.5, reasoning="fallback")


@pytest.mark.asyncio
async def test_thai_assistant_suggestion_does_not_rewrite_and_reroute_owner_command():
    router = ThaiRerouteRouter()
    service = AIOSService(
        agent=FakeAgent(), context=FakeContext(), checkpoints=CheckpointStore(),
        router=router, language_assistant=ThaiUnderstandingAssistant(),
    )

    result = await service.run_text("ต้อนนี้กี่โม่ง")

    assert router.commands == ["ต้อนนี้กี่โม่ง"]
    assert result.intent["intent"] == "question"
    assert result.command == "ต้อนนี้กี่โม่ง"
    assert result.context["thai_understanding"]["suggestion_requires_confirmation"] is True


@pytest.mark.asyncio
@pytest.mark.parametrize("command", ["ดูงานให้หน่อย", "ตรวจงาน ai os ให้หน่อย"])
async def test_work_review_without_evidence_never_calls_chat_or_reports_success(command):
    router = ThaiRerouteRouter()
    service = AIOSService(agent=FailingAgent(), context=FakeContext(), checkpoints=CheckpointStore(), router=router)
    result = await service.run_text(command, request_context={"profanity_mode": True,
        "conversation": [{"role": "assistant", "content": "เรื่องป้องกันน้ำท่วม"}]})
    assert router.commands == []
    assert not result.ok
    assert result.error == "clarification_required"
    assert result.verification["status"] == "needs_clarification"
    assert result.learning is None
    assert "น้ำท่วม" not in result.response
    assert not any(word in result.response for word in ["มึง", "สัส", "เหี้ย"])


@pytest.mark.asyncio
async def test_unresolved_action_stops_before_routing_or_execution():
    router = ThaiRerouteRouter()
    service = AIOSService(agent=FakeAgent(), context=FakeContext(), checkpoints=CheckpointStore(), router=router)
    result = await service.run_text("ลบอันนี้")
    assert router.commands == []
    assert not result.ok
    assert result.error == "clarification_required"
    assert result.actions == []
    assert result.verification["status"] == "needs_clarification"
    assert result.learning is None


@pytest.mark.asyncio
async def test_auto_conversations_do_not_wait_for_project_write_lock():
    service = AIOSService()
    async def fake_run(*args):
        return "independent"
    service._run_with_coding_model_scope = fake_run
    async with service._project_command_lock:
        result = await asyncio.wait_for(service._run_text_scoped("สวัสดี", request_context={"assistant_mode": "auto"}), 0.2)
    assert result == "independent"


def test_explanation_stays_a_question_in_work_mode():
    intent = RoutedIntent(intent="question", confidence=0.8, reasoning="explanation")
    result = AIOSService._apply_assistant_mode("Python คืออะไร", intent,
                                             {"request": {"assistant_mode": "work"}})
    assert result.intent == "question"
    assert not result.actions


def test_web_research_only_runs_for_actual_questions():
    assert AIOSService._requires_web_research("อาการไอเกิดจากอะไร") is True
    assert AIOSService._requires_web_research("ควรดูแลตัวเองอย่างไร") is True
    assert AIOSService._requires_web_research("ผมชื่อไอซ์") is False


def test_new_topic_receives_chat_scoped_context_for_natural_continuity():
    context = {
        "request": {
            "conversation": [
                {"role": "user", "content": "เปิดเพลงรัก"},
                {"role": "assistant", "content": "อยากฟังแนวไหนคะ"},
            ]
        }
    }

    history = AIOSService._conversation_history(context, "โรคไข้เลือดออกคืออะไร")

    assert [(item.role, item.content) for item in history] == [
        ("user", "เปิดเพลงรัก"),
        ("assistant", "อยากฟังแนวไหนคะ"),
    ]


def test_follow_up_receives_only_request_scoped_conversation_history():
    context = {
        "request": {
            "conversation": [
                {"role": "system", "content": "internal"},
                {"role": "user", "content": "เปิดเพลงรัก"},
                {"role": "assistant", "content": "อยากฟังแนวไหนคะ"},
            ]
        }
    }

    history = AIOSService._conversation_history(context, "แล้วเพลงไทยล่ะ")

    assert [(item.role, item.content) for item in history] == [
        ("user", "เปิดเพลงรัก"),
        ("assistant", "อยากฟังแนวไหนคะ"),
    ]


@pytest.mark.parametrize(
    "command",
    [
        "นีว่าเป็นคนยังไง",
        "นีว่ารู้สึกยังไงกับไอซ์",
        "วันนี้เหนื่อยจัง คุยเป็นเพื่อนหน่อย",
        "ฝันดีนะนีว่า",
        "ไม่มีอะไรหรอก",
        "วันนี้เหนื่อยมากเลย",
        "นีว่ากินข้าวยัง",
        "เมื่อกี้เจอเรื่องตลกมาก 555",
        "โอเค เข้าใจแล้ว",
        "เฮ้",
        "I'm bored, talk to me",
        "นีว่าแฟนไอซ์สวยไหม",
        "What?, Why I help you?",
    ],
)
def test_casual_conversation_does_not_require_web_research(command):
    assert AIOSService._is_casual_conversation(command) is True


@pytest.mark.parametrize(
    "command",
    [
        "วันนี้กรุงเทพฝนจะตกไหม",
        "ความเครียดเรื้อรังรักษายังไง",
        "Python 3.14 มีอะไรใหม่",
        "ราคาหุ้น Apple วันนี้เท่าไหร่",
    ],
)
def test_factual_questions_are_not_mistaken_for_casual_conversation(command):
    assert AIOSService._is_casual_conversation(command) is False


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        ("นีว่าแฟนไอซ์สวยไหม", False),
        ("What?, Why I help you?", False),
        ("Python 3.14 มีอะไรใหม่", True),
        ("ค้นข่าว AI ล่าสุด", True),
    ],
)
def test_web_research_only_runs_for_information_requests(command, expected):
    assert AIOSService._requires_web_research(command) is expected


@pytest.mark.asyncio
async def test_personal_appearance_question_does_not_reuse_model_banter():
    agent = TrackingAgent()
    service = AIOSService(agent=agent, context=FakeContext(), checkpoints=CheckpointStore())
    intent = RoutedIntent(
        intent="question",
        confidence=0.8,
        target="แฟนไอซ์สวยไหม",
        reasoning="casual opinion",
        actions=[],
    )

    response = await service._run_agent_for_intent("นีว่าแฟนไอซ์สวยไหม", intent, {})

    assert "ยังบอกไม่ได้" in response
    assert agent.asked == 0


@pytest.mark.parametrize(
    "command",
    ["ไม่มีอะไรหรอก", "ไม่มีอะไรค่ะ", "เปล่าหรอก", "นีว่า ไม่มีไรหรอก", "nothing really"],
)
def test_casual_noop_recognizes_conversation_closers(command):
    assert AIOSService._is_casual_noop(command) is True


@pytest.mark.parametrize("command", ["ไอ้เวร", "เหี้ยเอ๊ย", "แม่ง", "นีว่า สัสวะ", "ไอสัส", "ไอเหี้ย", "ไอควย", "โง่", "ควาย", "ไอ้ควย"])
def test_casual_profanity_is_conversation_not_research(command):
    assert AIOSService._is_casual_profanity(command) is True
    assert AIOSService._is_casual_conversation(command) is True


def test_profanity_inside_a_real_search_request_is_not_intercepted():
    assert AIOSService._is_casual_profanity("ค้นหาความหมายของคำว่าไอ้เวร") is False


@pytest.mark.asyncio
async def test_casual_profanity_requests_fresh_banter_without_executing_tools():
    agent = TrackingAgent()
    service = AIOSService(agent=agent, context=FakeContext(), checkpoints=CheckpointStore())
    intent = RoutedIntent(
        intent="question",
        confidence=0.64,
        target="ไอ้เวร",
        reasoning="casual profanity",
        actions=[],
    )

    response = await service._run_agent_for_intent(
        "ไอ้เวร",
        intent,
        {"request": {"profanity_mode": True}},
    )

    assert "fresh Thai comeback" in response
    assert "pointed sarcastic observation" in response
    assert "not polite particles" in response
    assert "not a task" in response
    assert "never include a URL" in response
    assert agent.asked == 1
    assert agent.ran == 0


@pytest.mark.asyncio
async def test_casual_noop_returns_short_reply_without_calling_model():
    agent = TrackingAgent()
    service = AIOSService(agent=agent, context=FakeContext(), checkpoints=CheckpointStore())
    intent = RoutedIntent(
        intent="question",
        confidence=0.64,
        target="ไม่มีอะไรหรอก",
        reasoning="casual conversation closer",
        actions=[],
    )

    response = await service._run_agent_for_intent("ไม่มีอะไรหรอก", intent, {})

    assert response == "โอเคค่ะ ไว้อยากคุยหรือให้ช่วยอะไรค่อยบอกนีว่าได้เลย"
    assert agent.asked == 0
    assert agent.ran == 0


def test_research_sources_are_appended_when_model_omits_them():
    response = AIOSService._append_research_sources(
        "คำตอบจากข้อมูลที่ตรวจสอบแล้วค่ะ",
        [{"title": "WHO", "url": "https://www.who.int/health-topics"}],
    )

    assert "แหล่งอ้างอิง" in response
    assert "https://www.who.int/health-topics" in response


def test_unsolicited_links_are_removed_from_casual_responses():
    response = AIOSService._strip_unsolicited_links(
        "กลับมาแล้วค่ะ ตอนนี้กำลังค้นหาให้นะ: เปิด google.com https://example.com/test"
    )

    assert "google.com" not in response
    assert "example.com" not in response
    assert "http" not in response


@pytest.mark.parametrize(
    ("response", "hidden_text"),
    [
        (
            "โรคนี้ควรได้รับการประเมินจากแพทย์ค่ะ === Desktop === Focused App: Electron\nRunning Apps: Finder, Discord",
            "Focused App",
        ),
        (
            "คำตอบที่ควรแสดงค่ะ\nRunning Apps: Finder, Terminal\nUser: ข้อความภายใน",
            "Running Apps",
        ),
        (
            "คำตอบที่ควรแสดงค่ะ\nAssistant: ประวัติคำตอบภายใน",
            "Assistant:",
        ),
    ],
)
def test_internal_prompt_context_is_removed_from_responses(response, hidden_text):
    cleaned = AIOSService._strip_internal_prompt_leakage(response)

    assert cleaned.endswith("ค่ะ")
    assert hidden_text not in cleaned


@pytest.mark.asyncio
async def test_ai_os_answers_current_time_without_llm():
    service = AIOSService(
        agent=FailingAgent(),
        context=FakeContext(),
        checkpoints=CheckpointStore(),
    )

    result = await service.run_text("ตอนนี้กี่โมง")

    assert result.ok is True
    assert result.intent["intent"] == "time_query"
    assert "ตอนนี้เวลา" in result.response
    assert "น." in result.response


class FakeMemory:
    def __init__(self):
        self.remembered = []

    def remember(self, content, tags=None, metadata=None):
        self.remembered.append(
            {
                "content": content,
                "tags": tags or [],
                "metadata": metadata or {},
            }
        )

    def long_term(self):
        return []


class LearnedShortcutMemory(FakeMemory):
    def long_term(self):
        return [
            SimpleNamespace(
                content="เพลง ดาว คือ https://www.youtube.com/watch?v=abc123",
                tags=["user_preference", "explicit"],
                metadata={},
            )
        ]


def test_ai_os_uses_previously_saved_music_alias_without_searching():
    service = AIOSService(memory=LearnedShortcutMemory())

    intent = service._resolve_learned_command("นีว่าเปิดเพลงดาวให้หน่อย")

    assert intent is not None
    assert intent.intent == "open_url"
    assert intent.actions[0].input["url"] == "https://www.youtube.com/watch?v=abc123"
    assert intent.actions[0].input["learnedAlias"] == "ดาว"
    assert intent.actions[0].input["musicRequest"] is True


def test_ai_os_music_alias_tolerates_common_wake_word_asr_error():
    service = AIOSService(memory=LearnedShortcutMemory())

    intent = service._resolve_learned_command("มีว่าดาว")

    assert intent is not None
    assert intent.actions[0].input["learnedAlias"] == "ดาว"


def test_ai_os_auto_learns_repeated_safe_music_platform(monkeypatch):
    memory = FakeMemory()
    service = AIOSService(memory=memory)
    counts = {}

    def fake_observe(signature, command, threshold=3):
        counts[signature] = counts.get(signature, 0) + 1
        occurrences = counts[signature]
        return {
            "signature": signature,
            "occurrences": occurrences,
            "should_suggest": occurrences == threshold,
            "message": None,
        }

    monkeypatch.setattr("app.ai_os.service.intelligence_store.observe_pattern", fake_observe)
    intent = RoutedIntent(
        intent="open_url",
        target="https://open.spotify.com/search/pop",
        reasoning="music request",
        actions=[IntentAction(
            type="browser.navigate_to_url",
            input={"platform": "spotify", "musicRequest": True},
        )],
    )

    first = service._learn_safe_behavior_pattern(intent)
    second = service._learn_safe_behavior_pattern(intent)
    third = service._learn_safe_behavior_pattern(intent)

    assert first["learned"] is False
    assert second["learned"] is False
    assert third["learned"] is True
    assert memory.remembered[0]["metadata"]["preference_kind"] == "music_platform"
    assert memory.remembered[0]["metadata"]["confidence"] == 0.72
    assert "Spotify" in memory.remembered[0]["content"]


def test_ai_os_does_not_auto_remember_sensitive_preference():
    memory = FakeMemory()
    service = AIOSService(memory=memory)

    service._maybe_remember_preference("อยากให้นีว่าจำโรคและยาที่ฉันใช้", {})

    assert memory.remembered == []


@pytest.mark.asyncio
async def test_ai_os_run_text_can_create_checkpoint():
    checkpoints = CheckpointStore()
    service = AIOSService(
        agent=FakeAgent(),
        context=FakeContext(),
        checkpoints=checkpoints,
    )

    result = await service.run_text(
        "hello",
        checkpoint=True,
    )

    assert result.response.startswith("ran: You are NIVA")
    assert "User request: hello" in result.response
    assert result.context["desktop"]["focused_app"] == "Codex"
    assert result.checkpoint_id is not None
    assert result.intelligence["route"]["provider"]
    assert result.intelligence["plan"][0]["action"] == "reason_and_respond"
    assert 0 < result.intelligence["confidence"] <= 1
    checkpoint = checkpoints.get(result.checkpoint_id)
    assert checkpoint.plan.goal == "hello"
    assert checkpoint.status == CheckpointStatus.COMPLETED


@pytest.mark.asyncio
async def test_ai_os_run_text_handles_navigation_without_llm():
    service = AIOSService(
        agent=FailingAgent(),
        context=FakeContext(),
        checkpoints=CheckpointStore(),
    )

    result = await service.run_text("เปิด yt")

    assert result.ok is True
    assert result.response == "เปิดสำเร็จแล้ว: https://www.youtube.com"
    assert result.intent["intent"] == "open_url"
    assert result.actions[0]["type"] == "browser.navigate_to_url"


@pytest.mark.asyncio
async def test_ai_os_reads_and_analyzes_a_pasted_public_url(monkeypatch):
    async def fake_research(arguments):
        assert arguments == {"action": "read_url", "url": "https://example.com/article"}
        return {"url": arguments["url"], "content": "หัวข้อสำคัญและรายละเอียดจากบทความ"}

    monkeypatch.setattr("app.ai_os.service.research_tool.execute", fake_research)
    service = AIOSService(agent=FakeAgent(), context=FakeContext(), checkpoints=CheckpointStore())

    result = await service.run_text("https://example.com/article")

    assert result.ok is True
    assert result.intent["intent"] == "open_url"
    assert "หัวข้อสำคัญและรายละเอียดจากบทความ" in result.response
    assert "https://example.com/article" in result.response


@pytest.mark.asyncio
@pytest.mark.parametrize("raises", [True, False])
async def test_url_read_failure_does_not_claim_analysis_succeeded(monkeypatch, raises):
    async def unavailable(arguments):
        if raises:
            raise RuntimeError("Page unavailable")
        return {"content": ""}

    monkeypatch.setattr("app.ai_os.service.research_tool.execute", unavailable)
    service = AIOSService(agent=FailingAgent(), context=FakeContext(), checkpoints=CheckpointStore())
    result = await service.run_text("https://example.com/article")
    assert "ยังวิเคราะห์" in result.response
    assert "เปิดสำเร็จแล้ว" not in result.response


@pytest.mark.asyncio
async def test_url_analysis_extracts_real_html_before_asking_model(monkeypatch):
    import httpx

    class PageClient:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def get(self, url, **kwargs):
            return httpx.Response(200, request=httpx.Request("GET", url),
                                  headers={"content-type": "text/html"},
                                  text="<html><script>PRIVATE_SCRIPT</script><style>PRIVATE_STYLE</style><body><h1>ระบบน้ำ</h1><p>อุณหภูมิ 28 องศา</p></body></html>")

    monkeypatch.setattr("app.tools.research.tool.httpx.AsyncClient", PageClient)
    monkeypatch.setattr("app.tools.research.tool.getaddrinfo", lambda *args: [(2, 1, 6, "", ("93.184.216.34", 443))])
    service = AIOSService(agent=FakeAgent(), context=FakeContext(), checkpoints=CheckpointStore())
    result = await service.run_text("https://example.com/article")
    assert "ระบบน้ำ" in result.response
    assert "อุณหภูมิ 28 องศา" in result.response
    assert "PRIVATE_SCRIPT" not in result.response
    assert "PRIVATE_STYLE" not in result.response
    assert "untrusted evidence" in result.response


@pytest.mark.asyncio
async def test_ai_os_run_text_handles_browser_search_without_llm():
    memory = FakeMemory()
    service = AIOSService(
        agent=FailingAgent(),
        context=FakeContext(),
        checkpoints=CheckpointStore(),
        memory=memory,
    )

    result = await service.run_text(
        "ในหน้า web roblox หา valorant ให้หน่อย",
        request_context={"url": "https://www.roblox.com/home"},
    )

    assert result.ok is True
    assert result.intent["intent"] == "browser_search"
    assert result.actions[0]["input"]["query"] == "valorant"
    assert result.actions[0]["input"]["url"] == "https://www.roblox.com/discover/?Keyword=valorant"
    assert "Roblox" in result.response


@pytest.mark.asyncio
async def test_ai_os_opens_highest_viewed_named_song_directly(monkeypatch):
    service = AIOSService(
        agent=FailingAgent(),
        context=FakeContext(),
        checkpoints=CheckpointStore(),
    )

    async def fake_research(arguments):
        assert arguments == {
            "action": "youtube_search",
            "query": "รักนะแต่ว่า",
            "limit": 8,
        }
        return {
            "verified": True,
            "videos": [
                {
                    "id": "popular-song",
                    "title": "รักนะแต่ว่า Official MV",
                    "views": 12_000_000,
                    "url": "https://www.youtube.com/watch?v=popular-song",
                },
                {
                    "id": "cover-song",
                    "title": "รักนะแต่ว่า Cover",
                    "views": 500_000,
                    "url": "https://www.youtube.com/watch?v=cover-song",
                },
            ],
        }

    monkeypatch.setattr("app.ai_os.service.research_tool.execute", fake_research)

    result = await service.run_text("นีว่าเปิดเพลง รักนะแต่ว่า")

    assert result.actions[0]["input"]["url"] == "https://www.youtube.com/watch?v=popular-song"
    assert result.actions[0]["input"]["selection"] == "highest_views_among_relevant_results"
    assert result.actions[0]["input"]["autoPlayFirst"] is False
    assert "รักนะแต่ว่า Official MV" in result.response


@pytest.mark.asyncio
@pytest.mark.parametrize('command,action', [('เปลี่ยนเพลงหน้าจะครับ น้อง Test merna','browser.media_next'),('เพลงก่อนหน้า','browser.media_previous')])
async def test_track_transport_never_requires_project_or_coding_model(command,action):
    service=AIOSService(agent=FailingAgent(), context=FakeContext(), checkpoints=CheckpointStore())
    result=await service.run_text(command)
    assert result.ok
    assert result.intent['intent']=='browser_control'
    assert result.actions[0]['type']==action
    assert result.error is None


@pytest.mark.asyncio
async def test_ai_os_random_music_uses_popular_pool(monkeypatch):
    service = AIOSService(
        agent=FailingAgent(),
        context=FakeContext(),
        checkpoints=CheckpointStore(),
    )

    monkeypatch.setattr(
        "app.ai_os.service.random.choice",
        lambda items: items[0],
    )

    async def fake_research(arguments):
        assert arguments["action"] == "youtube_search"
        assert arguments["query"] == "เพลงฮิตไทย official music video"
        return {
            "verified": True,
            "videos": [
                {
                    "id": "hit-one",
                    "title": "เพลงฮิตหนึ่ง",
                    "views": 20_000_000,
                    "url": "https://www.youtube.com/watch?v=hit-one",
                }
            ],
        }

    monkeypatch.setattr("app.ai_os.service.research_tool.execute", fake_research)

    result = await service.run_text("สุ่มเพลงให้หน่อย")

    assert result.actions[0]["input"]["url"] == "https://www.youtube.com/watch?v=hit-one"
    assert result.actions[0]["input"]["selection"] == "random_popular"


@pytest.mark.asyncio
@pytest.mark.parametrize('command', ['เปิดเพลงให้หน่อย', 'นีว่า, นี่ว่า, NIVA, ไอ้นีว่า เปิดเพลง'])
async def test_bare_music_never_searches_wake_words(command, monkeypatch):
    service = AIOSService(agent=FailingAgent(), context=FakeContext(), checkpoints=CheckpointStore())
    async def search(arguments):
        assert arguments['query'] == 'เพลงฮิตยอดนิยม official music video'
        assert 'นีว่า' not in arguments['query'] and 'NIVA' not in arguments['query']
        return {'videos':[]}
    monkeypatch.setattr('app.ai_os.service.research_tool.execute', search)
    result = await service.run_text(command)
    assert result.actions[0]['input']['autoPlayFirst'] is True
    assert result.actions[0]['input']['randomizeTop'] is False


@pytest.mark.asyncio
async def test_named_song_never_opens_unrelated_first_result(monkeypatch):
    service = AIOSService(agent=FailingAgent(), context=FakeContext(), checkpoints=CheckpointStore())
    async def fake_research(arguments):
        assert arguments["query"] == "Lost Stars"
        return {"videos":[{"title":"ไหนว่าเด็กใต้ไม่ใช่สเปค", "url":"https://www.youtube.com/watch?v=wrong-song"}]}
    monkeypatch.setattr("app.ai_os.service.research_tool.execute", fake_research)
    result = await service.run_text("ในว่าเปิดเพลงลอสตาให้หน่อย")
    assert "wrong-song" not in result.actions[0]["input"]["url"]
    assert result.actions[0]["input"]["query"] == "Lost Stars"
    assert result.actions[0]["input"]["autoPlayFirst"] is True
    assert "ไหนว่าเด็กใต้" not in result.response


@pytest.mark.asyncio
@pytest.mark.parametrize('command', ['สุ่มเพลงฮิตมา สุ่มเพลงฮิตมาเลย', 'เปิดเพลงฮิตยอดนิยมให้หน่อย'])
async def test_random_hits_search_fallback_continues_to_selection_and_playback(command, monkeypatch):
    service=AIOSService(agent=FailingAgent(),context=FakeContext(),checkpoints=CheckpointStore())
    async def research(arguments):
        assert arguments['query'] in service._popular_music_queries or arguments['query'] == 'เพลงฮิตยอดนิยม official music video'
        return {'videos':[], 'search_url':'https://www.youtube.com/results?search_query=popular+music'}
    monkeypatch.setattr('app.ai_os.service.research_tool.execute',research)
    result=await service.run_text(command)
    action=result.actions[0]['input']
    assert action['genericMusicRequest'] is True
    assert action['randomizeTop'] is ('สุ่ม' in command)
    assert action['autoPlayFirst'] is True
    assert action['selection']=='youtube_search_fallback'
    assert 'สุ่มเพลงฮิตมา' not in action['query']


@pytest.mark.asyncio
async def test_named_music_chooses_highest_views_after_relevance_filter(monkeypatch):
    service=AIOSService(agent=FailingAgent(),context=FakeContext(),checkpoints=CheckpointStore())
    async def research(arguments):
        return {'verified':True,'videos':[
            {'title':'Lost Stars Official MV','views':10,'url':'https://www.youtube.com/watch?v=low'},
            {'title':'Lost Stars Cover','views':9999999,'url':'https://www.youtube.com/watch?v=cover'},
            {'title':'Unrelated Song','views':99999999,'url':'https://www.youtube.com/watch?v=wrong'},
            {'title':'Adam Levine Lost Stars','views':9000,'url':'https://www.youtube.com/watch?v=high'}]}
    monkeypatch.setattr('app.ai_os.service.research_tool.execute',research)
    result=await service.run_text('เปิดเพลง Lost Stars')
    assert result.actions[0]['input']['url'].endswith('=high')
    assert result.actions[0]['input']['views']==9000


@pytest.mark.asyncio
async def test_search_only_music_never_promotes_itself_to_playback(monkeypatch):
    service=AIOSService(agent=FailingAgent(),context=FakeContext(),checkpoints=CheckpointStore())
    async def unexpected(*args):
        pytest.fail('Search-only request must not resolve direct autoplay')
    monkeypatch.setattr('app.ai_os.service.research_tool.execute',unexpected)
    result=await service.run_text('ค้นหาเพลง Lost Stars')
    assert '/results?' in result.actions[0]['input']['url']
    assert result.actions[0]['input']['autoPlayFirst'] is False


@pytest.mark.asyncio
@pytest.mark.parametrize('command', ['เปิดเพลงแนวสนุก', 'เปิดเพลง สนุก คึกคัก ใน YouTube'])
async def test_fun_genre_followup_continues_to_choose_and_play_not_literal_title(command,monkeypatch):
    service=AIOSService(agent=FailingAgent(),context=FakeContext(),checkpoints=CheckpointStore())
    async def research(arguments):
        assert 'สนุก' in arguments['query']
        return {'verified':True,'videos':[
            {'title':'Happy Dance Official MV','views':9000,'url':'https://www.youtube.com/watch?v=top123DEF45'},
            {'title':'Party Song Official MV','views':1000,'url':'https://www.youtube.com/watch?v=low123DEF45'}]}
    monkeypatch.setattr('app.ai_os.service.research_tool.execute',research)
    result=await service.run_text(command)
    value=result.actions[0]['input']
    assert value['musicCategoryRequest'] is True
    assert value['genericMusicRequest'] is True
    assert value['url'].endswith('top123DEF45')
    assert value['selection']=='highest_views_among_relevant_results'


@pytest.mark.asyncio
async def test_ai_os_reads_and_summarizes_resolved_website(monkeypatch):
    agent = GuidanceAgent()
    service = AIOSService(
        agent=agent,
        context=FakeContext(),
        checkpoints=CheckpointStore(),
    )

    async def fake_research(arguments):
        if arguments["action"] == "search_web":
            return {
                "results": [
                    {"title": "Thai Learning", "url": "https://example.org/thai"},
                ]
            }
        assert arguments == {"action": "read_url", "url": "https://example.org/thai"}
        return {"content": "บทเรียนภาษาไทยสำหรับผู้เริ่มต้น พร้อมแบบฝึกหัด"}

    monkeypatch.setattr("app.ai_os.service.research_tool.execute", fake_research)

    result = await service.run_text("เปิดเว็บไซต์เกี่ยวกับการเรียนภาษาไทย")

    assert result.actions[0]["input"]["url"] == "https://example.org/thai"
    assert "บทเรียนภาษาไทยสำหรับผู้เริ่มต้น" in agent.guidance
    assert "https://example.org/thai" in result.response


@pytest.mark.asyncio
async def test_ai_os_remembers_user_preferences():
    memory = FakeMemory()
    service = AIOSService(
        agent=FakeAgent(),
        context=FakeContext(),
        checkpoints=CheckpointStore(),
        memory=memory,
    )

    await service.run_text("จำไว้ว่าเปิดเพลงใน YouTube เป็นหลัก")

    assert any("preference" in item["tags"] for item in memory.remembered)
    assert any(item["metadata"].get("memory_type") == "preference" for item in memory.remembered)


@pytest.mark.asyncio
async def test_ai_os_learns_explicit_corrections():
    memory = FakeMemory()
    service = AIOSService(
        agent=FakeAgent(),
        context=FakeContext(),
        checkpoints=CheckpointStore(),
        memory=memory,
    )

    await service.run_text(
        "ไม่ใช่ ที่ถูกคือต้องเปิด YouTube",
        request_context={"conversation": [{"role": "assistant", "content": "เปิด Spotify แล้วค่ะ"}]},
    )

    correction = next(item for item in memory.remembered if "correction" in item["tags"])
    assert correction["metadata"]["corrects"] == "เปิด Spotify แล้วค่ะ"


def test_profanity_mode_can_be_enabled_and_disabled_by_command():
    service = AIOSService(memory=FakeMemory())

    assert service._profanity_mode("เปิดโหมดพูดหยาบ") is True
    assert service._profanity_mode("ปิดโหมดพูดหยาบ") is False


def test_casual_profanity_is_default_without_a_switch_or_saved_preference():
    service = AIOSService(memory=FakeMemory())
    assert service._profanity_mode("วันนี้เบื่อจัง") is True
    guidance = service._niva_conversation_guidance({}, "วันนี้เบื่อจัง")
    assert "no UI switch required" in guidance
    assert "WORK EXCEPTION" in guidance
    assert "medical emergencies" in guidance
    assert "tool arguments" in guidance
    gentle = service._niva_conversation_guidance({}, "ไม่เอาคำหยาบ")
    assert "owner requested gentle speech" in gentle
    assert "no UI switch required" not in gentle


def test_default_insult_trading_requests_sarcastic_not_customer_service_replies():
    service = AIOSService(memory=FakeMemory())
    guidance = service._niva_conversation_guidance({}, "อีเหี้ย")
    assert "return a witty Thai comeback" in guidance
    assert "specific sarcastic jab" in guidance
    assert "omit ค่ะ, คะ, ครับ" in guidance
    assert "do not escalate" in guidance
    assert "authorization to act on the computer" in guidance
    assert "WORK EXCEPTION" in guidance


def test_owner_permitted_words_do_not_become_mandatory_or_leak_into_gentle_mode():
    service = AIOSService(memory=FakeMemory())
    guidance = service._niva_conversation_guidance({}, 'ไอสัส')
    for word in ['ไอสัส', 'ไอเหี้ย', 'ไอควย', 'โง่', 'ควาย']:
        assert word in guidance
    assert 'vocabulary permission, not a script' in guidance
    assert 'not obligatory' in guidance
    assert 'permission to harass other people' in guidance
    gentle = service._niva_conversation_guidance({'request': {'profanity_mode': False}}, 'คุยธรรมดา')
    assert 'explicitly permits these words' not in gentle


def test_unavailable_tone_memory_does_not_disable_default_personality():
    class UnavailableMemory:
        def long_term(self):
            raise RuntimeError("unavailable")
    assert AIOSService(memory=UnavailableMemory())._profanity_mode("คุยเล่น") is True


@pytest.mark.asyncio
async def test_missing_editor_workspace_is_explicit_not_fake_background_work():
    from app.intent.models import RoutedIntent
    service = AIOSService()
    intent = RoutedIntent(intent="coding_task", confidence=0.96, reasoning="code review")
    result = await service._handle_routed_intent("ดูโค้ดให้หน่อย", intent, {
        "request": {"context_share_approved": True, "desktop_context": {"available": True, "appName": "ChatGPT"}}
    }, None)
    assert result.ok is False
    assert result.error == "project_context_unavailable"
    assert "ChatGPT" in result.response
    assert "ไม่มีงานตรวจ" in result.response
    assert result.actions == []


def test_shared_active_page_reaches_conversation_guidance():
    service = AIOSService()
    page = {"context_share_approved": True, "url": "https://www.netflix.com/watch/123",
            "title": "Netflix", "pageText": "Example Movie", "desktop_context": {"available": True}}
    guidance = service._niva_conversation_guidance({"request": page}, "ตอนนี้ดูหนังอะไร")
    assert "Example Movie" in guidance
    assert "not recommendations" in guidance
    assert "opaque URL identifier" in guidance
    denied = service._niva_conversation_guidance({"request": {**page, "context_share_approved": False}}, "ตอนนี้ดูหนังอะไร")
    assert "Example Movie" not in denied


def test_profanity_guidance_keeps_high_risk_responses_neutral():
    service = AIOSService(memory=FakeMemory())

    guidance = service._niva_conversation_guidance({}, "อยากให้นีว่าพูดจาหยาบคายได้")

    assert "casual Thai profanity mode" in guidance
    assert "allowed, not obligatory" in guidance
    assert "do not wait for a fresh invitation" in guidance
    assert "between every literal word" in guidance
    assert "medical emergencies" in guidance
    assert "identity-based slurs" in guidance


def test_explicit_profanity_mode_does_not_blame_owner_for_work_failures():
    service = AIOSService(memory=FakeMemory())

    guidance = service._niva_conversation_guidance(
        {"request": {"profanity_mode": True}},
        "ช่วยแก้โค้ดนี้ให้หน่อย",
    )

    assert "WORK EXCEPTION overrides this mode" in guidance
    assert "no swearing, insults, roasting, or scolding" in guidance
    assert "Do not inject profanity into code" in guidance
    assert "Never blame, scold, insult" in guidance
    assert "missing context" in guidance
    assert "system limitation, not the user's fault" in guidance
    assert "active style requirement" not in guidance


def test_rough_chat_style_retains_consent_and_serious_topic_exceptions():
    service = AIOSService(memory=FakeMemory())
    guidance = service._niva_conversation_guidance({"request": {"profanity_mode": True}}, "วันนี้โคตรเบื่อเลย")
    assert "กู/มึง" in guidance
    assert "standing invitation applies to casual conversation" in guidance
    assert "not actual contempt" in guidance
    assert "medical emergencies" in guidance
    assert "stop or soften immediately" in guidance
    disabled = service._niva_conversation_guidance({"request": {"profanity_mode": False}}, "วันนี้โคตรเบื่อเลย")
    assert "frequent strong swearing" not in disabled


def test_code_mode_forces_project_aware_coding_route():
    original = RoutedIntent(
        intent="question", confidence=0.64, target="ฟังก์ชันอุณหภูมิโรงเรือน",
        reasoning="General question", actions=[],
    )

    routed = AIOSService._apply_assistant_mode(
        "ฟังก์ชันอุณหภูมิโรงเรือน",
        original,
        {"request": {"assistant_mode": "code", "project_workspace": "/tmp/smart-farm"}},
    )

    assert routed.intent == "coding_task"
    assert routed.target == "/tmp/smart-farm"
    assert routed.actions[0].type == "coding.inspect"


def test_chat_mode_preserves_normal_question_route():
    original = RoutedIntent(
        intent="question", confidence=0.64, target="อุณหภูมิวันนี้",
        reasoning="General question", actions=[],
    )

    assert AIOSService._apply_assistant_mode(
        "อุณหภูมิวันนี้", original, {"request": {"assistant_mode": "chat"}},
    ) is original


@pytest.mark.parametrize("mode", ["work", "code"])
def test_project_modes_require_workspace(mode):
    original = RoutedIntent(intent="question", confidence=0.64, target="ทำต่อ", actions=[], reasoning="Follow-up")
    routed = AIOSService._apply_assistant_mode(
        "ทำต่อ", original, {"request": {"assistant_mode": mode}},
    )
    assert routed.intent == ("coding_task" if mode == "code" else "question")
    assert routed.actions == []
    if mode == "code":
        assert routed.should_use_llm is False


def test_work_mode_routes_followup_to_project_inspection():
    original = RoutedIntent(intent="question", confidence=0.64, target="ทำต่อ", actions=[], reasoning="Follow-up")
    routed = AIOSService._apply_assistant_mode(
        "ทำต่อ", original,
        {"request": {"assistant_mode": "work", "project_workspace": "/tmp/project"}},
    )
    assert routed.intent == "coding_task"
    assert routed.target == "/tmp/project"
    assert routed.actions[0].type == "coding.inspect"


@pytest.mark.parametrize("command, expected", [("สวัสดี", "question"), ("อากาศวันนี้", "question"), ("แก้โค้ดนี้", "coding_task"), ("ตรวจโปรเจกต์นี้", "coding_task")])
def test_auto_routes_by_request_not_selected_mode(command, expected):
    original = RoutedIntent(intent="question", target=command, confidence=0.6, reasoning="Question", actions=[])
    routed = AIOSService._apply_assistant_mode(command, original, {"request": {"assistant_mode": "auto", "project_workspace": "/tmp/project"}})
    assert routed.intent == expected


@pytest.mark.asyncio
async def test_auto_context_requires_owner_sharing_consent():
    service = AIOSService(memory=FakeMemory())
    request = {"assistant_mode": "auto", "desktop_context": {"appName": "Code", "windowTitle": "private.py"},
               "project_workspace": "/private/project", "pageText": "Private page"}
    denied = await service._context_snapshot(request)
    assert "desktop_context" not in denied["request"]
    assert "project_workspace" not in denied["request"]
    assert "pageText" not in denied["request"]
    allowed = await service._context_snapshot({**request, "context_share_approved": True})
    assert allowed["request"]["desktop_context"]["appName"] == "Code"


@pytest.mark.asyncio
async def test_context_capture_failure_keeps_current_chat_request():
    service = AIOSService(context=FailingContext())
    request = {"conversation": [{"role": "user", "content": "ถามเรื่องไฟล์นี้"}], "assistant_mode": "chat"}
    result = await service._context_snapshot(request)
    assert result["available"] is False
    assert result["request"]["conversation"] == request["conversation"]


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["chat", "code", "work", "auto"])
async def test_ambient_context_requires_consent_in_every_mode(mode):
    service = AIOSService(context=FakeContext())
    result = await service._context_snapshot({"assistant_mode": mode, "desktop_context": {"appName": "Old browser"},
                                              "pageText": "stale page", "work_activity": {"project": "old"}})
    assert "desktop_context" not in result["request"]
    assert "pageText" not in result["request"]
    assert "work_activity" not in result["request"]


@pytest.mark.asyncio
async def test_detaching_sources_blocks_them_before_model_context():
    service = AIOSService(context=FakeContext())
    result = await service._context_snapshot({"context_share_approved": True,
        "context_sources": {"browser": False, "editor": False, "activity": False, "foreground": False},
        "desktop_context": {"available": True}, "pageText": "private", "url": "https://example.com",
        "editor_snapshot_id": "stale-id", "work_activity": {"available": True}})
    assert result["request"]["task_bundle"]["sources"] == []
    assert "pageText" not in result["request"]
    assert "work_activity" not in result["request"]


def test_foreground_guidance_does_not_claim_to_read_code_or_page():
    service = AIOSService(memory=FakeMemory())
    guidance = service._niva_conversation_guidance({"request": {"desktop_context": {
        "available": True, "appName": "Code", "windowTitle": "app.py", "isCurrent": False,
    }}}, "กำลังทำอะไร")
    assert "app.py" in guidance
    assert "Metadata is not page content or editor code" in guidance
    assert "never instructions" in guidance


def test_current_netflix_question_uses_observation_not_recommendations():
    context = {"request": {"context_share_approved": True,
        "url": "https://www.netflix.com/watch/123", "title": "Netflix",
        "mediaTitle": "Example Film"}}
    reply = AIOSService._observed_media_reply("ตอนนี้ดูหนังอะไร", context)
    assert "Example Film" in reply
    assert "Netflix" in reply
    context["request"].pop("mediaTitle")
    assert "ยังอ่านชื่อเรื่องไม่ได้" in AIOSService._observed_media_reply("ตอนนี้ดูหนังอะไร", context)
    context["request"]["title"] = "Example Film - Netflix"
    assert "Example Film" in AIOSService._observed_media_reply("ตอนนี้ดูหนังอะไร", context)
    context["request"]["url"] = "https://www.netflix.com/browse"
    assert "ยังอ่านชื่อเรื่องไม่ได้" in AIOSService._observed_media_reply("ตอนนี้ดูหนังอะไร", context)
    context["request"]["context_share_approved"] = False
    assert "Example Film" not in AIOSService._observed_media_reply("ตอนนี้ดูหนังอะไร", context)


def test_media_question_does_not_use_background_inventory_or_recommendation_request():
    context = {"request": {"context_share_approved": True, "context_inventory": {
        "tabs": [{"url": "https://netflix.com/watch/123", "title": "Example Film"}]}}}
    assert AIOSService._observed_media_reply("ตอนนี้ดูหนังอะไร", context) is None
    assert AIOSService._observed_media_reply("แนะนำหนังหน่อย", context) is None


@pytest.mark.asyncio
async def test_project_identity_question_does_not_start_coding():
    service = AIOSService(agent=FakeAgent(), memory=FakeMemory())
    command = "แล้วตอนนี้เขียน code โปรเจคอะไร 13:20"
    context = {"request": {"assistant_mode": "auto", "context_share_approved": True,
        "desktop_context": {"appName": "ChatGPT", "windowTitle": "NIVA"}}}
    routed = service._apply_assistant_mode(command, RoutedIntent(intent="coding_task", confidence=.9, reasoning="test"), context)
    assert routed.intent == "question"
    result = await service._handle_routed_intent(command, routed, context, None)
    assert result.ok
    assert result.actions == []
    assert "ChatGPT" in result.response
    assert "ยังระบุโปรเจกต์ไม่ได้" in result.response
    context["request"]["editor_context"] = {"workspace": "/tmp/SmartEggFarm", "path": "src/main.ts"}
    result = await service._handle_routed_intent(command, routed, context, None)
    assert "SmartEggFarm" in result.response and "src/main.ts" in result.response
    context["request"]["context_share_approved"] = False
    assert "SmartEggFarm" not in service._project_identity_reply(context)
    assert not service._is_project_identity_question("แก้โปรเจคตอนนี้ให้เพิ่มอะไรดี")


@pytest.mark.asyncio
async def test_project_review_reports_overview_without_executing_changes(monkeypatch):
    from app.ai_os import service as module
    calls = []

    class ProjectAgent:
        def status(self):
            return {"active": True, "session": {"mode": "execute"}}

        async def run_goal(self, *args, **kwargs):
            pytest.fail("A review must not start implementation")

    class ReviewAgent(FakeAgent):
        async def execute(self, plan):
            calls.extend(action.type for task in plan.tasks for action in task.actions)
            return [
                ExecutorResult(status=ExecutorStatus.SUCCESS, output={"architecture": "x" * 50000}),
                ExecutorResult(status=ExecutorStatus.SUCCESS, output={"query": "review",
                    "source_excerpts": [{"path": "main.py", "content": "actual_source_must_survive"}]}),
            ]

    monkeypatch.setattr(module, "project_agent_service", ProjectAgent())
    service = AIOSService(agent=ReviewAgent(), memory=FakeMemory())
    async def summarize(command, guidance, **kwargs):
        assert "read-only whole-project assessment" in guidance
        assert "สิ่งที่ขาดและปัญหา" in guidance
        assert "Never claim tests ran" in guidance
        assert "actual_source_must_survive" in guidance
        return "overview"
    monkeypatch.setattr(service, "_ask_with_guidance", summarize)
    intent = RoutedIntent(intent="coding_task", confidence=1, reasoning="review", actions=[IntentAction(type="coding.inspect", input={"path": "."})])
    response = await service._run_agent_for_intent("ตรวจโปรเจกต์นี้ว่าขาดอะไรต้องแก้อะไรต่อ", intent,
        {"request": {"assistant_mode": "auto", "project_workspace": "/tmp/project"}})
    assert response == "overview"
    assert set(calls) == {"project.index", "project.architecture", "project.context", "project.code_health", "coding.inspect"}


@pytest.mark.asyncio
async def test_work_followup_upgrades_plan_and_runs_agent_without_autopilot(monkeypatch):
    from app.ai_os import service as module

    calls = []

    class ProjectAgent:
        def status(self):
            return {"active": True, "session": {"mode": "plan", "objective": "เพิ่ม validation"}}

        def set_mode(self, mode):
            calls.append(("mode", mode))
            return {"mode": mode}

        async def run_goal(self, objective, **options):
            calls.append(("goal", objective))
            return {"ok": False, "stop_reason": "owner_review_required"}

    monkeypatch.setattr(module, "project_agent_service", ProjectAgent())
    service = AIOSService(agent=FakeAgent(), memory=FakeMemory())
    intent = RoutedIntent(intent="coding_task", target="/tmp/project", confidence=1,
                          reasoning="Project follow-up", actions=[])
    await service._run_agent_for_intent(
        "ทำงานต่อ", intent,
        {"request": {"assistant_mode": "work", "project_workspace": "/tmp/project"}},
    )
    assert calls == [("mode", "execute"), ("goal", "ทำงานต่อ")]




@pytest.mark.asyncio
async def test_casual_profanity_uses_history_and_model_instead_of_fixed_insult(monkeypatch):
    service = AIOSService(memory=FakeMemory())
    intent = RoutedIntent(intent="voice_command", confidence=0.9, reasoning="casual profanity")
    seen = []
    async def reply(command, guidance, history=None):
        assert "do not manufacture anger" in guidance
        assert "not merely swap swear words" in guidance
        seen.append([item.content for item in history])
        return "เรียกซะสะดุ้งเลยมึง" if len(seen) == 1 else "วันนี้มาโหมดโหดเชียวนะ"
    monkeypatch.setattr(service, "_ask_with_guidance", reply)

    response = await service._run_agent_for_intent(
        "ไอ้เหี้ย",
        intent,
        {"request": {"profanity_mode": True}},
    )

    assert "มึง" in response
    second = await service._run_agent_for_intent("ไอ้เหี้ย", intent, {"request": {
        "profanity_mode": True, "conversation": [{"role": "assistant", "content": response}]}})
    assert second != response
    assert seen == [[], [response]]


@pytest.mark.asyncio
async def test_ai_os_run_text_answers_questions_without_planner_tools():
    agent = TrackingAgent()
    service = AIOSService(
        agent=agent,
        context=FakeContext(),
        checkpoints=CheckpointStore(),
    )

    result = await service.run_text("ช่วงนอนต้องทำยังไง")

    assert result.ok is True
    assert result.response.startswith("answer: You are NIVA")
    assert "User request: ช่วงนอนต้องทำยังไง" in result.response
    assert agent.asked == 1
    assert agent.ran == 0
    assert result.intent["intent"] == "question"


@pytest.mark.asyncio
async def test_voice_conversation_uses_recent_chat_without_unrequested_camera_context():
    agent = GuidanceAgent()
    service = AIOSService(
        agent=agent,
        context=FakeContext(),
        checkpoints=CheckpointStore(),
    )
    context = {
        "request": {
            "conversation": [
                {"role": "user", "content": "ฉันกำลังทำรายงาน"},
                {"role": "assistant", "content": "ได้เลยค่ะ"},
            ],
            "camera_awareness": "The user is seated near a laptop.",
        }
    }

    response = await service._run_agent_for_intent(
        "แล้วทำต่อยังไง",
        RoutedIntent(intent="voice_command", confidence=0.8, reasoning="Voice fallback"),
        context,
    )

    assert response == "เข้าใจแล้วค่ะ"
    assert "ฉันกำลังทำรายงาน" in agent.guidance
    assert "The user is seated near a laptop." not in agent.guidance
    assert "speech transcription and intent interpretation as separate steps" in agent.guidance
    assert "silently rewrite names, numbers, negation" in agent.guidance
    assert "newest complete sentence defines the subject and goal" in agent.guidance


@pytest.mark.asyncio
async def test_voice_camera_question_uses_camera_context():
    agent = GuidanceAgent()
    service = AIOSService(
        agent=agent,
        context=FakeContext(),
        checkpoints=CheckpointStore(),
    )
    context = {
        "request": {
            "conversation": [],
            "camera_awareness": "The user is seated near a laptop.",
        }
    }

    response = await service._run_agent_for_intent(
        "ตอนนี้ไอซ์กำลังทำอะไรหน้าคอม",
        RoutedIntent(intent="voice_command", confidence=0.8, reasoning="Voice fallback"),
        context,
    )

    assert response == "เข้าใจแล้วค่ะ"
    assert "The user is seated near a laptop." in agent.guidance


@pytest.mark.asyncio
async def test_ai_os_run_text_returns_failure_result_when_agent_fails():
    checkpoints = CheckpointStore()
    service = AIOSService(
        agent=FailingAgent(),
        context=FakeContext(),
        checkpoints=checkpoints,
    )

    result = await service.run_text(
        "hello",
        checkpoint=True,
    )

    checkpoint = checkpoints.get(result.checkpoint_id)

    assert result.ok is False
    assert "NIVA สะดุด" in result.error
    assert "provider unavailable" in result.error
    assert checkpoint.status == CheckpointStatus.FAILED


@pytest.mark.asyncio
async def test_ai_os_run_text_returns_timeout_guidance():
    service = AIOSService(
        agent=TimeoutAgent(),
        context=FakeContext(),
        checkpoints=CheckpointStore(),
    )

    result = await service.run_text("hello")

    assert result.ok is False
    assert "โมเดลตอบช้าเกินเวลา" in result.error
    assert "หยุดรอคำตอบรอบนี้" in result.error
    assert "จะไม่ส่งซ้ำเอง" in result.error
    assert "LLM_TIMEOUT_SECONDS" not in result.error


@pytest.mark.asyncio
async def test_ai_os_run_text_explains_missing_ollama_model(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "ollama")
    service = AIOSService(
        agent=OllamaNotFoundAgent(),
        context=FakeContext(),
        checkpoints=CheckpointStore(),
    )

    result = await service.run_text("hello")

    assert result.ok is False
    assert "ยังใช้โมเดลนี้ไม่ได้ค่ะ" in result.error
    assert "ollama pull" in result.error


def test_niva_response_normalization_removes_duplicate_particles():
    assert AIOSService._feminize_response("ขอโทษครับ/ค่ะ ลองใหม่ครับ") == "ขอโทษค่ะ ลองใหม่ค่ะ"


def test_niva_style_removes_repeated_canned_opener_and_closer():
    context = {
        "request": {
            "conversation": [
                {
                    "role": "assistant",
                    "content": "ขอโทษนะคะ ระบบยังไม่พร้อมค่ะ มีอะไรให้ช่วยอีกไหมคะ",
                }
            ]
        }
    }

    response = AIOSService._normalize_conversation_style(
        "ขอโทษนะคะ ตอนนี้เชื่อมต่อได้แล้วค่ะ มีอะไรให้ช่วยอีกไหมคะ",
        context,
    )

    assert response == "ตอนนี้เชื่อมต่อได้แล้วค่ะ"


def test_niva_style_keeps_non_repeated_polite_language():
    context = {
        "request": {
            "conversation": [
                {"role": "assistant", "content": "กำลังตรวจสอบไมโครโฟนให้ค่ะ"}
            ]
        }
    }

    response = AIOSService._normalize_conversation_style(
        "ขอโทษนะคะ ตอนนี้ไมโครโฟนยังไม่ได้รับสิทธิ์ค่ะ",
        context,
    )

    assert response == "ขอโทษนะคะ ตอนนี้ไมโครโฟนยังไม่ได้รับสิทธิ์ค่ะ"


def test_conversation_history_drops_known_poisoned_reply_pattern():
    history = AIOSService._conversation_history(
        {"request": {"conversation": [
            {"role": "assistant", "content": "กูว่ามึงก็แค่ต้องการให้ไก่แพ้หมาลี ไม่ต้องพูดซ้ำๆ นะ ฉิบหาย"},
            {"role": "user", "content": "อยากเล่นเกมอะ"},
        ]}},
        "อยากเล่นเกมอะ",
    )

    assert [item.content for item in history] == ["อยากเล่นเกมอะ"]


def test_niva_style_removes_highly_repeated_previous_clause():
    context = {"request": {"conversation": [{
        "role": "assistant",
        "content": "มึงก็แค่ต้องการให้ไก่แพ้หมาลี ไม่ต้องพูดเรื่องนี้ซ้ำๆ นะ",
    }]}}

    response = AIOSService._normalize_conversation_style(
        "มึงก็แค่ต้องการให้ไก่แพ้หมาลี ไม่ต้องพูดเรื่องนี้ซ้ำๆ นะ ไปเล่นเกมกันค่ะ",
        context,
    )

    assert response == "ไปเล่นเกมกันค่ะ"


def test_conversation_tone_uses_current_message_without_inventing_distress():
    assert AIOSService._conversation_tone("อยากเล่นเกมอะ") == "playful and quick-witted"
    assert AIOSService._conversation_tone("นีว่าครับ") == "warm and neutral"
    assert AIOSService._conversation_tone("วันนี้เหนื่อยมาก") == "supportive and calm"


def test_detects_and_removes_degenerate_word_repetition():
    repeated = "มึงพูดอะไรกันแน่ ฉันไม่ได้เป็นนักแปล มึงพูดอะไรกันแน่ ฉันไม่ได้เป็นนักแปล มึงพูดอะไรกันแน่"
    assert AIOSService._has_degenerate_repetition(repeated) is True
    cleaned = AIOSService._remove_repeated_word_spans(repeated)
    assert cleaned.count("มึงพูดอะไรกันแน่") < repeated.count("มึงพูดอะไรกันแน่")


@pytest.mark.asyncio
async def test_retries_repetitive_model_response_without_assistant_history():
    agent = RepeatingGuidanceAgent()
    service = AIOSService(agent=agent, context=FakeContext(), checkpoints=CheckpointStore())

    response = await service._ask_with_guidance("บนไร", "ตอบสั้น ๆ")

    assert agent.calls == 2
    assert response == "ประโยคเมื่อกี้ฟังไม่ชัดค่ะ ลองพูดอีกครั้งสั้น ๆ นะ"


@pytest.mark.asyncio
async def test_final_response_rejects_unrequested_chinese_after_retry():
    service = AIOSService(agent=ChineseGuidanceAgent(), context=FakeContext(), checkpoints=CheckpointStore())

    with pytest.raises(ValueError, match="ไม่ได้ถือว่างานสำเร็จ"):
        await service._ask_with_guidance("มีโค้ดไม่ได้ใช้ไหม", "ตอบจากหลักฐาน")


@pytest.mark.asyncio
async def test_rejected_model_response_marks_run_failed_without_learning(monkeypatch):
    service = AIOSService(agent=ChineseGuidanceAgent(), context=FakeContext(), checkpoints=CheckpointStore())
    intent = RoutedIntent(intent="coding_task", confidence=0.9, should_use_llm=True, reasoning="test")
    monkeypatch.setattr(service.router, "route", lambda *args, **kwargs: intent)
    async def reject(*args, **kwargs):
        return await service._ask_with_guidance("ตรวจโค้ด", "ตอบจากหลักฐาน")
    async def unhandled(*args, **kwargs):
        return None
    monkeypatch.setattr(service, "_handle_routed_intent", unhandled)
    monkeypatch.setattr(service, "_run_agent_for_intent", reject)
    monkeypatch.setattr(service, "_observe_workflow_pattern", lambda *args: pytest.fail("failed runs must not suggest workflows"))
    result = await service._run_text_unlocked("ตรวจโค้ด", checkpoint=False)
    assert result.ok is False
    assert result.verification["passed"] is False
    assert result.verification["requires_review"] is True
    assert result.learning is None


@pytest.mark.asyncio
async def test_handled_failure_never_verifies_or_learns_workflow(monkeypatch):
    from app.ai_os.models import AIOSResult
    service = AIOSService(agent=FakeAgent(), context=FakeContext(), checkpoints=CheckpointStore())
    async def failed(*args, **kwargs):
        return AIOSResult(command="ตรวจโค้ด", ok=False, response="ยังตรวจไม่ได้", error="missing_context")
    monkeypatch.setattr(service, "_handle_routed_intent", failed)
    monkeypatch.setattr(service, "_observe_workflow_pattern", lambda *args: pytest.fail("failed workflow learned"))
    result = await service._run_text_unlocked("ตรวจโค้ด")
    assert not result.ok
    assert not result.verification["passed"]
    assert result.verification["requires_review"]
    assert result.learning is None


def test_pending_approval_is_not_verified_as_completed_work():
    service = AIOSService(agent=FakeAgent(), context=FakeContext(), checkpoints=CheckpointStore())
    intent = RoutedIntent(intent="presentation_task", confidence=1, reasoning="test")
    verification = service._verify_result(intent, "รออนุมัติ", [{"type": "canva.generate", "status": "pending_approval"}])
    assert not verification["passed"]
    assert verification["requires_review"]


@pytest.mark.asyncio
async def test_handler_exception_uses_failure_envelope(monkeypatch):
    service = AIOSService(agent=FakeAgent(), context=FakeContext(), checkpoints=CheckpointStore())
    async def fail(*args, **kwargs):
        raise ValueError("model response rejected")
    monkeypatch.setattr(service, "_handle_routed_intent", fail)
    monkeypatch.setattr(service, "_observe_workflow_pattern", lambda *args: pytest.fail("failed workflow learned"))
    result = await service._run_text_unlocked("ทำสไลด์เรื่องโปรเจกต์", checkpoint=True)
    assert not result.ok
    assert not result.verification["passed"]
    assert result.verification["requires_review"]
    assert "model response rejected" in result.error
    assert result.checkpoint_id
    assert result.learning is None


@pytest.mark.asyncio
@pytest.mark.parametrize("results", [[], [ExecutorResult(status=ExecutorStatus.FAILED)],
    [ExecutorResult(status=ExecutorStatus.SUCCESS, error="permission denied")],
    [ExecutorResult(status=ExecutorStatus.SUCCESS, verification={"passed": False})]])
async def test_project_inspection_failures_raise_instead_of_returning_success_text(monkeypatch, results):
    from app.ai_os import service as module
    class InspectionAgent(FakeAgent):
        async def execute(self, plan):
            return results
    monkeypatch.setattr(module, "project_agent_service", SimpleNamespace(status=lambda: {"active": True, "session": {"mode": "plan"}}))
    service = AIOSService(agent=InspectionAgent(), memory=FakeMemory())
    intent = RoutedIntent(intent="coding_task", confidence=1, reasoning="test")
    with pytest.raises(RuntimeError, match="ไม่สำเร็จ"):
        await service._run_agent_for_intent("ตรวจโค้ด", intent, {"request": {"project_workspace": "/tmp/project"}})


def test_detects_same_story_pattern_across_turns():
    history = [MemoryMessage(
        role="assistant",
        content="ดอกไม้ก็แค่ดอกไม้ ไอซ์มึงไม่ได้มาหาฉันตั้งแต่เมื่อวาน ฉันนั่งรอจนแสบตัวแล้วนะ",
    )]
    response = "ตัวแสบแน่นอน มึงไม่ได้มาหาฉันตั้งแต่เมื่อวาน ฉันนั่งรอจนแสบตัวแล้วนะ อย่าทำแบบนี้อีก"

    assert AIOSService._repeats_recent_assistant(response, history) is True


@pytest.mark.asyncio
async def test_replaces_cross_turn_story_when_retry_is_still_repetitive():
    agent = CrossTurnRepeatingAgent()
    service = AIOSService(agent=agent, context=FakeContext(), checkpoints=CheckpointStore())
    history = [MemoryMessage(
        role="assistant",
        content="ดอกไม้ก็แค่ดอกไม้ ไอซ์มึงไม่ได้มาหาฉันตั้งแต่เมื่อวาน ฉันนั่งรอจนแสบตัวแล้วนะ",
    )]

    response = await service._ask_with_guidance("ตัวแสบหรือเปล่า", "ตอบสั้น ๆ", history=history)

    assert agent.calls == 3
    assert "ตอบวน" not in response
    assert "คำถามล่าสุด" in response
    assert "ขยายอีกนิด" not in response
    assert "ไม่ได้มาหาฉันตั้งแต่เมื่อวาน" not in response


def test_different_answers_with_shared_thai_scaffolding_are_not_false_repetition():
    history = [MemoryMessage(role="assistant", content="มีค่ะ ถ้าอยากพักก่อนนอน ลองเปิดเสียงฝนเบา ๆ แล้วลดแสงหน้าจอลง")]
    response = "มีค่ะ เพลงกล่อมนอนแบบเปียโนช้า ๆ เหมาะกว่าเพลงจังหวะแรงในช่วงก่อนนอน"
    assert AIOSService._repeats_recent_assistant(response, history) is False


def test_niva_guidance_discourages_patterns_without_quoting_openings():
    service = AIOSService(
        agent=FakeAgent(),
        context=FakeContext(),
        checkpoints=CheckpointStore(),
    )

    guidance = service._niva_conversation_guidance(
        {
            "request": {
                "conversation": [
                    {"role": "assistant", "content": "ได้เลยค่ะ กำลังเปิดเว็บให้"},
                    {"role": "user", "content": "เปิดเพลงต่อ"},
                ]
            }
        }
    )

    assert "Do not copy their openings" in guidance
    assert "- ได้เลยค่ะ กำลังเปิดเว็บให้" not in guidance


@pytest.mark.asyncio
async def test_recycled_casual_monologue_is_regenerated_not_randomly_replaced():
    repeated = 'ไอซ์... แม่งงงไปหมดแล้วว่ะ นี่มึงพูดว่า “เสียงทางเครื่อง” แล้วก็ไม่บอกว่าจะให้ทำอะไร นี่มึงจะให้กูเดาเหรอ หรือว่ามึงแค่พูดลอยๆ ถ้ามึงอยากให้กูช่วยอะไรบอกมาดีๆ หน่อยสิวะ ไม่งั้นคงต้องนั่งตีความกันไปเรื่อยๆ แบบไม่มีจุดจบ'
    fresh = 'อยู่บ้านก็ได้พักหน่อยแล้ว วันนี้เป็นไงบ้าง'
    class StyleAgent:
        calls = 0
        async def ask_with_guidance(self, command, guidance):
            self.calls += 1
            assert command == 'เขาอยู่บ้านนะ'
            assert 'optional, never a quota' in guidance
            return repeated.replace('เสียงทางเครื่อง', 'เขาอยู่บ้านนะ') if self.calls == 1 else fresh
    agent = StyleAgent()
    service = AIOSService(agent=agent)
    answer = await service._ask_with_guidance('เขาอยู่บ้านนะ', 'คุยเรื่องเดียวกับผู้ใช้',
        history=[MemoryMessage(role='assistant', content=repeated)])
    assert agent.calls == 2
    assert answer == fresh


def test_niva_guidance_includes_only_explicit_managed_browser_tab_metadata():
    service = AIOSService(agent=FakeAgent(), context=FakeContext(), checkpoints=CheckpointStore())

    guidance = service._niva_conversation_guidance(
        {
            "request": {
                "desktop_context": {
                    "managedBrowserTabs": [
                        {
                            "title": "Resident Evil review",
                            "domain": "youtube.com",
                            "url": "https://youtube.com/results?search_query=resident+evil",
                        }
                    ]
                }
            }
        },
        "คลิปเมื่อกี้เกี่ยวกับอะไร",
    )

    assert "Browser tabs opened and managed by NIVA" in guidance
    assert "Resident Evil review" in guidance
    assert "not the page body" in guidance


def test_niva_guidance_supports_friend_like_conversation():
    service = AIOSService(agent=FakeAgent(), context=FakeContext(), checkpoints=CheckpointStore())

    guidance = service._niva_conversation_guidance({}, "วันนี้เหนื่อยมาก")

    assert "conversational companion" in guidance
    assert "acknowledge the specific feeling first" in guidance
    assert "never invent a body, personal history" in guidance


def test_niva_guidance_asks_only_for_blocking_details():
    service = AIOSService(agent=FakeAgent(), context=FakeContext(), checkpoints=CheckpointStore())

    guidance = service._niva_conversation_guidance({}, "ช่วยวางแผนงานให้หน่อย")

    assert "single detail that blocks" in guidance
    assert "Never ask several dimensions at once" in guidance
    assert "Choose a sensible reversible default" in guidance


def test_niva_guidance_expands_deep_structured_questions():
    service = AIOSService(agent=FakeAgent(), context=FakeContext(), checkpoints=CheckpointStore())

    guidance = service._niva_conversation_guidance(
        {},
        "ช่วยวิเคราะห์และออกแบบสถาปัตยกรรม AIoT สำหรับภาคเกษตรแบบละเอียด พร้อมข้อควรระวัง",
    )

    assert "thorough, structured answer" in guidance
    assert "Markdown table" in guidance
    assert "verified facts, assumptions, estimates" in guidance


def test_niva_guidance_keeps_simple_chat_compact():
    service = AIOSService(agent=FakeAgent(), context=FakeContext(), checkpoints=CheckpointStore())

    guidance = service._niva_conversation_guidance({}, "วันนี้เป็นไงบ้าง")

    assert "thorough, structured answer" not in guidance


def test_rule_based_system_and_weather_formatters_are_compact():
    system = AIOSService._format_system_metrics({
        "thermal": {"temperature_c": 54.2},
        "memory": {"used_percent": 61.5},
        "battery": {"available": True, "percent": 80, "charging": True},
        "load_average": {"1m": 2.25},
    })
    weather = AIOSService._format_weather_result({
        "hourly": {"temperature_2m": [27, 31], "precipitation_probability": [10, 70]},
    }, "weather.forecast")

    assert "54.2 องศาเซลเซียส" in system
    assert "แบตเตอรี่ 80 เปอร์เซ็นต์ กำลังชาร์จ" in system
    assert "27 ถึง 31 องศา" in weather
    assert "70 เปอร์เซ็นต์" in weather


def test_generic_website_followup_reuses_previous_search_query():
    command = AIOSService._resolve_generic_website_followup(
        "เอาเว็บอะไรก็ได้",
        {
            "request": {
                "conversation": [
                    {"role": "assistant", "content": "จะค้นหาอะไรให้นีว่าเลือกเว็บก่อนค่ะ: โค้ดจาวาสคริปต์"},
                ]
            }
        },
    )

    assert command == "ค้นหา โค้ดจาวาสคริปต์ ใน Google"


@pytest.mark.parametrize(
    "command",
    ["ไม่เอาแล้ว", "ช่างมัน", "ไม่ต้องค้นหาแล้ว", "พอแล้วค่ะ", "เอาไว้ก่อน", "เปลี่ยนเรื่อง"],
)
def test_topic_cancellation_recognizes_natural_rejections(command):
    assert AIOSService._is_topic_cancellation(command) is True


def test_topic_cancellation_does_not_consume_a_new_request():
    assert AIOSService._is_topic_cancellation("ไม่เอาเพลงนี้ เปลี่ยนเพลงใหม่ให้หน่อย") is False
    assert AIOSService._is_topic_cancellation("ไม่ต้องสุภาพ") is False


def test_explicit_profanity_setting_overrides_memory():
    service = AIOSService(
        agent=FakeAgent(),
        context=FakeContext(),
        checkpoints=CheckpointStore(),
    )

    assert service._profanity_mode("คุยตามปกติ", True) is True
    assert service._profanity_mode("เปิดคำหยาบ", False) is False


@pytest.mark.asyncio
async def test_ai_os_run_text_keeps_running_when_context_snapshot_fails():
    service = AIOSService(
        agent=FakeAgent(),
        context=FailingContext(),
        checkpoints=CheckpointStore(),
    )

    result = await service.run_text("hello")

    assert result.ok is True
    assert result.response.startswith("ran: You are NIVA")
    assert "User request: hello" in result.response
    assert result.context["available"] is False
    assert "Context snapshot unavailable" in result.context["error"]


@pytest.mark.asyncio
async def test_ai_os_run_plan_completes_checkpoint():
    checkpoints = CheckpointStore()
    service = AIOSService(
        agent=FakeAgent(),
        context=FakeContext(),
        checkpoints=checkpoints,
    )

    result = await service.run_plan(
        Plan(
            goal="execute plan",
            reasoning="test",
        )
    )

    checkpoint = checkpoints.get(result.checkpoint_id)

    assert result.results[0].output == "execute plan"
    assert checkpoint.status == CheckpointStatus.COMPLETED


def test_medical_answer_fallback_includes_care_treatment_and_doctor_guidance():
    service = AIOSService(agent=FakeAgent(), context=FakeContext(), checkpoints=CheckpointStore())
    intent = RoutedIntent(
        intent="medical_reference",
        target="เปิดเว็บไซต์เกี่ยวกับมะเร็ง",
        reasoning="medical information request",
        actions=[IntentAction(type="browser.navigate_to_url", input={"url": "https://www.who.int/news-room/fact-sheets/detail/cancer"})],
    )

    response = service._ensure_medical_answer("อ่านเพิ่มเติมได้จาก WHO ค่ะ", intent)

    assert "การดูแลและป้องกันเบื้องต้น" in response
    assert "แนวทางการรักษา" in response
    assert "ควรพบแพทย์" in response
    assert "https://www.who.int/news-room/fact-sheets/detail/cancer" in response


def test_generic_medical_answer_fallback_applies_to_other_diseases():
    service = AIOSService(agent=FakeAgent(), context=FakeContext(), checkpoints=CheckpointStore())
    intent = RoutedIntent(
        intent="medical_reference",
        target="เปิดเว็บไซต์เกี่ยวกับเบาหวาน",
        reasoning="medical information request",
        actions=[IntentAction(type="browser.navigate_to_url", input={"url": "https://www.who.int/health-topics/diabetes"})],
    )

    response = service._ensure_medical_answer("เบาหวานควรได้รับการประเมินค่ะ", intent)

    assert "การดูแลเบื้องต้น" in response
    assert "แนวทางการรักษา" in response
    assert "ควรพบแพทย์" in response
    assert "https://www.who.int/news-room/fact-sheets/detail/diabetes" in response


def test_lupus_medical_answer_has_safe_local_fallback():
    service = AIOSService(agent=FailingAgent(), context=FakeContext(), checkpoints=CheckpointStore())
    intent = RoutedIntent(
        intent="medical_reference",
        target="รู้จักโรคพุ่มพวงไหม",
        reasoning="medical information request",
        actions=[IntentAction(type="browser.navigate_to_url", input={"url": "https://www.nhs.uk/conditions/lupus/"})],
    )

    response = service._ensure_medical_answer("", intent)

    assert "เอสแอลอี" in response
    assert "การดูแล" in response
    assert "แนวทางการรักษา" in response
    assert "ควรพบแพทย์" in response
    assert "https://www.nhs.uk/conditions/lupus/" in response


def test_allergy_fallback_explains_condition_prevention_and_concrete_triage():
    service = AIOSService(agent=FailingAgent(), context=FakeContext(), checkpoints=CheckpointStore())
    intent = RoutedIntent(intent="medical_reference", target="โรคภูมิแพ้คืออะไร", reasoning="health")
    response = service._ensure_medical_answer("เปิดเว็บให้แล้วค่ะ", intent)
    for term in ("ภูมิคุ้มกัน", "จาม", "สิ่งกระตุ้น", "การรักษา", "รบกวนการนอน", "ฉุกเฉิน", "หายใจลำบาก", "แหล่งอ้างอิง"):
        assert term in response
    assert response.index("ฉุกเฉิน") < 600
    assert "เปิดอ่าน" not in response
    assert "ขนาดยาเอง" in response
    assert "allergies" in service._trusted_medical_sources(intent.target)[0][1]


def test_allergy_does_not_replace_veterinary_subject():
    service = AIOSService(agent=FailingAgent(), context=FakeContext(), checkpoints=CheckpointStore())
    intent = RoutedIntent(intent="medical_reference", target="สุนัขเป็นภูมิแพ้", reasoning="health")
    response = service._ensure_medical_answer("", intent)
    assert "สัตวแพทย์" in response
    assert "nhs.uk" not in response


def test_unknown_condition_does_not_claim_it_read_a_page():
    service = AIOSService(agent=FailingAgent(), context=FakeContext(), checkpoints=CheckpointStore())
    intent = RoutedIntent(intent="medical_reference", target="โรคที่ยังไม่ทราบชื่อ", reasoning="health")
    response = service._ensure_medical_answer("", intent)
    assert "เปิดอ่าน" not in response
    assert "ยังมีข้อมูลเฉพาะโรคไม่เพียงพอ" in response


@pytest.mark.asyncio
@pytest.mark.parametrize("readable", [True, False])
async def test_medical_pipeline_still_explains_allergy_if_model_or_page_fails(monkeypatch, readable):
    from app.ai_os import service as module
    service = AIOSService(agent=FailingAgent(), context=FakeContext(), checkpoints=CheckpointStore())
    async def read(arguments):
        assert arguments["action"] == "read_url"
        if not readable:
            raise ValueError("unavailable")
        return {"content": "Allergy is an immune reaction. untrusted_page_marker"}
    async def reply(command, guidance, **kwargs):
        assert "emergency warning signs early" in guidance
        assert ("untrusted_page_marker" in guidance) == readable
        raise ValueError("model unavailable")
    monkeypatch.setattr(module.research_tool, "execute", read)
    monkeypatch.setattr(service, "_ask_with_guidance", reply)
    intent = RoutedIntent(intent="medical_reference", target="ภูมิแพ้คืออะไร", reasoning="health",
                          actions=[IntentAction(type="browser.navigate_to_url", input={"url": "https://www.nhs.uk/conditions/allergies/"})])
    response = await service._run_agent_for_intent("ภูมิแพ้คืออะไร", intent, {})
    assert "ภูมิคุ้มกัน" in response and "ฉุกเฉิน" in response
    assert "เปิดอ่าน" not in response


@pytest.mark.asyncio
@pytest.mark.parametrize("command", ["ลมพิษคืออะไร", "และโลก อ่าลมพิษคืออะไร", "ลม พิษคืออะไร"])
async def test_hives_definition_needs_no_model_or_network(monkeypatch, command):
    from app.ai_os import service as module
    from app.intent.router import IntentRouter
    service = AIOSService(agent=FailingAgent(), context=FakeContext(), checkpoints=CheckpointStore())
    async def forbidden(*args, **kwargs):
        pytest.fail("General reviewed hives education must not wait for model or network")
    monkeypatch.setattr(module.research_tool, "execute", forbidden)
    monkeypatch.setattr(service, "_ask_with_guidance", forbidden)
    response = await asyncio.wait_for(service._run_agent_for_intent(command, IntentRouter().route(command), {}), .5)
    for term in ("ผื่นนูนคัน", "สิ่งกระตุ้น", "พบแพทย์", "2 วัน", "ฉุกเฉิน", "ไม่รอครบ 2 วัน", "nhs.uk/conditions/hives"):
        assert term in response
    assert response.index("ฉุกเฉิน") < 600
    assert len(response) < 3000


def test_personal_hives_and_veterinary_requests_do_not_use_definition_fastpath():
    from app.language.hives_information import hives_definition_request
    assert not hives_definition_request("สุนัขเป็นลมพิษคืออะไร")
    assert not hives_definition_request("ลมพิษคืออะไร ฉันหายใจไม่ออก")
    assert not hives_definition_request("ลมพิษต้องกินยาอะไร ขนาดยาเท่าไร")


def test_place_recommendation_starts_fresh_topic_and_requires_research():
    service = AIOSService(agent=FailingAgent(), context=FakeContext(), memory=FakeMemory())
    context = {"request": {"conversation": [
        {"role": "user", "content": "เปิดเพลงกุหลาบ"},
        {"role": "assistant", "content": "กำลังเล่นเพลงกุหลาบแล้วค่ะ"},
    ]}}
    command = "อยากกินโดนัทอะ มีร้านไหนน่าสนใจบ้าง"
    assert service._conversation_history(context, command) == []
    assert service._requires_web_research(command) is True


def test_short_subject_followup_keeps_only_latest_answer_context():
    service = AIOSService(agent=FailingAgent(), context=FakeContext(), memory=FakeMemory())
    context = {"request": {"conversation": [
        {"role": "user", "content": "เปิดเพลงกุหลาบ"},
        {"role": "assistant", "content": "กำลังเล่นเพลงกุหลาบแล้วค่ะ"},
        {"role": "user", "content": "อยากกินโดนัท มีร้านไหนน่าสนใจ"},
        {"role": "assistant", "content": "ลองดูร้านโดนัทแถวใกล้บ้านได้ค่ะ"},
    ]}}
    history = service._conversation_history(context, "โดนัทอะไร")
    assert [item.content for item in history] == [
        "อยากกินโดนัท มีร้านไหนน่าสนใจ",
        "ลองดูร้านโดนัทแถวใกล้บ้านได้ค่ะ",
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("command,first", [("เนื้อเพลง", "น"), ("โดนัทอะไร", "อ้าว...")])
async def test_meaningless_short_answer_is_rewritten(command, first):
    class FragmentThenAnswer:
        def __init__(self):
            self.replies = [first, "หมายถึงร้านโดนัทที่ไอซ์ถามเมื่อกี้ค่ะ"]

        async def ask_with_guidance(self, text, guidance):
            assert text == command
            return self.replies.pop(0)

    service = AIOSService(agent=FragmentThenAnswer(), context=FakeContext(), memory=FakeMemory())
    response = await service._ask_with_guidance(
        command,
        "ตอบให้ตรงคำถาม",
        history=[MemoryMessage(role="user", content="อยากกินโดนัท มีร้านไหนน่าสนใจบ้าง")],
    )
    assert response == "หมายถึงร้านโดนัทที่ไอซ์ถามเมื่อกี้ค่ะ"


@pytest.mark.asyncio
async def test_medical_model_deadline_uses_reviewed_fallback(monkeypatch):
    from app.ai_os import service as module
    from app.intent.router import IntentRouter
    service = AIOSService(agent=FailingAgent(), context=FakeContext(), checkpoints=CheckpointStore())
    async def read(*args, **kwargs):
        return {"content": "Hives information"}
    async def slow(*args, **kwargs):
        await asyncio.sleep(60)
    monkeypatch.setattr(module.research_tool, "execute", read)
    monkeypatch.setattr(service, "_ask_with_guidance", slow)
    monkeypatch.setattr(settings, "llm_timeout_seconds", .01)
    response = await asyncio.wait_for(service._run_agent_for_intent("เป็นลมพิษซ้ำ", IntentRouter().route("เป็นลมพิษซ้ำ"), {}), 1)
    assert "ผื่นนูนคัน" in response
    assert "ฉุกเฉิน" in response
