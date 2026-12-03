from datetime import UTC, datetime
from html import unescape
from html.parser import HTMLParser
from ipaddress import ip_address
import json
import re
from socket import getaddrinfo
from urllib.parse import parse_qs, quote_plus, unquote, urlparse

import httpx

from app.config.settings import settings
from app.llm.service import llm_service
from app.tools.base import Tool
from app.voice.music_spelling import music_title_spelling


class _ReadableHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "svg"}:
            self.skip_depth += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "svg"} and self.skip_depth:
            self.skip_depth -= 1

    def handle_data(self, data):
        if not self.skip_depth and data.strip():
            self.parts.append(data.strip())

    def text(self) -> str:
        return " ".join(" ".join(self.parts).split())


class ResearchTool(Tool):
    name = "research"
    capability = "web_research"
    description = "Read public pages and find popular YouTube videos"
    schema = {"type": "object", "required": ["action"], "properties": {
        "action": {"enum": ["read_url", "summarize_url", "youtube_search", "search_web"]},
        "query": {"type": "string", "maxLength": 2000},
        "url": {"type": "string", "maxLength": 4000},
        "limit": {"type": "integer", "minimum": 1, "maximum": 8},
    }}

    async def execute(self, arguments: dict):
        action = arguments.get("action")
        if action == "read_url":
            return await self._read_url(arguments)
        if action == "summarize_url":
            page = await self._read_url(arguments)
            summary = await llm_service.chat([
                {"role": "system", "content": "Summarize this public web page accurately. Preserve important names, dates, numbers, and caveats. Reply in the user's language."},
                {"role": "user", "content": page["content"]},
            ])
            return {**page, "summary": summary}
        if action == "youtube_search":
            return await self._youtube_search(arguments)
        if action == "search_web":
            return await self._search_web(arguments)
        raise ValueError(f"Unknown research action: {action}")

    async def _search_web(self, arguments: dict) -> dict:
        query = str(arguments.get("query") or "").strip()
        if not query:
            raise ValueError("Missing required argument: query")
        limit = min(max(int(arguments.get("limit", 5)), 1), 8)
        async with httpx.AsyncClient(follow_redirects=True, timeout=15) as client:
            response = await client.get(
                "https://html.duckduckgo.com/html/",
                params={"q": query},
                headers={"User-Agent": "Mozilla/5.0 NIVA Research"},
            )
            response.raise_for_status()
        matches = re.findall(
            r'class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
            response.text,
            flags=re.IGNORECASE | re.DOTALL,
        )
        results = []
        query_terms = [term for term in re.findall(r"[a-z0-9\u0E00-\u0E7F]+", query.lower()) if len(term) > 1]
        for position, (raw_url, raw_title) in enumerate(matches):
            raw_url = unescape(raw_url)
            url = unquote(parse_qs(urlparse(raw_url).query).get("uddg", [raw_url])[0])
            if not url.startswith(("http://", "https://")):
                continue
            title = unescape(re.sub(r"<[^>]+>", "", raw_title)).strip()
            host = (urlparse(url).hostname or "").lower()
            authority = 3 if host.endswith((".gov", ".go.th", ".edu", ".ac.th")) or host in {"who.int", "www.who.int"} else 2 if host.endswith((".org", ".nhs.uk")) else 1
            title_lower = title.lower()
            host_matches = sum(term in host for term in query_terms)
            title_matches = sum(term in title_lower for term in query_terms)
            results.append({
                "title": title,
                "url": url,
                "host": host,
                "authority": authority,
                "name_score": host_matches * 3 + title_matches,
                "position": position,
            })
            if len(results) >= 20:
                break
        results.sort(
            key=lambda item: (item["name_score"], item["authority"], -item["position"]),
            reverse=True,
        )
        return {"query": query, "results": results[:limit]}

    async def _read_url(self, arguments: dict) -> dict:
        url = self._safe_public_url(arguments.get("url"))
        async with httpx.AsyncClient(follow_redirects=True, timeout=15) as client:
            response = await client.get(url, headers={"User-Agent": "NIVA/0.1 public-page-reader"})
            response.raise_for_status()
        content_type = response.headers.get("content-type", "")
        if "text/html" not in content_type and "text/plain" not in content_type:
            raise ValueError(f"Unsupported page content type: {content_type or 'unknown'}")
        parser = _ReadableHTML()
        parser.feed(response.text)
        content = parser.text()[: settings.web_read_max_chars]
        return {
            "url": str(response.url),
            "content": content,
            "characters": len(content),
            "provenance": {
                "retrieved_at": datetime.now(UTC).isoformat(),
                "status_code": response.status_code,
                "content_type": content_type,
                "final_host": urlparse(str(response.url)).hostname,
                "source_type": "public_web_page",
            },
        }

    async def _youtube_search(self, arguments: dict) -> dict:
        raw_query = str(arguments.get("query") or "").strip()
        query = self._clean_youtube_music_query(raw_query)
        if not query:
            raise ValueError("Missing required argument: query")
        search_url = f"https://www.youtube.com/results?search_query={quote_plus(query)}"
        if not settings.youtube_api_key:
            videos = []
            try:
                async with httpx.AsyncClient(follow_redirects=True, timeout=12) as client:
                    response = await client.get(
                        search_url,
                        headers={
                            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/140 Safari/537.36",
                            "Accept-Language": "th-TH,th;q=0.9,en;q=0.8",
                        },
                    )
                    response.raise_for_status()
                seen: set[str] = set()
                matches = re.findall(
                    r'"videoRenderer":\{"videoId":"([A-Za-z0-9_-]{11})".{0,3000}?"title":\{"runs":\[\{"text":"((?:\\.|[^"\\])*)"',
                    response.text,
                    flags=re.DOTALL,
                )
                for video_id, raw_title in matches:
                    if video_id in seen:
                        continue
                    seen.add(video_id)
                    try:
                        title = json.loads(f'"{raw_title}"')
                    except json.JSONDecodeError:
                        title = raw_title
                    videos.append({
                        "id": video_id,
                        "title": unescape(title),
                        "channel": "",
                        "views": 0,
                        "likes": 0,
                        "url": f"https://www.youtube.com/watch?v={video_id}",
                    })
                    if len(videos) >= min(int(arguments.get("limit", 5)), 10):
                        break
                videos.sort(
                    key=lambda video: self._youtube_title_score(query, video["title"]),
                    reverse=True,
                )
            except Exception:
                videos = []
            return {
                "query": query,
                "verified": False,
                "search_url": search_url,
                "videos": videos,
                "message": "Public YouTube results resolved directly; set YOUTUBE_API_KEY to verify ranking by view count.",
            }
        params = {
            "part": "snippet",
            "type": "video",
            "order": "relevance",
            "maxResults": min(int(arguments.get("limit", 5)), 10),
            "q": query,
            "videoCategoryId": "10",
            "safeSearch": "moderate",
            "regionCode": "TH",
            "relevanceLanguage": "th",
            "key": settings.youtube_api_key,
        }
        async with httpx.AsyncClient(timeout=15) as client:
            search = await client.get("https://www.googleapis.com/youtube/v3/search", params=params)
            search.raise_for_status()
            items = search.json().get("items", [])
            ids = [item.get("id", {}).get("videoId") for item in items if item.get("id", {}).get("videoId")]
            stats = await client.get("https://www.googleapis.com/youtube/v3/videos", params={"part": "statistics,contentDetails", "id": ",".join(ids), "key": settings.youtube_api_key})
            stats.raise_for_status()
        stats_by_id = {item["id"]: item for item in stats.json().get("items", [])}
        videos = []
        for item in items:
            video_id = item.get("id", {}).get("videoId")
            if not video_id:
                continue
            video_stats = stats_by_id.get(video_id, {}).get("statistics", {})
            videos.append({"id": video_id, "title": item.get("snippet", {}).get("title", ""), "channel": item.get("snippet", {}).get("channelTitle", ""), "views": int(video_stats.get("viewCount", 0)), "likes": int(video_stats.get("likeCount", 0)), "url": f"https://www.youtube.com/watch?v={video_id}"})
        videos.sort(
            key=lambda video: (
                self._youtube_title_score(query, video["title"]),
                video["views"],
            ),
            reverse=True,
        )
        return {"query": query, "verified": True, "search_url": search_url, "videos": videos}

    @staticmethod
    def _clean_youtube_music_query(query: str) -> str:
        cleaned = re.sub(
            r"\b(?:official\s+music\s+video|official\s+video|official\s+mv|music\s+video|mv)\b",
            " ",
            query,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(r"^(?:(?:นีว่า|นี่ว่า|นี้ว่า|นิวา|ในว่า|niva)\s*)?(?:ช่วย\s*)?(?:เปิด|เล่น|ค้นหา)\s*(?:เพลง|มิวสิกวิดีโอ)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*(?:ให้หน่อย|หน่อย|ครับ|ค่ะ)[.!?]*$", "", cleaned)
        return music_title_spelling(" ".join(cleaned.split()).strip() or query.strip())

    @staticmethod
    def youtube_title_matches(query: str, title: str) -> bool:
        query = ResearchTool._clean_youtube_music_query(query)
        terms = re.findall(r"[a-z0-9]+|[\u0E00-\u0E7F]+", query.casefold())
        title_tokens = re.findall(r"[a-z0-9]+|[\u0E00-\u0E7F]+", title.casefold())
        return bool(terms) and all(
            term in title_tokens if re.fullmatch(r"[a-z0-9]+", term) else any(term in token for token in title_tokens)
            for term in terms)

    @staticmethod
    def _youtube_title_score(query: str, title: str) -> tuple[int, int, int, int, int]:
        ignored = {"official", "music", "video", "mv", "เพลง", "เพลงฮิตไทย", "popular", "songs", "hits"}
        clean_query = re.sub(r"[^a-z0-9\u0E00-\u0E7F]+", " ", query.lower()).strip()
        clean_title = re.sub(r"[^a-z0-9\u0E00-\u0E7F]+", " ", title.lower()).strip()
        terms = [term for term in clean_query.split() if term not in ignored and len(term) > 1]
        phrase = " ".join(terms)
        phrase_match = int(bool(phrase and phrase in clean_title))
        token_matches = sum(term in clean_title for term in terms)
        official = int(bool(re.search(r"\bofficial\b|\bmv\b|official music video|มิวสิกวิดีโอ", clean_title, re.IGNORECASE)))
        unwanted = int(bool(re.search(
            r"\bcover\b|karaoke|คาราโอเกะ|reaction|รีแอ็ก|เนื้อเพลง|lyrics?|sped\s*up|slowed|remix|แสดงสด|live\s*(?:session|cover)",
            clean_title,
            re.IGNORECASE,
        )))
        starts_with_title = int(bool(phrase and clean_title.startswith(phrase)))
        return phrase_match, -unwanted, official, starts_with_title, token_matches

    def _safe_public_url(self, value) -> str:
        raw = str(value or "").strip()
        parsed = urlparse(raw)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("A public http(s) URL is required")
        if parsed.hostname in {"localhost", "127.0.0.1", "::1"}:
            raise ValueError("Local URLs are not allowed")
        for info in getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80)):
            address = ip_address(info[4][0])
            if address.is_private or address.is_loopback or address.is_link_local or address.is_reserved:
                raise ValueError("Private network URLs are not allowed")
        return raw
