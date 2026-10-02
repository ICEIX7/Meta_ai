from app.memory.service import MemoryService


def test_memory_service():

    service = MemoryService()

    service.clear()

    service.add_user("Hello")

    service.add_assistant("Hi")

    history = service.history()

    assert len(history) == 2

    assert history[0].role == "user"

    assert history[1].role == "assistant"


def test_memory_service_long_term_memory():

    service = MemoryService()

    service.clear_long_term()

    memory = service.remember(
        "Project is AI-OS",
        tags=[
            "project",
        ],
    )

    assert memory.id == 1

    assert service.search("ai-os") == [
        memory,
    ]

    assert service.long_term() == [
        memory,
    ]

    service.clear_long_term()


def test_memory_service_ranks_relevant_memory(monkeypatch):
    from app.memory import service as service_module
    from app.memory.repository import MemoryRepository

    repository = MemoryRepository()
    monkeypatch.setattr(service_module, "memory_repository", repository)
    service = MemoryService()
    preferred = service.remember(
        "ใช้ Typhoon เป็นโมเดลหลัก",
        tags=["preference"],
        metadata={"memory_type": "preference"},
    )
    service.remember("เปิดเพลงใน YouTube", tags=["music"])

    assert service.relevant("Typhoon โมเดล") == [preferred]


def test_memory_service_can_correct_and_forget_one_memory(monkeypatch):
    from app.memory import service as service_module
    from app.memory.repository import MemoryRepository

    repository = MemoryRepository()
    monkeypatch.setattr(service_module, "memory_repository", repository)
    service = MemoryService()
    memory = service.remember("เพลงโปรดคือเพลงเก่า", tags=["music"])

    corrected = service.update_long_term(memory.id, "เพลงโปรดคือเพลงใหม่", ["music", "corrected"])

    assert corrected is not None
    assert corrected.content == "เพลงโปรดคือเพลงใหม่"
    assert corrected.tags == ["music", "corrected"]
    assert service.delete_long_term(memory.id) is True
    assert service.long_term() == []
    assert service.delete_long_term(memory.id) is False
