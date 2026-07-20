import pytest

from app.streaming.service import StreamingService


@pytest.mark.asyncio
async def test_streaming_service_streams_words():
    chunks = [
        chunk
        async for chunk in StreamingService().stream_text("hello world")
    ]

    assert chunks == [
        "hello ",
        "world",
    ]
