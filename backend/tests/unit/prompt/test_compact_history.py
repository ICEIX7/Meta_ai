from app.memory.models import MemoryMessage
from app.prompt.compact_history import compact_history


def test_short_dialogue_is_unchanged():
    history = [MemoryMessage(role='user',content='hello') for _ in range(24)]
    assert compact_history(history,'ต่อเลย') is history


def test_long_context_keeps_latest_turns_and_relevant_owner_constraints():
    history = [MemoryMessage(role='user',content='เป้าหมายคือ smart farm ต้องทำงานออฟไลน์')]
    history += [MemoryMessage(role='assistant',content='unrelated text '*200) for _ in range(18)]
    history += [MemoryMessage(role='user',content='smart farm ล่าสุด '+str(i)+'x'*2000) for i in range(4)]
    selected = compact_history(history,'smart farm ทำต่อยังไง')
    assert sum(len(item.content) for item in selected) <= 9000
    assert selected[0].content == history[0].content
    assert selected[-1].content.startswith('smart farm ล่าสุด 3')
    assert all(any(item.role==source.role and item.content in source.content for source in history) for item in selected)
    assert compact_history([], 'smart farm') == []
