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


def test_typed_memory_helpers_and_temporary_expiry(monkeypatch):
    from app.memory import service as service_module
    from app.memory.repository import MemoryRepository

    repository = MemoryRepository()
    monkeypatch.setattr(service_module, "memory_repository", repository)
    service = MemoryService()

    profile = service.remember_profile("ผู้ใช้ชื่อไอซ์")
    temporary = service.remember_temporary("กำลังคุยเรื่องฝน", ttl_minutes=-1)

    assert profile.memory_type == "profile"
    assert temporary.memory_type == "temporary"
    assert temporary.metadata["expires_at"]
    assert temporary not in service.relevant("ฝนจะตกไหม")


def test_memory_topic_gate_blocks_unrelated_battery_episode(monkeypatch):
    from app.memory import service as service_module
    from app.memory.repository import MemoryRepository

    repository = MemoryRepository()
    monkeypatch.setattr(service_module, "memory_repository", repository)
    service = MemoryService()
    battery = service.remember_episode(
        "แบตเต็มแล้ว ให้ดึงสายชาร์จออก",
        topic="battery",
    )
    relationship = service.remember_episode(
        "คุยเรื่องแฟนของไอซ์",
        topic="relationship",
    )

    result = service.relevant("แฟนไอซ์สวยไหม")

    assert relationship in result
    assert battery not in result


def test_memory_deduplicates_same_type_and_content(monkeypatch):
    from app.memory import service as service_module
    from app.memory.repository import MemoryRepository

    repository = MemoryRepository()
    monkeypatch.setattr(service_module, "memory_repository", repository)
    service = MemoryService()

    first = service.remember_preference("ชอบคำตอบสั้น")
    second = service.remember_preference("ชอบคำตอบสั้น")

    assert first.id == second.id
    assert len(service.long_term()) == 1
