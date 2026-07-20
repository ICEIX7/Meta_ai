import re
from urllib.parse import quote_plus

from app.intent.models import IntentAction
from app.intent.models import RoutedIntent


class IntentRouter:
    _open_prefix = re.compile(
        r"^(ช่วย|รบกวน|please\s+)?(เปิด|เข้า|ไป|ไปที่|open|go to|navigate to|launch)\s+",
        re.IGNORECASE,
    )
    _embedded_open = re.compile(
        r"(เปิด|เข้า|ไปที่|open|go to|navigate to)\s+(.+?)(?:\s*(ให้ได้ไหม|ได้ไหม|ให้หน่อย|หน่อย|ที|ด้วย|ครับ|ค่ะ|คับ|จ้า))?$",
        re.IGNORECASE,
    )
    _analyze_terms = {
        "วิเคราะห์",
        "สรุป",
        "อ่าน",
        "inspect",
        "analyze",
        "summarize",
        "summary",
        "extract",
    }
    _remember_terms = {
        "จำไว้",
        "remember",
        "save memory",
        "บันทึกไว้",
    }
    _desktop_verbs = {
        "เปิดแอป",
        "เปิดโปรแกรม",
        "ปิดแอป",
        "ปิดโปรแกรม",
        "launch app",
        "open app",
        "close app",
        "quit app",
    }
    _desktop_apps = {
        "safari": "Safari",
        "chrome": "Google Chrome",
        "googlechrome": "Google Chrome",
        "google chrome": "Google Chrome",
        "terminal": "Terminal",
        "vscode": "Visual Studio Code",
        "vs code": "Visual Studio Code",
        "visual studio code": "Visual Studio Code",
        "finder": "Finder",
        "notes": "Notes",
        "line": "LINE",
        "discord": "Discord",
    }
    _vision_terms = {
        "วิเคราะห์รูป",
        "วิเคราะห์ภาพ",
        "อ่านรูป",
        "อ่านภาพ",
        "ป้ายทะเบียน",
        "รูปที่แนบ",
        "ไฟล์ที่แนบ",
        "image",
        "vision",
        "attached file",
        "attachment",
    }
    _known_sites = {
        "yt": "https://www.youtube.com",
        "youtube": "https://www.youtube.com",
        "youtube.com": "https://www.youtube.com",
        "www.youtube.com": "https://www.youtube.com",
        "ยูทูป": "https://www.youtube.com",
        "ยูทูป.com": "https://www.youtube.com",
        "ยูทูปมิวสิค": "https://music.youtube.com",
        "youtube music": "https://music.youtube.com",
        "youtubemusic": "https://music.youtube.com",
        "spotify": "https://open.spotify.com",
        "สปอติฟาย": "https://open.spotify.com",
        "apple music": "https://music.apple.com",
        "applemusic": "https://music.apple.com",
        "soundcloud": "https://soundcloud.com",
        "google": "https://www.google.com",
        "กูเกิล": "https://www.google.com",
        "gmail": "https://mail.google.com",
        "mail": "https://mail.google.com",
        "facebook": "https://www.facebook.com",
        "fb": "https://www.facebook.com",
        "เฟส": "https://www.facebook.com",
        "เฟสบุ๊ค": "https://www.facebook.com",
        "เฟซบุ๊ก": "https://www.facebook.com",
        "discord": "https://discord.com/app",
        "chatgpt": "https://chatgpt.com",
        "claude": "https://claude.ai",
        "github": "https://github.com",
        "notion": "https://www.notion.so",
        "maps": "https://maps.google.com",
        "google maps": "https://maps.google.com",
    }

    def route(
        self,
        command: str,
        context: dict | None = None,
        source: str = "text",
    ) -> RoutedIntent:
        text = command.strip()
        context = context or {}

        if not text:
            return RoutedIntent(
                intent="unknown",
                confidence=0.0,
                reasoning="Empty command.",
            )

        remember = self._route_remember(text)
        if remember:
            return remember

        analysis = self._route_browser_analysis(text, context)
        if analysis:
            return analysis

        vision = self._route_vision(text, context)
        if vision:
            return vision

        desktop = self._route_desktop(text)
        if desktop:
            return desktop

        music = self._route_music(text)
        if music:
            return music

        navigation = self._route_navigation(text)
        if navigation:
            return navigation

        if source.startswith("voice"):
            return RoutedIntent(
                intent="voice_command",
                confidence=0.62,
                reasoning="Voice transcript requires normal agent reasoning.",
                should_use_llm=True,
            )

        return RoutedIntent(
            intent="question",
            confidence=0.52,
            reasoning="No deterministic command intent matched; route to the conversational agent.",
            should_use_llm=True,
        )

    def _route_remember(
        self,
        text: str,
    ) -> RoutedIntent | None:
        lowered = text.lower()
        if not any(term in lowered for term in self._remember_terms):
            return None

        content = text
        for term in self._remember_terms:
            content = re.sub(re.escape(term), "", content, flags=re.IGNORECASE).strip(" :：-")

        return RoutedIntent(
            intent="remember",
            confidence=0.84,
            target=content or text,
            reasoning="User explicitly asked NIVA to remember information.",
            actions=[
                IntentAction(
                    type="memory.remember",
                    input={
                        "content": content or text,
                        "tags": ["user_preference", "explicit"],
                    },
                )
            ],
            should_use_llm=False,
            memory_tags=["user_preference", "explicit"],
        )

    def _route_browser_analysis(
        self,
        text: str,
        context: dict,
    ) -> RoutedIntent | None:
        lowered = text.lower()
        has_analysis_term = any(term in lowered for term in self._analyze_terms)
        has_browser_context = bool(context.get("url") or context.get("title") or context.get("pageText"))

        if not has_analysis_term or not has_browser_context:
            return None

        return RoutedIntent(
            intent="browser_analyze",
            confidence=0.82,
            target=str(context.get("url") or context.get("title") or "active page"),
            reasoning="User asked to analyze/summarize active browser context.",
            actions=[
                IntentAction(
                    type="browser.analyze_context",
                    input={
                        "context": context,
                        "question": text,
                    },
                )
            ],
            should_use_llm=True,
        )

    def _route_vision(
        self,
        text: str,
        context: dict,
    ) -> RoutedIntent | None:
        lowered = text.lower()
        has_vision_term = any(term in lowered for term in self._vision_terms)
        attachments = context.get("attachments") or context.get("files") or []
        has_image_context = bool(
            context.get("image")
            or context.get("imageMetadata")
            or context.get("vision")
            or attachments
        )

        if not has_vision_term and not has_image_context:
            return None

        return RoutedIntent(
            intent="vision_command",
            confidence=0.78 if has_image_context else 0.62,
            target="attached image or file",
            reasoning="User asked about an attached image/file or visual content.",
            actions=[
                IntentAction(
                    type="vision.analyze_attachment",
                    input={
                        "context": context,
                        "question": text,
                    },
                )
            ],
            should_use_llm=True,
        )

    def _route_desktop(
        self,
        text: str,
    ) -> RoutedIntent | None:
        lowered = text.lower().strip()
        if not any(verb in lowered for verb in self._desktop_verbs):
            return None

        action = "close_app" if self._is_close_desktop_command(lowered) else "open_app"
        target = lowered
        for verb in self._desktop_verbs:
            target = target.replace(verb, "").strip()
        target = self._cleanup_target(target)
        app = self._desktop_apps.get(target.replace(" ", ""), self._desktop_apps.get(target, target.title()))

        return RoutedIntent(
            intent="desktop_app",
            confidence=0.78,
            target=app,
            reasoning="User asked to open or close a desktop application.",
            actions=[
                IntentAction(
                    type=f"desktop.{action}",
                    input={
                        "app": app,
                    },
                    requires_approval=True,
                )
            ],
            should_use_llm=False,
        )

    def _route_music(
        self,
        text: str,
    ) -> RoutedIntent | None:
        lowered = text.lower()
        if not re.search(r"(เปิด|เล่น|ฟัง|หา|search|play|open)", lowered):
            return None

        if not re.search(r"(เพลง|music|song|track|artist|ศิลปิน)", lowered):
            return None

        platform = self._music_platform(lowered)
        query = self._music_query(text)
        url = self._music_url(platform, query)
        platform_label = {
            "youtube": "YouTube",
            "youtube_music": "YouTube Music",
            "spotify": "Spotify",
            "apple_music": "Apple Music",
            "soundcloud": "SoundCloud",
        }[platform]

        return RoutedIntent(
            intent="open_url",
            confidence=0.86,
            target=url,
            reasoning=f"User asked to play/search music; route to {platform_label} search.",
            actions=[
                IntentAction(
                    type="browser.navigate_to_url",
                    input={
                        "url": url,
                        "platform": platform,
                        "query": query,
                        "autoPlayFirst": platform == "youtube" and bool(re.search(r"(เปิด|เล่น|play)", lowered)),
                    },
                    requires_approval=False,
                )
            ],
            should_use_llm=False,
        )

    def _route_navigation(
        self,
        text: str,
    ) -> RoutedIntent | None:
        match = self._open_prefix.match(text)
        if match:
            target = self._cleanup_target(text[match.end():])
        else:
            embedded = self._embedded_open.search(text)
            target = self._cleanup_target(embedded.group(2)) if embedded else ""
            if not target:
                target = self._known_site_from_sentence(text)

        if not target:
            return None

        url = self._normalize_url(target)

        return RoutedIntent(
            intent="open_url",
            confidence=0.9 if target.lower().replace(" ", "") in self._known_sites else 0.72,
            target=url,
            reasoning="User asked to open or navigate to a website.",
            actions=[
                IntentAction(
                    type="browser.navigate_to_url",
                    input={
                        "url": url,
                    },
                    requires_approval=False,
                )
            ],
            should_use_llm=False,
        )

    def _known_site_from_sentence(
        self,
        text: str,
    ) -> str:
        lowered = text.lower()
        if not re.search(r"(เปิด|เข้า|ไปที่|open|go|navigate)", lowered):
            return ""

        compact = lowered.replace(" ", "")
        for alias in sorted(self._known_sites, key=len, reverse=True):
            if alias.replace(" ", "") in compact:
                return alias

        return ""

    def _music_platform(
        self,
        lowered: str,
    ) -> str:
        compact = lowered.replace(" ", "")
        if "youtubemusic" in compact or "ยูทูปมิวสิค" in compact:
            return "youtube_music"
        if "spotify" in compact or "สปอติฟาย" in compact:
            return "spotify"
        if "applemusic" in compact or "apple music" in lowered:
            return "apple_music"
        if "soundcloud" in compact:
            return "soundcloud"
        return "youtube"

    def _music_query(
        self,
        text: str,
    ) -> str:
        query = text.strip()
        query = re.sub(r"^(ช่วย|รบกวน|please|เอาจี้|นิวา|niva)\s*", "", query, flags=re.IGNORECASE)
        query = re.sub(r"เปิด\s*เพลง\s*(ของ|ขอ)?\s*", "", query, flags=re.IGNORECASE)
        query = re.sub(r"(เล่น|ฟัง)\s*เพลง\s*(ของ|ขอ)?\s*", "", query, flags=re.IGNORECASE)
        query = re.sub(r"(เอา\s*สัก\s*เพลง|สัก\s*เพลง|อะไรก็ได้เลย|อะไรก็ได้)\s*", " ", query, flags=re.IGNORECASE)
        query = re.sub(r"(เปิด|เล่น|ฟัง|หา|search|play|open)\s*", "", query, flags=re.IGNORECASE)
        query = re.sub(r"(เพลง|music|song|track|artist|ศิลปิน)\s*", "", query, flags=re.IGNORECASE)
        query = re.sub(r"(ให้หน่อย|หน่อย|ด้วย|ครับ|ค่ะ|คับ|จ้า|please|เอา\s*สัก|สัก)\s*", " ", query, flags=re.IGNORECASE)
        query = re.sub(r"\b(on|in|บน|ใน)\s*(youtube music|youtubemusic|youtube|yt|spotify|apple music|applemusic|soundcloud)\b", "", query, flags=re.IGNORECASE)
        query = re.sub(r"(บน|ใน)\s*(ยูทูปมิวสิค|ยูทูป|สปอติฟาย)", "", query, flags=re.IGNORECASE)
        query = re.sub(r"^\s*(ขอ|ของ|หา|search for)\s*", "", query, flags=re.IGNORECASE)
        query = query.strip(" :：-")
        return query or "music"

    def _music_url(
        self,
        platform: str,
        query: str,
    ) -> str:
        encoded = quote_plus(query)
        if platform == "youtube_music":
            return f"https://music.youtube.com/search?q={encoded}"
        if platform == "spotify":
            return f"https://open.spotify.com/search/{encoded}"
        if platform == "apple_music":
            return f"https://music.apple.com/search?term={encoded}"
        if platform == "soundcloud":
            return f"https://soundcloud.com/search?q={encoded}"
        return f"https://www.youtube.com/results?search_query={encoded}"

    def _is_close_desktop_command(
        self,
        lowered: str,
    ) -> bool:
        return (
            lowered.startswith("ปิด")
            or lowered.startswith("close app")
            or lowered.startswith("quit app")
            or lowered.startswith("close ")
            or lowered.startswith("quit ")
        )

    def _normalize_url(
        self,
        target: str,
    ) -> str:
        if re.match(r"^https?://", target, re.IGNORECASE):
            return target

        compact = target.lower().replace(" ", "")
        spaced = target.lower().strip()

        if compact in self._known_sites:
            return self._known_sites[compact]

        if spaced in self._known_sites:
            return self._known_sites[spaced]

        if "youtube" in compact or "ยูทูป" in compact:
            return "https://www.youtube.com"

        if "facebook" in compact or compact in {"fb", "เฟส", "เฟสบุ๊ค", "เฟซบุ๊ก"}:
            return "https://www.facebook.com"

        if re.match(r"^[a-z0-9.-]+\.[a-z]{2,}([/?#].*)?$", target, re.IGNORECASE):
            return f"https://{target}"

        return f"https://www.google.com/search?q={quote_plus(target)}"

    def _cleanup_target(
        self,
        value: str,
    ) -> str:
        return re.sub(
            r"\s*(หน่อย|ให้หน่อย|ด้วย|ครับ|ค่ะ|คับ|จ้า|please)$",
            "",
            value.strip(),
            flags=re.IGNORECASE,
        ).strip(" :：-")
