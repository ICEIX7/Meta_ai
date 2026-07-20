from app.memory.models import MemoryMessage
from app.memory.repository import MemoryRepository


def test_memory_repository():

    repo = MemoryRepository()

    repo.add(
        MemoryMessage(
            role="user",
            content="Hello",
        )
    )

    history = repo.history()

    assert len(history) == 1

    assert history[0].content == "Hello"

    repo.clear()

    assert len(repo.history()) == 0


def test_memory_repository_long_term_memory():

    repo = MemoryRepository()

    memory = repo.remember(
        "User prefers concise answers",
        tags=[
            "preference",
        ],
        metadata={
            "source": "test",
        },
    )

    assert memory.id == 1

    assert repo.long_term()[0].content == "User prefers concise answers"

    assert repo.search("concise") == [
        memory,
    ]

    assert repo.search("preference") == [
        memory,
    ]

    repo.clear_long_term()

    assert repo.long_term() == []


def test_memory_repository_can_persist_long_term_memory(tmp_path):

    db_path = tmp_path / "memory.sqlite3"
    repo = MemoryRepository(
        db_path=db_path,
        persistent=True,
    )

    memory = repo.remember(
        "User wants NIVA to prefer direct browser actions",
        tags=[
            "preference",
        ],
    )

    reloaded = MemoryRepository(
        db_path=db_path,
        persistent=True,
    )

    assert reloaded.long_term() == [
        memory,
    ]
