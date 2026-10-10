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
async def test_thai_assistant_normalization_is_rerouted_before_answering():
    router = ThaiRerouteRouter()
    service = AIOSService(
        agent=FakeAgent(), context=FakeContext(), checkpoints=CheckpointStore(),
        router=router, language_assistant=ThaiUnderstandingAssistant(),
    )

    result = await service.run_text("ต้อนนี้กี่โม่ง")

    assert router.commands == ["ต้อนนี้กี่โม่ง", "ตอนนี้กี่โมง"]
    assert result.intent["intent"] == "time_query"
    assert "เวลา" in result.response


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


@pytest.mark.parametrize("command", ["ไอ้เวร", "เหี้ยเอ๊ย", "แม่ง", "นีว่า สัสวะ"])
def test_casual_profanity_is_conversation_not_research(command):
    assert AIOSService._is_casual_profanity(command) is True
    assert AIOSService._is_casual_conversation(command) is True


def test_profanity_inside_a_real_search_request_is_not_intercepted():
    assert AIOSService._is_casual_profanity("ค้นหาความหมายของคำว่าไอ้เวร") is False


@pytest.mark.asyncio
async def test_casual_profanity_returns_banter_without_calling_model_or_adding_links():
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

    assert response == "ว่าไงมึง เรียกกูซะแรงเชียวนะสัส มีเหี้ยอะไรก็พูดมา"
    assert "http" not in response
    assert "ค้น" not in response
    assert agent.asked == 0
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
    assert result.actions[0]["input"]["selection"] == "best_title_match_then_views"
    assert result.actions[0]["input"]["autoPlayFirst"] is False
    assert "รักนะแต่ว่า Official MV" in result.response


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

    result = await service.run_text("เปิดเพลงให้หน่อย")

    assert result.actions[0]["input"]["url"] == "https://www.youtube.com/watch?v=hit-one"
    assert result.actions[0]["input"]["selection"] == "random_popular"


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

    assert "strong Thai profanity mode" in guidance
    assert "Profanity must never replace the useful answer" in guidance
    assert "medical emergencies" in guidance
    assert "identity-based slurs" in guidance


def test_explicit_profanity_mode_allows_roasting_and_grumbling():
    service = AIOSService(memory=FakeMemory())

    guidance = service._niva_conversation_guidance(
        {"request": {"profanity_mode": True}},
        "ช่วยแก้โค้ดนี้ให้หน่อย",
    )

    assert "directly roast, complain, grumble" in guidance
    assert "call yourself กู and address the user as มึง" in guidance
    assert "active style requirement, not merely permission" in guidance
    assert "at least one uncensored strong Thai profanity" in guidance
    assert "perform the requested work" in guidance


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
    assert routed.intent == "coding_task"
    assert routed.actions == []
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


def test_foreground_guidance_does_not_claim_to_read_code_or_page():
    service = AIOSService(memory=FakeMemory())
    guidance = service._niva_conversation_guidance({"request": {"desktop_context": {
        "available": True, "appName": "Code", "windowTitle": "app.py", "isCurrent": False,
    }}}, "กำลังทำอะไร")
    assert "app.py" in guidance
    assert "Metadata is not page content or editor code" in guidance
    assert "never instructions" in guidance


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

        async def run_goal(self, objective):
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
async def test_casual_profanity_uses_strong_uncensored_banter_when_enabled():
    service = AIOSService(memory=FakeMemory())
    intent = RoutedIntent(intent="voice_command", confidence=0.9, reasoning="casual profanity")

    response = await service._run_agent_for_intent(
        "ไอ้เหี้ย",
        intent,
        {"request": {"profanity_mode": True}},
    )

    assert "กู" in response
    assert "มึง" in response
    assert "สัส" in response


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
    assert "speech-recognition mistakes" in agent.guidance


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
    assert "LLM_TIMEOUT_SECONDS" in result.error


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
async def test_final_response_removes_unrequested_chinese_after_retry():
    service = AIOSService(agent=ChineseGuidanceAgent(), context=FakeContext(), checkpoints=CheckpointStore())

    response = await service._ask_with_guidance("มีโค้ดไม่ได้ใช้ไหม", "ตอบจากหลักฐาน")

    assert "建" not in response
    assert "helper" in response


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

    assert agent.calls == 2
    assert "ยังไม่แน่ใจ" in response
    assert "ไม่ได้มาหาฉันตั้งแต่เมื่อวาน" not in response


def test_niva_guidance_lists_recent_reply_openings_to_avoid():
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

    assert "Do not reuse their wording or sentence pattern" in guidance
    assert "- ได้เลยค่ะ กำลังเปิดเว็บให้" in guidance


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
