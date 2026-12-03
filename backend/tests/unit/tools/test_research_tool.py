import pytest

from app.tools.research.tool import ResearchTool


class FakeSearchResponse:
    text = """
    <a class="result__a" href="https://example.com/article">Example result</a>
    <a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fwww.who.int%2Fhealth-topics">WHO &amp; Health</a>
    <a class="result__a" href="https://university.edu/research">University research</a>
    """

    def raise_for_status(self):
        return None


class FakeSearchClient:
    def __init__(self, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return None

    async def get(self, *args, **kwargs):
        return FakeSearchResponse()


class FakeYouTubeResponse:
    text = r'''{"videoRenderer":{"videoId":"abc123DEF45","title":{"runs":[{"text":"รักนะแต่ว่า Official MV"}]}}}'''

    def raise_for_status(self):
        return None


class FakeYouTubeClient(FakeSearchClient):
    async def get(self, *args, **kwargs):
        return FakeYouTubeResponse()


def test_research_tool_rejects_local_urls():
    tool = ResearchTool()
    with pytest.raises(ValueError, match="Local URLs"):
        tool._safe_public_url("http://127.0.0.1/private")


def test_youtube_title_ranking_prefers_exact_song_over_unrelated_popular_video():
    tool = ResearchTool()

    exact = tool._youtube_title_score("รักนะแต่ว่า official music video", "รักนะแต่ว่า (LOVE YOU, BUT...) Official MV")
    unrelated = tool._youtube_title_score("รักนะแต่ว่า official music video", "คู่คอง Official MV")

    assert exact > unrelated


def test_youtube_title_ranking_prefers_official_original_over_cover():
    tool = ResearchTool()

    original = tool._youtube_title_score("ขี้แง", "PROXIE - ขี้แง Official MV")
    cover = tool._youtube_title_score("ขี้แง", "มิกซ์ - SAUCE BKK - ขี้แง COVER VERSION")

    assert original > cover


def test_youtube_music_query_removes_command_and_search_noise():
    tool = ResearchTool()

    assert tool._clean_youtube_music_query("นีว่าเปิดเพลง รักนะแต่ว่า official music video") == "รักนะแต่ว่า"
    assert tool._clean_youtube_music_query("ในว่าเปิดเพลงลอสตาให้หน่อย") == "Lost Stars"


@pytest.mark.parametrize("title,matches", [
    ("Adam Levine - Lost Stars (from Begin Again)", True),
    ("Lost Stars Official MV", True),
    ("ไหนว่าเด็กใต้ไม่ใช่สเปค - Official MV", False),
    ("Lost Starship", False),
])
def test_named_song_requires_title_match_not_just_search_rank(title, matches):
    assert ResearchTool.youtube_title_matches("Lost Stars", title) is matches


@pytest.mark.asyncio
async def test_youtube_search_has_safe_fallback_without_key(monkeypatch):
    monkeypatch.setattr("app.tools.research.tool.settings.youtube_api_key", "")
    monkeypatch.setattr("app.tools.research.tool.httpx.AsyncClient", FakeYouTubeClient)
    result = await ResearchTool().execute({"action": "youtube_search", "query": "python beginner"})
    assert result["verified"] is False
    assert result["search_url"].startswith("https://www.youtube.com/results?")
    assert result["videos"][0]["url"] == "https://www.youtube.com/watch?v=abc123DEF45"


@pytest.mark.asyncio
async def test_web_search_prefers_authoritative_sources(monkeypatch):
    monkeypatch.setattr("app.tools.research.tool.httpx.AsyncClient", FakeSearchClient)

    result = await ResearchTool().execute({"action": "search_web", "query": "health", "limit": 2})

    assert [item["host"] for item in result["results"]] == ["www.who.int", "university.edu"]
    assert result["results"][0]["title"] == "WHO & Health"
