from app.memory.models import MemoryMessage
from app.memory.policy import MemoryPolicy


def test_memory_policy_recent():

    policy = MemoryPolicy()

    messages = [
        MemoryMessage(
            role="user",
            content=str(i),
        )
        for i in range(20)
    ]

    recent = policy.recent(
        messages,
        limit=5,
    )

    assert len(recent) == 5

    assert recent[0].content == "15"

    assert recent[-1].content == "19"
