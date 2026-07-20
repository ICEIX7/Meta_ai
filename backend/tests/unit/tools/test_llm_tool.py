import pytest

from app.tools.llm.tool import LLMTool


class FakeLLMService:

    def __init__(self):
        self.messages = []

    async def chat(
        self,
        messages,
        format=None,
    ):
        self.messages.append(messages)
        return "LLM result"


@pytest.mark.asyncio
async def test_llm_tool_chat_from_prompt():
    service = FakeLLMService()
    tool = LLMTool(service)

    result = await tool.execute(
        {
            "action": "chat",
            "prompt": "Hello",
        }
    )

    assert result == "LLM result"
    assert service.messages[0] == [
        {
            "role": "user",
            "content": "Hello",
        }
    ]


@pytest.mark.asyncio
async def test_llm_tool_summary_uses_text():
    service = FakeLLMService()
    tool = LLMTool(service)

    result = await tool.execute(
        {
            "action": "summary",
            "text": "Long text",
        }
    )

    assert result == "LLM result"
    assert service.messages[0][1]["content"] == "Long text"


@pytest.mark.asyncio
async def test_llm_tool_transform_requires_instruction():
    service = FakeLLMService()
    tool = LLMTool(service)

    with pytest.raises(ValueError):
        await tool.execute(
            {
                "action": "transform",
                "text": "hello",
            }
        )


@pytest.mark.asyncio
async def test_llm_tool_rejects_unknown_action():
    service = FakeLLMService()
    tool = LLMTool(service)

    with pytest.raises(ValueError):
        await tool.execute(
            {
                "action": "unknown",
            }
        )
