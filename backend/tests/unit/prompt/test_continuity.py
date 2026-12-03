import pytest
from app.memory.models import MemoryMessage
from app.prompt.continuity import is_answer_followup, is_topic_followup, is_conversational_followup, is_contextual_comparison_followup, conversational_focus, followup_query
from app.prompt.builder import prompt_builder
from app.context.context import AIContext
from app.context.models import DesktopState, BrowserState, VSCodeState, TerminalState
from app.ai_os.service import AIOSService
from app.intent.models import RoutedIntent


@pytest.mark.parametrize("text", ["แยกหัวข้อมาได้มั้ย", "ช่วยแยกหัวข้อให้หน่อยครับ", "สรุปสั้นลง", "ทำเป็นตาราง", "อธิบายเพิ่ม", "ยกตัวอย่างเพิ่ม", "ต่อเลย", "put it into a table"])
def test_recognizes_edits_to_the_previous_answer(text):
    assert is_answer_followup(text)


@pytest.mark.parametrize("text", ["สรุปข่าววันนี้", "LLM คืออะไร", "อธิบายอาการปวดหัว", "เปิดเพลง Lost Stars", "เปลี่ยนเรื่อง", "สรุปโปรเจกต์ ai-os"])
def test_new_explicit_topics_do_not_become_answer_edits(text):
    assert not is_answer_followup(text)


@pytest.mark.parametrize("text", ["อยากกินเลย์", "เลย์อร่อยมั้ย", "อันนั้นล่ะ", "เอาแบบหวาน", "จริงเหรอ"])
def test_short_everyday_replies_continue_the_latest_exchange(text):
    turns = [MemoryMessage(role="user", content="อยากกินขนมช่วยคิดหน่อย"),
             MemoryMessage(role="assistant", content="ถ้าอยากกินทันที ลองมันฝรั่งทอดหรือช็อกโกแลตได้")]
    assert is_conversational_followup(text, turns)
    assert conversational_focus(turns) == turns


@pytest.mark.parametrize("text", ["เปิด YouTube", "ซื้อเลย์ให้หน่อย", "ค้นหาร้านขนม", "เลย์อร่อยมั้ย"])
def test_short_followup_never_turns_actions_into_chat(text):
    turns = [MemoryMessage(role="user", content="อยากกินขนม"), MemoryMessage(role="assistant", content="ลองเลย์ไหม")]
    expected = text == "เลย์อร่อยมั้ย"
    assert is_conversational_followup(text, turns) is expected


def test_comparison_followup_recovers_recent_alternatives_instead_of_starting_health_topic():
    turns = [
        {"role": "user", "content": "ช่วยคิดหน่อยระหว่างเลย์กับเค้กเอาอะไรดี"},
        {"role": "assistant", "content": "หิวตอนนี้เลือกเลย์ ถ้าอยากของหวานเลือกเค้ก"},
    ]
    assert is_contextual_comparison_followup("แล้วอันไหนมีผลดีต่อสุขภาพมากกว่า", turns)


@pytest.mark.parametrize("text", ["ยาตัวไหนรักษาโรคนี้ดีกว่า", "อันไหนทำให้อาการปวดหัวน้อยกว่า"])
def test_comparison_followup_does_not_override_real_medical_question(text):
    turns = [
        {"role": "user", "content": "ระหว่างยาตัวนี้กับอีกตัวเอาอะไรดี"},
        {"role": "assistant", "content": "ต้องดูข้อบ่งใช้ก่อน"},
    ]
    assert not is_contextual_comparison_followup(text, turns)


def test_question_echo_detector_handles_reordered_thai_words():
    assert AIOSService._is_question_echo("เลย์อร่อยมั้ย", "อร่อยไหม เลย์")
    assert not AIOSService._is_question_echo("เลย์อร่อยมั้ย", "อร่อย ถ้าชอบขนมเค็มกรอบ แต่กินพอดีนะ")


@pytest.mark.asyncio
async def test_short_brand_followup_keeps_context_and_repairs_question_echo(monkeypatch):
    from app.agent.service import agent_service
    replies = iter(["อร่อยไหม เลย์", "อร่อย ถ้าชอบรสเค็มกรอบ แต่กินพอดีนะ"])
    calls = []

    async def ask(command, guidance, **kwargs):
        calls.append((guidance, kwargs.get("history") or []))
        return next(replies)

    monkeypatch.setattr(agent_service, "ask_with_guidance", ask)
    conversation = [
        {"role": "user", "content": "อยากกินขนมช่วยคิดหน่อย"},
        {"role": "assistant", "content": "ลองมันฝรั่งทอดหรือช็อกโกแลตได้"},
        {"role": "user", "content": "อยากกินเลย์"},
        {"role": "assistant", "content": "ถ้าอยากกินของเค็มกรอบ เลย์ก็เข้าท่า"},
    ]
    service = AIOSService()
    history = service._conversation_history({"request": {"conversation": conversation}}, "เลย์อร่อยมั้ย")
    result = await service._ask_with_guidance("เลย์อร่อยมั้ย", "ตอบตามบทสนทนา", history)
    assert result == "อร่อย ถ้าชอบรสเค็มกรอบ แต่กินพอดีนะ"
    assert len(calls) == 2
    assert any("อยากกินเลย์" in item.content for item in calls[0][1])
    assert "สะท้อนคำถาม" in calls[1][0]


def history():
    return [MemoryMessage(role="user", content="เปิดเพลง illSlick"),
            MemoryMessage(role="assistant", content="เปิดเพลง illSlick แล้ว"),
            MemoryMessage(role="user", content="LLM คืออะไร"),
            MemoryMessage(role="assistant", content="LLM เป็นโมเดลภาษา เรียนรู้จากข้อความจำนวนมาก และอาจตอบผิดได้")]


def test_prompt_uses_real_dialogue_roles_and_focuses_latest_answer():
    context = AIContext(desktop=DesktopState(), browser=BrowserState(), vscode=VSCodeState(), terminal=TerminalState(), memory=[])
    messages = prompt_builder.build(context, history(), "", "แยกหัวข้อมาได้มั้ย")
    assert not any("illSlick" in item["content"] for item in messages)
    assert {"role": "assistant", "content": history()[-1].content} in messages
    assert {"role": "user", "content": "LLM คืออะไร"} in messages
    assert not any(item["role"] == "system" and "Assistant:" in item["content"] for item in messages)
    assert any("immediately preceding" in item["content"] for item in messages if item["role"] == "system")


def test_backend_history_keeps_latest_answer_longer_than_1500_characters():
    source = "\n".join(f"หัวข้อ{index}อธิบายรายละเอียดการทำงานของโมเดลภาษา" for index in range(70)) + "ข้อจำกัดสำคัญ"
    context = {"request": {"conversation": [{"role": "user", "content": "LLM คืออะไร"}, {"role": "assistant", "content": source}]}}
    result = AIOSService._conversation_history(context, "แยกหัวข้อมาได้มั้ย")
    assert result[-1].content == source


def test_requested_reformat_is_not_removed_as_repetitive_banter():
    source = "LLM เป็นโมเดลภาษา เรียนรู้จากข้อความจำนวนมาก และอาจตอบผิดได้"
    result = AIOSService._normalize_conversation_style("- " + source, {"request": {"conversation": [{"role": "assistant", "content": source}]}}, "แยกหัวข้อมาได้มั้ย")
    assert source in result


@pytest.mark.asyncio
async def test_followup_reaches_agent_with_latest_source_not_old_music(monkeypatch):
    from app.agent.service import agent_service
    received = []
    source = history()[-1].content

    async def ask(command, guidance, **kwargs):
        received.append((guidance, kwargs))
        return "- " + source

    monkeypatch.setattr(agent_service, "ask_with_guidance", ask)
    service = AIOSService()
    context = {"request": {"conversation": [{"role": item.role, "content": item.content} for item in history()]}}
    result = await service._run_agent_for_intent("แยกหัวข้อมาได้มั้ย", RoutedIntent(intent="question", confidence=1, reasoning="test"), context)
    assert source in result
    assert len(received) == 1
    assert [item.content for item in received[0][1]["history"]] == [history()[-2].content, source]
    assert "illSlick" not in received[0][0]


def test_repetitive_latest_source_does_not_fall_back_to_an_older_topic():
    turns = history()
    turns[-1] = MemoryMessage(role="assistant", content="LLM explanation " * 20)
    result = AIOSService._conversation_history({"request": {"conversation": [{"role": item.role, "content": item.content} for item in turns]}}, "แยกหัวข้อ")
    assert result[-1].content == turns[-1].content.strip()
    assert all("illSlick" not in item.content for item in result)


def stock_history():
    return [*history(), MemoryMessage(role="user", content="ดูหุ้น soun ให้หน่อย"),
            MemoryMessage(role="assistant", content="SOUN คือ SoundHound AI ราคาจากข้อมูลเก่า 4.71 USD ไม่ใช่ราคาสด")]


def test_outlook_followup_keeps_stock_symbol_and_drops_old_llm_topic():
    command = "มีแนวโน้มจะไปทิศทางไหน"
    assert is_topic_followup(command)
    assert is_topic_followup("มีแนวโน้มจะ ไปทิศทางไหน")
    assert is_topic_followup("มี แนวโน้ม จะ ไป ทิศทาง ไหน")
    turns = stock_history()
    context = {"request": {"conversation": [{"role": item.role, "content": item.content} for item in turns]}}
    focused = AIOSService._conversation_history(context, command)
    query = followup_query(command, focused)
    assert "soun" in query.lower()
    assert "LLM" not in query
    assert "4.71" not in query
    prompt = prompt_builder.build(AIContext(DesktopState(), BrowserState(), VSCodeState(), TerminalState(), []), focused, "", command)
    assert "soun" in prompt[-1]["content"].lower()
    assert any("never current market evidence" in item["content"] for item in prompt)


def test_chained_short_followups_keep_original_subject_but_explicit_new_subject_resets_it():
    turns = stock_history() + [MemoryMessage(role="user", content="มีแนวโน้มจะไปทิศทางไหน"),
                              MemoryMessage(role="assistant", content="SOUN มีความไม่แน่นอน ต้องตรวจงบล่าสุด")]
    assert "soun" in followup_query("แล้วมีความเสี่ยงอะไรบ้าง", turns).lower()
    turns += [MemoryMessage(role="user", content="หุ้น AAPL เป็นยังไง"), MemoryMessage(role="assistant", content="AAPL เป็นหุ้น Apple")]
    query = followup_query("มีแนวโน้มจะไปทิศทางไหน", turns)
    assert "AAPL" in query and "soun" not in query.lower()
    assert followup_query("แนวโน้มเป็นยังไง", []) is None
    assert not is_topic_followup("แนวโน้มราคาทองวันนี้เป็นยังไง")


@pytest.mark.asyncio
async def test_outlook_followup_research_uses_resolved_subject(monkeypatch):
    from app.agent.service import agent_service
    service = AIOSService()
    queries = []

    async def research(query):
        queries.append(query)
        return "Current evidence unavailable; do not invent a price or trend.", []

    async def ask(command, guidance, **kwargs):
        assert "soun" in kwargs["history"][0].content.lower()
        return "SOUN ยังระบุแนวโน้มจากข้อมูลปัจจุบันไม่ได้ ต้องตรวจงบและราคาล่าสุดก่อนค่ะ"

    monkeypatch.setattr(service, "_question_research_context", research)
    monkeypatch.setattr(agent_service, "ask_with_guidance", ask)
    context = {"request": {"conversation": [{"role": item.role, "content": item.content} for item in stock_history()]}}
    result = await service._run_agent_for_intent("มีแนวโน้มจะไปทิศทางไหน", RoutedIntent(intent="question", confidence=1, reasoning="test"), context)
    assert "SOUN" in result
    assert len(queries) == 1 and "soun" in queries[0].lower()


@pytest.mark.asyncio
async def test_generic_no_context_answer_is_repaired_with_subject_preserved(monkeypatch):
    from app.agent.service import agent_service
    calls = []

    async def ask(command, guidance, **kwargs):
        calls.append(kwargs)
        if len(calls) == 1:
            return "ไม่มีข้อมูลหรือเหตุการณ์ใหม่ๆ ที่เกิดขึ้นในบทสนทนานี้"
        return "SOUN ยังขาดราคาปัจจุบันและกราฟที่ระบุเวลา จึงยังยืนยันแนวโน้มไม่ได้ค่ะ"

    monkeypatch.setattr(agent_service, "ask_with_guidance", ask)
    source = stock_history()[-2:]
    result = await AIOSService()._ask_with_guidance("มีแนวโน้มจะ ไปทิศทางไหน", "Answer the SOUN outlook, not an unrelated subject", source)
    assert "SOUN" in result
    assert len(calls) == 2
    assert all(call["history"] == source for call in calls)
