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
