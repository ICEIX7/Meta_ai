import re
from urllib.parse import quote_plus

from app.intent.models import IntentAction
from app.intent.models import RoutedIntent
from app.intent.music_request import strip_music_wake_prefix
from app.intent.health_subject import health_subject, veterinary_url
from app.intent.understanding import request_contract, leisure_idea_request, everyday_choice_request, casual_reaction_request
from app.language.thai_assistant import current_music_recommendation
from app.desktop import app_catalog
from app.rules.engine import Rule, RuleEngine
from app.rules.learner import rule_learner
from app.voice.music_spelling import music_artist_spelling, music_title_spelling
from app.prompt.continuity import is_contextual_comparison_followup


def _spoken_percentage(text: str) -> int | None:
    numeric = re.search(r"(100|\d{1,2})\s*(?:%|เปอร์เซ็นต์|เปอร์เซ็น|percent)", text, re.IGNORECASE)
    if numeric:
        return max(0, min(100, int(numeric.group(1))))

    thai_units = {"ศูนย์": 0, "หนึ่ง": 1, "เอ็ด": 1, "สอง": 2, "ยี่": 2, "สาม": 3, "สี่": 4, "ห้า": 5, "หก": 6, "เจ็ด": 7, "แปด": 8, "เก้า": 9}
    thai = re.search(r"(หนึ่งร้อย|ร้อย|(?:สิบ|ยี่สิบ|สามสิบ|สี่สิบ|ห้าสิบ)(?:เอ็ด|หนึ่ง|สอง|สาม|สี่|ห้า|หก|เจ็ด|แปด|เก้า)?|ศูนย์|หนึ่ง|สอง|สาม|สี่|ห้า|หก|เจ็ด|แปด|เก้า)\s*(?:เปอร์เซ็นต์|เปอร์เซ็น)", text)
    if thai:
        word = thai.group(1).replace(" ", "")
        if word in {"หนึ่งร้อย", "ร้อย"}:
            return 100
        if word in thai_units:
            return thai_units[word]
        tens_match = re.match(r"^(สิบ|ยี่สิบ|สามสิบ|สี่สิบ|ห้าสิบ)(.*)$", word)
        if tens_match:
            tens_word, unit_word = tens_match.groups()
            tens = 10 if tens_word == "สิบ" else thai_units[tens_word.removesuffix("สิบ")] * 10
            return tens + (thai_units.get(unit_word, 0) if unit_word else 0)

    english_units = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19}
    english_tens = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
    english = re.search(r"(one hundred|(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[- ](?:one|two|three|four|five|six|seven|eight|nine))?|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen)\s*percent", text, re.IGNORECASE)
    if not english:
        return None
    words = english.group(1).lower().replace("-", " ").split()
    if words == ["one", "hundred"]:
        return 100
    if words[0] in english_units:
        return english_units[words[0]]
    return english_tens[words[0]] + (english_units.get(words[1], 0) if len(words) > 1 else 0)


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
        "สอนนีว่าว่า",
        "สอนนิวาว่า",
        "เรียนรู้ไว้ว่",
        "remember",
        "learn that",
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
        "วีเอสโค้ด": "Visual Studio Code",
        "วิชวลสตูดิโอโค้ด": "Visual Studio Code",
        "finder": "Finder",
        "notes": "Notes",
        "line": "LINE",
        "discord": "Discord",
        "firefox": "Firefox",
        "ไฟร์ฟอกซ์": "Firefox",
        "arc": "Arc",
        "อาร์ค": "Arc",
        "slack": "Slack",
        "สแลค": "Slack",
        "zoom": "zoom.us",
        "ซูม": "zoom.us",
        "spotify": "Spotify",
        "สปอติฟาย": "Spotify",
        "notion": "Notion",
        "โนชั่น": "Notion",
        "postman": "Postman",
        "โพสต์แมน": "Postman",
        "docker": "Docker",
        "ด็อกเกอร์": "Docker",
        "github desktop": "GitHub Desktop",
        "กิตฮับเดสก์ท็อป": "GitHub Desktop",
        "excel": "Microsoft Excel",
        "microsoft excel": "Microsoft Excel",
        "exel": "Microsoft Excel",
        "เอ็กเซล": "Microsoft Excel",
        "word": "Microsoft Word",
        "microsoft word": "Microsoft Word",
        "powerpoint": "Microsoft PowerPoint",
        "power point": "Microsoft PowerPoint",
        "system settings": "System Settings",
        "settings": "System Settings",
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
    _search_verbs = r"(?:ค้นหา|หา|เสิร์ช|search|look up|find)"
    _search_platforms = {
        "yt": "youtube",
        "youtube": "youtube",
        "ยูทูป": "youtube",
        "youtube music": "youtube_music",
        "youtubemusic": "youtube_music",
        "ยูทูปมิวสิค": "youtube_music",
        "google": "google",
        "กูเกิล": "google",
        "facebook": "facebook",
        "fb": "facebook",
        "เฟส": "facebook",
        "เฟสบุ๊ค": "facebook",
        "roblox": "roblox",
        "โรบล็อกซ์": "roblox",
        "spotify": "spotify",
        "สปอติฟาย": "spotify",
        "github": "github",
        "maps": "maps",
        "google map": "maps",
        "google maps": "maps",
        "แผนที่": "maps",
        "กูเกิลแมพ": "maps",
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
        "cloudflare": "https://dash.cloudflare.com",
        "cloudflare.com": "https://dash.cloudflare.com",
        "instagram": "https://www.instagram.com",
        "ig": "https://www.instagram.com",
        "reddit": "https://www.reddit.com",
        "roblox": "https://www.roblox.com",
        "roblox.com": "https://www.roblox.com",
        "โรบล็อก": "https://www.roblox.com",
        "โรบล็อกซ์": "https://www.roblox.com",
        "maps": "https://maps.google.com",
        "google maps": "https://maps.google.com",
    }
    _medical_terms = {
        "โรค",
        "อาการ",
        "ปวด",
        "ไข้",
        "ไอ",
        "ยา",
        "รักษา",
        "โรงพยาบาล",
        "คลินิก",
        "สุขภาพ",
        "ประจำเดือน",
        "เมนส์",
        "menstrual",
        "missed period",
        "late period",
        "มะเร็ง",
        "medical",
        "symptom",
        "disease",
        "doctor",
        "hospital",
        "clinic",
        "เบาหวาน",
        "ความดัน",
        "หัวใจ",
        "หลอดเลือดสมอง",
        "ไต",
        "ตับ",
        "ปอด",
        "ภูมิแพ้",
        "ไมเกรน",
        "หอบหืด",
        "ซึมเศร้า",
        "diabetes",
        "hypertension",
        "stroke",
        "asthma",
        "depression",
        "พุ่มพวง",
        "ลูปัส",
        "sle",
    }
    _spreadsheet_terms = {
        "excel",
        "exel",
        "เอ็กเซล",
        "spreadsheet",
        "xlsx",
        "xls",
        "csv",
        "google sheet",
        "sheets",
        "ตาราง",
    }
    _coding_terms = {
        "เขียนโค้ด", "แก้โค้ด", "ตรวจโค้ด", "เช็คโค้ด", "เช็กโค้ด", "ดูโค้ด",
        "แก้บั๊ก", "debug", "code", "coding", "program",
        "refactor", "test", "pytest", "typescript", "javascript", "python", "repository", "repo",
        "โปรเจกต์", "project", "autopilot", "execute mode", "โหมด execute",
    }

    def __init__(self):
        text_rule = lambda method: lambda text, context, source: method(text)
        context_rule = lambda method: lambda text, context, source: method(text, context)
        self.rules = RuleEngine[RoutedIntent]([
            Rule("asr_correction", 1200, text_rule(self._route_correction)),
            Rule("conversation_control", 1150, text_rule(self._route_conversation_control)),
            Rule("explicit_memory", 1100, text_rule(self._route_remember)),
            Rule("time_query", 1050, text_rule(self._route_time_query)),
            Rule("system_metrics", 1040, text_rule(self._route_system_query)),
            Rule("context_inventory", 1038, text_rule(self._route_inventory)),
            Rule("realtime_traffic", 1035, text_rule(self._route_traffic_query)),
            Rule("weather", 1030, text_rule(self._route_weather_query)),
            Rule("biometric_enrollment", 1000, text_rule(self._route_biometric_enroll)),
            Rule("browser_analysis", 950, context_rule(self._route_browser_analysis)),
            Rule("presentation_task", 940, text_rule(self._route_presentation)),
            Rule("media_discovery", 900, text_rule(self._route_media_discovery)),
            Rule("browser_control", 850, text_rule(self._route_browser_control)),
            Rule("vision", 800, context_rule(self._route_vision)),
            Rule("desktop_app", 750, text_rule(self._route_desktop)),
            Rule("coding", 700, context_rule(self._route_coding)),
            Rule("spreadsheet", 650, context_rule(self._route_spreadsheet)),
            Rule("music", 600, text_rule(self._route_music)),
            Rule("search", 550, context_rule(self._route_search)),
            Rule("medical_reference", 500, context_rule(self._route_medical_reference)),
            Rule("navigation", 450, text_rule(self._route_navigation)),
        ])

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

        # Natural/ASR variants of a destructive desktop command must be
        # recognized before the generic speech-act contract can mistake an
        # unfamiliar synonym (for example "เคลียร์") for a question.
        if self._is_close_all_desktop_command(text):
            close_all = self._route_desktop(text)
            if close_all:
                return close_all

        if everyday_choice_request(text):
            return RoutedIntent(
                intent="question", confidence=0.97, target=text, actions=[], should_use_llm=True,
                reasoning="User asked NIVA to compare alternatives, not execute an activity mentioned in them.",
            )
        if current_music_recommendation(text):
            return RoutedIntent(
                intent="question", confidence=0.96, target=text, actions=[], should_use_llm=True,
                reasoning="User requested a current music recommendation list; retrieve fresh evidence without starting playback.",
            )
        if leisure_idea_request(text) or casual_reaction_request(text):
            return RoutedIntent(intent='question',confidence=.95,actions=[],should_use_llm=True,
                reasoning='A leisure idea or social reaction is conversation, not authorization to execute tools.')
        request_context = context.get("request") if isinstance(context.get("request"), dict) else {}
        conversation = request_context.get("conversation") if isinstance(request_context.get("conversation"), list) else []
        if is_contextual_comparison_followup(text, conversation):
            return RoutedIntent(
                intent="question", confidence=0.94, target=text, actions=[], should_use_llm=True,
                reasoning="A short comparison continues alternatives explicitly established in recent conversation.",
            )
        contract = request_contract(text)
        if contract["mode_hint"] == "explain":
            medical = self._route_medical_reference(text, context) if contract['speech_act'] == 'question' else None
            if medical:
                return medical
            return RoutedIntent(intent="question", confidence=0.7, target=text, actions=[],
                                reasoning="Explicit explanatory question; mentioning a tool or topic does not authorize execution.",
                                should_use_llm=True)

        matched = self.rules.evaluate(text, context, source)
        if matched:
            return matched.value.model_copy(update={
                "matched_rule": matched.rule.name,
                "rule_priority": matched.rule.priority,
            })

        learned = rule_learner.match(text)
        if learned:
            return learned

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

    @staticmethod
    def _route_conversation_control(text: str) -> RoutedIntent | None:
        normalized = text.lower().strip()
        if not re.fullmatch(
            r"(?:นีว่า\s*)?(?:ยกเลิกเรื่องนี้|ล้างบริบท|ลืมหัวข้อนี้|เปลี่ยนเรื่อง|เริ่มหัวข้อใหม่|"
            r"cancel this topic|reset topic|new topic)(?:\s*(?:ค่ะ|ครับ|ที|หน่อย))?",
            normalized,
            re.IGNORECASE,
        ):
            return None
        return RoutedIntent(
            intent="conversation_control",
            confidence=0.99,
            target="current topic",
            reasoning="A deterministic conversation-reset rule matched.",
            actions=[IntentAction(type="conversation.reset_topic", input={})],
            should_use_llm=False,
        )

    @staticmethod
    def _route_system_query(text: str) -> RoutedIntent | None:
        normalized = text.lower().strip()
        asks_status = bool(re.search(r"(?:เช็ก|ตรวจ|ดู|บอก|เท่าไหร่|เป็นยังไง|status|check|how much)", normalized))
        system_term = bool(re.search(
            r"(?:อุณหภูมิ(?:เครื่อง|mac|แมค)|ความร้อน(?:เครื่อง|mac|แมค)|cpu|gpu|ram|แรม|"
            r"โหลดเครื่อง|สถานะเครื่อง|แบต(?:เตอรี่)?(?:เครื่อง)?|system metrics|machine temperature)",
            normalized,
            re.IGNORECASE,
        ))
        if not asks_status or not system_term:
            return None
        return RoutedIntent(
            intent="system_query",
            confidence=0.97,
            target="local system metrics",
            reasoning="A deterministic local system-metrics rule matched.",
            actions=[IntentAction(type="system.metrics", input={})],
            should_use_llm=False,
        )

    @staticmethod
    def _route_weather_query(text: str) -> RoutedIntent | None:
        normalized = text.lower().strip()
        if re.search(r"(?:โค้ด|code|coding|debug|pytest|typescript|javascript|python|api)", normalized, re.IGNORECASE):
            return None
        if not re.search(r"(?:อากาศ|ฝน|พายุ|weather|forecast|rain|storm)", normalized, re.IGNORECASE):
            return None
        if re.search(r"(?:เตือน|alert|พายุ|storm)", normalized, re.IGNORECASE):
            action = "alerts"
        elif re.search(r"(?:ตอนนี้|ขณะนี้|current|อุณหภูมิ)", normalized, re.IGNORECASE):
            action = "current"
        else:
            action = "forecast"
        return RoutedIntent(
            intent="weather_query",
            confidence=0.96,
            target="Bangkok weather",
            reasoning="A deterministic weather rule selected the appropriate weather tool action.",
            actions=[IntentAction(type=f"weather.{action}", input={"timezone": "Asia/Bangkok", "days": 2})],
            should_use_llm=False,
        )

    @staticmethod
    def _route_traffic_query(text: str) -> RoutedIntent | None:
        normalized = text.lower().strip()
        traffic_terms = r"(?:จราจร|รถติด|การเดินทาง|เส้นทาง|อุบัติเหตุ|รถชน|น้ำท่วม|น้ำรอการระบาย|ก่อสร้าง|ปิดถนน|เบี่ยงจราจร|traffic|congestion|accident|flood|roadwork)"
        if not re.search(traffic_terms, normalized, re.IGNORECASE):
            return None
        if re.search(r"(?:อากาศ|พยากรณ์|weather forecast)", normalized, re.IGNORECASE) and not re.search(r"(?:ถนน|รถ|จราจร|เส้นทาง)", normalized):
            return None

        route_match = re.search(
            r"(?:จาก|ต้นทาง)\s*(.+?)\s*(?:ไป|ถึง|ปลายทาง)\s*(.+?)(?:\s*(?:รถติดไหม|ใช้เส้นทางไหน|ทางไหนดี|ให้หน่อย|หน่อย|ครับ|ค่ะ))?$",
            text,
            re.IGNORECASE,
        )
        if route_match:
            origin, destination = (item.strip() for item in route_match.groups())
            return RoutedIntent(
                intent="traffic_query",
                confidence=0.97,
                target=f"{origin} -> {destination}",
                reasoning="A deterministic Longdo realtime route rule matched.",
                actions=[IntentAction(type="traffic.route", input={"origin": origin, "destination": destination})],
                should_use_llm=False,
            )

        category = "all"
        category_patterns = (
            ("accident", r"(?:อุบัติเหตุ|รถชน|accident)"),
            ("flood", r"(?:น้ำท่วม|น้ำรอการระบาย|flood)"),
            ("congestion", r"(?:รถติด|จราจรหนาแน่น|congestion|traffic jam)"),
            ("roadwork", r"(?:ก่อสร้าง|ซ่อมถนน|roadwork|construction)"),
            ("closure", r"(?:ปิดถนน|เบี่ยงจราจร|road closed|closure)"),
            ("rain", r"(?:ฝนตกบนถนน|ฝนตก.*จราจร|rain)"),
        )
        for name, pattern in category_patterns:
            if re.search(pattern, normalized, re.IGNORECASE):
                category = name
                break
        if re.search(r"(?:เปิด|ดูแผนที่|หน้าเว็บ|longdo)", normalized, re.IGNORECASE):
            action = IntentAction(type="traffic.map", input={"query": text})
        else:
            location_query = re.sub(
                r"(?:นีว่า|ช่วย|เช็ก|ตรวจ|ดู|หา|บอก|มี|เหตุการณ์|ล่าสุด|ตอนนี้|แถว|บริเวณ|ใกล้|"
                r"จราจร|รถติด|จราจรหนาแน่น|อุบัติเหตุ|รถชน|น้ำท่วม|น้ำรอการระบาย|ก่อสร้าง|ซ่อมถนน|"
                r"ปิดถนน|เบี่ยงจราจร|ฝนตกบนถนน|traffic|congestion|accident|flood|roadwork|"
                r"ไหม|มั้ย|หรือเปล่า|ให้หน่อย|หน่อย|ครับ|ค่ะ)",
                " ",
                normalized,
                flags=re.IGNORECASE,
            )
            location_query = " ".join(location_query.split())
            action = IntentAction(type="traffic.events", input={"category": category, "query": location_query, "limit": 10})
        return RoutedIntent(
            intent="traffic_query",
            confidence=0.96,
            target="Longdo realtime traffic",
            reasoning="A deterministic Longdo traffic event rule matched.",
            actions=[action],
            should_use_llm=False,
        )

    def _route_presentation(self, text: str) -> RoutedIntent | None:
        if not re.search(r"(?:ทำ|สร้าง|แก้|ช่วย|create|make|edit).*(?:สไลด์|พรีเซน|presentation|slides?)", text, re.IGNORECASE):
            return None
        return RoutedIntent(intent="presentation_task", confidence=0.96,
                            target="Canva" if re.search(r"canva|แคนวา|แคนว่า|ฉันว่า", text, re.IGNORECASE) else "presentation",
                            reasoning="Presentation authoring is work, not navigation or casual conversation.",
                            actions=[], should_use_llm=True)

    def _route_correction(self, text: str) -> RoutedIntent | None:
        match = re.match(
            r"^(?:นีว่า\s*)?(?:ไม่ใช่|ไม่ใช่คำว่า|not)\s*(.+?)\s*(?:แต่เป็น|ที่ถูกคือ|ต้องเป็น|but\s+(?:it\s+is|it's))\s*(.+)$",
            text.strip(),
            re.IGNORECASE,
        )
        if not match:
            return None

        heard = self._cleanup_target(match.group(1)).strip(' "“”\'')
        correct = self._cleanup_target(match.group(2)).strip(' "“”\'')
        if not heard or not correct:
            return None

        return RoutedIntent(
            intent="remember",
            confidence=0.96,
            target=f"ถ้าได้ยิน {heard} ให้เข้าใจว่าเป็น {correct}",
            reasoning="User corrected a speech-recognition term.",
            actions=[
                IntentAction(
                    type="memory.remember",
                    input={
                        "content": f"ถ้าได้ยิน {heard} ให้เข้าใจว่าเป็น {correct}",
                        "tags": ["asr_correction", "user_feedback"],
                        "metadata": {
                            "memory_type": "asr_correction",
                            "heard": heard,
                            "correct": correct,
                        },
                    },
                )
            ],
            should_use_llm=False,
            memory_tags=["asr_correction", "user_feedback"],
        )

    def _route_coding(self, text: str, context: dict) -> RoutedIntent | None:
        lowered = text.lower()
        if not any(term in lowered for term in self._coding_terms):
            return None
        action = IntentAction(type="coding.inspect", input={"path": "."})
        if re.search(r"(?:สถานะ|status).*(?:โปรเจกต์|project)|(?:โปรเจกต์|project).*(?:สถานะ|status)", lowered):
            action = IntentAction(type="project_agent.status", input={})
        else:
            mode_match = re.search(r"(?:โหมด|mode)?\s*(observe|plan|execute|autopilot)", lowered)
            if mode_match:
                mode = mode_match.group(1)
                approved = bool(re.search(r"(?:ยืนยัน|อนุมัติ|ตกลง|approved|confirm)", lowered))
                action = IntentAction(
                    type="project_agent.set_mode",
                    input={"mode": mode, "approved": approved},
                    requires_approval=mode == "autopilot",
                )
        return RoutedIntent(
            intent="coding_task",
            confidence=0.86,
            target=str(context.get("workspace") or context.get("cwd") or "current workspace"),
            reasoning="User asked NIVA to inspect, modify, test, or explain code.",
            actions=[action],
            should_use_llm=True,
        )

    @staticmethod
    def _route_time_query(text: str) -> RoutedIntent | None:
        normalized = text.lower().strip()
        if not re.search(
            r"(?:ตอนนี้|ขณะนี้|ปัจจุบัน|now).*(?:กี่โมง|เวลาเท่าไหร่|เวลาอะไร|what time)|^(?:กี่โมงแล้ว|เวลาเท่าไหร่|what time is it)",
            normalized,
            re.IGNORECASE,
        ):
            return None
        return RoutedIntent(
            intent="time_query",
            confidence=0.99,
            target="local_time",
            reasoning="User asked for the current local time.",
            should_use_llm=False,
        )

    def _route_remember(
        self,
        text: str,
    ) -> RoutedIntent | None:
        lowered = text.lower()
        if not any(term in lowered for term in self._remember_terms):
            return None

        # Voice ASR can confuse the wake phrase with "จำไว้ว่า". When the rest
        # of the sentence is an immediate computer action, execute that action
        # instead of permanently saving the malformed transcript as memory.
        mistaken_wake_prefix = re.match(
            r"^(?:นีว่า\s*)?(?:จำไว้(?:ว่า)?|remember(?: that)?)\s*",
            text.strip(),
            flags=re.IGNORECASE,
        )
        without_memory_prefix = re.sub(
            r"^(?:นีว่า\s*)?(?:จำไว้(?:ว่า)?|remember(?: that)?)\s*",
            "",
            text.strip(),
            flags=re.IGNORECASE,
        )
        if mistaken_wake_prefix and re.search(
            r"(?:เปิด|เล่น|ฟัง|ค้นหา|ปิด|open|play|search|close).*(?:เพลง|youtube|ยูทูป|spotify|โปรแกรม|แอป|เว็บ|music|song|app|website)",
            without_memory_prefix,
            re.IGNORECASE,
        ):
            return None

        content = text
        for term in self._remember_terms:
            content = re.sub(re.escape(term), "", content, flags=re.IGNORECASE).strip(" :：-")

        shortcut = re.match(
            r"^(?:เพลง\s*)?(.+?)\s*(?:คือ|=|ให้เปิด(?:ที่)?|เปิดที่)\s*(https?://\S+)\s*$",
            content,
            re.IGNORECASE,
        )
        if shortcut:
            alias = shortcut.group(1).strip(" :：-'\"“”")
            url = shortcut.group(2).strip()
            return RoutedIntent(
                intent="remember",
                confidence=0.98,
                target=content,
                reasoning="User taught NIVA a reusable music shortcut.",
                actions=[
                    IntentAction(
                        type="memory.remember",
                        input={
                            "content": content,
                            "tags": ["command_alias", "music", "explicit"],
                            "metadata": {
                                "memory_type": "command_alias",
                                "alias": alias,
                                "url": url,
                                "action": "browser.navigate_to_url",
                            },
                        },
                    )
                ],
                should_use_llm=False,
                memory_tags=["command_alias", "music", "explicit"],
            )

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

    def _route_biometric_enroll(self, text: str) -> RoutedIntent | None:
        lowered = text.lower().strip()
        if re.search(r"(?:จำ|จดจำ|เรียนรู้|ลงทะเบียน|remember|enroll).*(?:ใบหน้า|หน้าฉัน|หน้าผม|หน้าของฉัน|face)", lowered):
            kind = "face"
        elif re.search(r"(?:จำ|จดจำ|เรียนรู้|ลงทะเบียน|remember|enroll).*(?:เสียงฉัน|เสียงผม|เสียงของฉัน|voice)", lowered):
            kind = "voice"
        else:
            return None
        return RoutedIntent(
            intent="biometric_enroll",
            confidence=0.94,
            target=kind,
            reasoning="User explicitly asked NIVA to enroll a local biometric template.",
            actions=[IntentAction(type=f"biometric.enroll_{kind}", input={"kind": kind}, requires_approval=False)],
            should_use_llm=False,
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

    def _route_browser_control(self, text: str) -> RoutedIntent | None:
        lowered = text.lower().strip()
        action_type = ""
        action_input: dict[str, object] = {}
        requires_approval = False

        command_prefix = r"^(?:(?:ช่วย|รบกวน|please|นีว่า|นิวา|นี่ว่า|นี้ว่า|niva)\s*){0,2}"
        current_media_reference = bool(re.search(
            r"(?:เพลงนี้|เพลงที่(?:กำลัง)?(?:เปิด|เล่น)(?:อยู่)?|ตอนนี้(?:กำลัง)?(?:เปิด|เล่น)เพลง|"
            r"what(?:'s| is) (?:this|the current) (?:song|track)|current (?:song|track))",
            lowered,
        ))
        current_media_question = bool(re.search(
            r"(?:ชื่อ|อะไร|เนื้อเพลง|ความหมาย|แปล|ศิลปิน|ใครร้อง|ข้อมูล|lyrics?|meaning|artist|who sings?)",
            lowered,
        ))
        if current_media_reference and current_media_question:
            return RoutedIntent(
                intent="browser_control",
                confidence=0.98,
                target="browser.media_status",
                reasoning="Resolve references to this/current song from the live player before answering.",
                actions=[IntentAction(type="browser.media_status", input={"question": text})],
                should_use_llm=True,
            )
        if re.match(command_prefix + r"(?:กด\s*)?(?:ข้ามโฆษณา|skip\s+(?:the\s+)?ads?)(?:\s|ให้|หน่อย|บน|ใน|$)", lowered):
            return RoutedIntent(intent="browser_control", confidence=0.98, target="browser.media_skip_ad",
                                reasoning="Skip a YouTube advertisement using its available skip control.",
                                actions=[IntentAction(type="browser.media_skip_ad", input={})], should_use_llm=False)
        skip = re.match(command_prefix + r"(?:(?:เปลี่ยน|ข้าม|ไป|เล่น)\s*(?:เป็น|ไป)?\s*)?เพลง\s*(ถัดไป|ต่อไป|หน้า|ก่อนหน้า|ก่อนหน้านี้|ที่แล้ว)(?=\s|นะ|จะ|จ้ะ|ให้|หน่อย|ครับ|ค่ะ|คะ|$)|" + command_prefix + r"(?:next|previous)\s+(?:song|track)\b|" + command_prefix + r"(?:ข้าม\s*เพลง|skip\s+(?:song|track))(?=\s|ให้|หน่อย|ครับ|ค่ะ|$)", lowered)
        if not skip:
            skip = re.match(
                command_prefix
                + r"(?:(?:เปิด|เล่น)\s*เพลง\s*(?:แล้ว|และ|ก่อน)?\s*)?"
                  r"(?:(?:เปลี่ยน|สลับ|ข้าม|เอา)\s*(?:เป็น|ไป)?\s*)?"
                  r"(?:เพลง\s*)?(?:อื่น|ใหม่)(?=\s|ให้|หน่อย|ครับ|ค่ะ|คะ|ที|$)",
                lowered,
            )
        if skip and not re.search(r"คืออะไร|หมายความ|แปลว่า|ทำงานยังไง|ทำอย่างไร|how does|what does", lowered):
            previous = bool(re.search(r"ก่อนหน้า|ที่แล้ว|\bprevious\b", skip.group(0)))
            action = "browser.media_previous" if previous else "browser.media_next"
            return RoutedIntent(intent="browser_control", confidence=0.96, target=action,
                                reasoning="Explicit track transport request precedes incidental coding keywords.",
                                actions=[IntentAction(type=action, input={})], should_use_llm=False)
        if re.search(r"เสียง|\bvolume\b", lowered) and re.search(r"เพราะอะไร|ทำไม|คืออะไร|หมายความ", lowered) and not re.match(command_prefix + r"(?:ลดเสียง|เพิ่มเสียง|เบาเสียง|เร่งเสียง)", lowered):
            return None
        short_media = re.fullmatch(command_prefix + r"(เบา(?:ลง)?|ดัง(?:ขึ้น)?)(?:อีก)?(?:นิด(?:นึง|หนึ่ง)?|หน่อย|อีกหน่อย|ที|ครับ|ค่ะ|คะ|\s)*[.!?]*", lowered)
        if short_media:
            return RoutedIntent(intent="browser_control", confidence=0.94, target="browser.media_volume",
                                reasoning="Short spoken media volume command; resolve the playing or recent tab without guessing.",
                                actions=[IntentAction(type="browser.media_volume", input={"delta": -10 if short_media.group(1).startswith("เบา") else 10})], should_use_llm=False)
        click_match = re.match(
            command_prefix + r"(?:คลิก|กด|click)\s*(?:ที่|ปุ่ม|ลิงก์|เมนู)?\s*[\"'“”]?(.+?)[\"'“”]?(?:\s*(?:ให้หน่อย|หน่อย|ที|ด้วย|ครับ|ค่ะ))?$",
            text.strip(),
            re.IGNORECASE,
        )
        fill_match = re.match(
            command_prefix + r"(?:กรอก|พิมพ์|ใส่|fill|type)\s+(.+?)\s+(?:ใน|ลงใน|ที่)\s*(?:ช่อง|ฟิลด์|field|input)?\s*(.+)$",
            text.strip(),
            re.IGNORECASE,
        )
        inspect_request = bool(re.search(
            r"(?:ดู|ตรวจ|อ่าน|inspect|scan).*(?:หน้าเว็บ|เว็บนี้|หน้านี้|ปุ่ม|ช่องกรอก|ฟอร์ม)|"
            r"(?:หน้าเว็บ|เว็บนี้|หน้านี้).*(?:มีอะไร|มีปุ่ม|กดอะไร|กรอกอะไร)",
            lowered,
            re.IGNORECASE,
        ))

        if inspect_request:
            action_type = "browser.inspect_context"
        elif click_match:
            action_type = "browser.click_text"
            action_input = {"text": self._cleanup_target(click_match.group(1))}
            requires_approval = True
        elif fill_match:
            action_type = "browser.fill"
            action_input = {
                "value": self._cleanup_target(fill_match.group(1)),
                "field": self._cleanup_target(fill_match.group(2)),
            }
            requires_approval = True
        elif re.search(r"(?:เลื่อน|scroll)\s*(?:ลง|down)", lowered):
            action_type = "browser.scroll"
            action_input = {"direction": "down", "amount": 700}
        elif re.search(r"(?:เลื่อน|scroll)\s*(?:ขึ้น|up)", lowered):
            action_type = "browser.scroll"
            action_input = {"direction": "up", "amount": 700}
        elif re.search(r"(?:ย้อนกลับ|กลับหน้าก่อน|go back|back page)", lowered):
            action_type = "browser.go_back"
        elif re.search(r"(?:ไปข้างหน้า|go forward|forward page)", lowered):
            action_type = "browser.go_forward"
        elif re.search(r"(?:รีโหลด|โหลดใหม่|refresh|reload)", lowered):
            action_type = "browser.reload"
        elif re.search(r"(?:ปิดแท็บ|ปิดหน้า|เลิกเล่น).*(?:เพลง|youtube|ยูทูบ)|(?:เพลง|youtube|ยูทูบ).*(?:ปิดแท็บ|ปิดหน้า)", lowered):
            action_type = "browser.music_close"
        elif re.search(r"(?:(?<!เ)ปิด|หยุด|พัก|pause|stop).*(?:เพลง|เสียง|วิดีโอ|music|media|video)", lowered):
            action_type = "browser.media_pause"
        elif re.search(r"(?:เล่นต่อ|เปิดต่อ|resume|continue).*(?:เพลง|เสียง|วิดีโอ|music|media|video)?", lowered):
            action_type = "browser.media_play"
        elif re.search(r"(?:เพิ่มเสียง|เร่งเสียง|เสียง(?:ให้)?ดัง|เสียงขึ้น|increase\s+(?:the\s+)?volume|raise\s+(?:the\s+)?volume|volume\s+up)", lowered):
            percent = _spoken_percentage(lowered)
            action_type = "browser.media_volume"
            action_input = {"volume": percent} if percent is not None else {"delta": 10}
        elif re.search(r"(?:ลดเสียง|เบาเสียง|หรี่เสียง|เสียง(?:ให้)?เบา|เสียงลง|lower\s+(?:the\s+)?volume|decrease\s+(?:the\s+)?volume|volume\s+down)", lowered):
            percent = _spoken_percentage(lowered)
            action_type = "browser.media_volume"
            action_input = {"volume": percent} if percent is not None else {"delta": -10}
        if not action_type or (action_type in {"browser.click_text", "browser.fill"} and not all(action_input.values())):
            return None

        return RoutedIntent(
            intent="browser_control",
            confidence=0.88,
            target=str(action_input.get("text") or action_input.get("field") or action_type),
            reasoning="User asked NIVA Desktop to operate the active browser tab.",
            actions=[IntentAction(type=action_type, input=action_input, requires_approval=requires_approval)],
            should_use_llm=False,
        )

    def _route_media_discovery(self, text: str) -> RoutedIntent | None:
        """Search for watchable media instead of clicking text on the active page."""
        match = re.match(
            r"^(?:นีว่า\s*)?(?:อยาก|ขอ)?(?:จะ)?(?:ดู|ชม|หา|ค้นหา|เปิด)\s*(?:หนัง|ภาพยนตร์|ซีรีส์|รีวิว|ตัวอย่างหนัง)?\s*(.+)$",
            text.strip(),
            re.IGNORECASE,
        )
        if not match or not re.search(r"(?:อยาก.*ดู|ดูหนัง|ภาพยนตร์|ซีรีส์|รีวิว|ตัวอย่างหนัง|trailer|review)", text, re.IGNORECASE):
            return None
        query = self._cleanup_target(match.group(1))
        query = re.sub(r"(?:ให้หน่อย|หน่อย|ที|ด้วย|ครับ|ค่ะ|คะ)$", "", query).strip()
        if not query:
            return None
        platform = "youtube" if re.search(r"(?:รีวิว|ตัวอย่าง|trailer|review)", text, re.IGNORECASE) else "google"
        url = self._search_url(platform, query)
        return RoutedIntent(
            intent="browser_search",
            confidence=0.9,
            target=url,
            reasoning="User wants to discover or watch media, so open search results instead of clicking the active page.",
            actions=[IntentAction(
                type="browser.navigate_to_url",
                input={"url": url, "platform": platform, "query": query, "readAfterOpen": False},
                requires_approval=False,
            )],
            should_use_llm=False,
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

    def _route_inventory(self, text: str) -> RoutedIntent | None:
        from app.context.inventory import is_inventory_question
        if is_inventory_question(text):
            return RoutedIntent(intent="question", confidence=0.99, target="context_inventory",
                                reasoning="Read current app/tab inventory, never launch an app.", actions=[], should_use_llm=False)
        return None

    def _route_desktop(
        self,
        text: str,
    ) -> RoutedIntent | None:
        lowered = text.lower().strip()
        if self._is_close_all_desktop_command(lowered):
            return RoutedIntent(
                intent="desktop_app",
                confidence=0.99,
                target="all_user_apps",
                reasoning="User explicitly asked to close all foreground user applications.",
                actions=[IntentAction(type="desktop.close_all_apps", input={"exclude": ["NIVA", "Finder", "system"]}, requires_approval=True)],
                should_use_llm=False,
            )
        has_desktop_verb = any(verb in lowered for verb in self._desktop_verbs)
        casual_app = self._casual_desktop_app_target(lowered)
        if not has_desktop_verb and not casual_app:
            return None

        action = "close_app" if self._is_close_desktop_command(lowered) else "open_app"
        target = casual_app or lowered
        if not casual_app:
            verb_matches = [
                (target.find(verb), -len(verb), verb)
                for verb in self._desktop_verbs
                if target.find(verb) >= 0
            ]
            if verb_matches:
                position, _, matched_verb = min(verb_matches)
                target = f"{target[:position]} {target[position + len(matched_verb):]}".strip()
        target = self._cleanup_target(target)
        target = re.sub(r"^(?:นีว่า|นิวา|มีว่า|นี่ว่า)\s*", "", target, flags=re.IGNORECASE).strip()
        configured_app = self._desktop_apps.get(target.replace(" ", ""), self._desktop_apps.get(target))
        resolution = {"app": configured_app, "confidence": 1.0, "matched_by": "configured_alias"} if configured_app else app_catalog.resolve(target)
        app = str(resolution["app"])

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
                        "spokenApp": target,
                        "resolverConfidence": resolution["confidence"],
                        "matchedBy": resolution["matched_by"],
                    },
                    requires_approval=True,
                )
            ],
            should_use_llm=False,
        )

    def _route_spreadsheet(
        self,
        text: str,
        context: dict,
    ) -> RoutedIntent | None:
        lowered = text.lower()
        if not any(term in lowered for term in self._spreadsheet_terms):
            return None

        if not re.search(r"(แก้|เปิด|เขียน|เพิ่ม|ลบ|สรุป|วิเคราะห์|edit|update|open|write|add|delete|analyze|summarize)", lowered):
            return None

        return RoutedIntent(
            intent="spreadsheet_edit",
            confidence=0.74,
            target="spreadsheet",
            reasoning="User asked NIVA to inspect or edit a spreadsheet/Excel file.",
            actions=[
                IntentAction(
                    type="spreadsheet.prepare_edit",
                    input={
                        "request": text,
                        "context": context,
                    },
                    requires_approval=True,
                )
            ],
            should_use_llm=True,
        )

    def _route_medical_reference(
        self,
        text: str,
        context: dict,
    ) -> RoutedIntent | None:
        lowered = text.lower()
        tokens = set(re.findall(r"[\w\u0E00-\u0E7F]+", lowered))
        from app.intent.menstrual import menstrual_topic
        from app.language.hives_information import hives_topic
        if not hives_topic(text) and not menstrual_topic(text) and not any((term in tokens if len(term) <= 2 else term in lowered) for term in self._medical_terms):
            return None

        query = self._cleanup_target(text)
        url = self._best_medical_reference_url(query)
        return RoutedIntent(
            intent="medical_reference",
            confidence=0.7,
            target=query,
            reasoning="User asked a health/medical question; answer cautiously and provide reference-search action.",
            actions=[
                IntentAction(
                    type="browser.navigate_to_url",
                    input={
                        "url": url,
                        "platform": "google",
                        "query": query,
                        "purpose": "medical_references",
                        "health_subject": health_subject(query),
                    },
                    requires_approval=False,
                )
            ],
            should_use_llm=True,
        )

    @staticmethod
    def _best_medical_reference_url(query: str) -> str:
        lowered = query.lower()
        from app.intent.menstrual import menstrual_topic, PERIOD_REFERENCE
        if menstrual_topic(query):
            return PERIOD_REFERENCE
        animal_reference = veterinary_url(query)
        if animal_reference:
            return animal_reference
        from app.language.hives_information import hives_topic, HIVES_URL
        if hives_topic(query):
            return HIVES_URL
        from app.language.allergy_information import allergy_topic, SOURCES
        if allergy_topic(query):
            return SOURCES[0][1]
        if any(term in lowered for term in ("โรคพุ่มพวง", "พุ่มพวง", "ลูปัส", "sle", "systemic lupus")):
            return "https://www.nhs.uk/conditions/lupus/"
        if "ไอ" in lowered or "cough" in lowered:
            return "https://www.nhs.uk/symptoms/cough/"
        if "มะเร็ง" in lowered or "cancer" in lowered:
            return "https://www.who.int/news-room/fact-sheets/detail/cancer"
        if any(term in lowered for term in ("ไข้หวัด", "flu", "influenza")):
            return "https://www.who.int/news-room/questions-and-answers/item/how-can-i-avoid-getting-the-flu"
        return f"https://www.who.int/search?query={quote_plus(query)}"

    def _route_music(
        self,
        text: str,
    ) -> RoutedIntent | None:
        lowered = strip_music_wake_prefix(text).lower()
        if not re.search(r"(เปิด|เล่น|ฟัง|สุ่ม|search|play|open)", lowered) and not re.match(r"(?:หา|ค้นหา)\s*(?:เพลง|music|song)", lowered):
            return None

        if not re.search(r"(เพลง|music|song|track|artist|ศิลปิน)", lowered):
            return None

        platform = self._music_platform(lowered)
        query = self._music_query(text)
        artist_request = bool(re.search(r"เพลง\s*ของ|(?:songs?|music)\s+by\b", lowered))
        if artist_request:
            query = music_artist_spelling(query)
        from app.intent.music_request import music_category_query
        category_request = not artist_request and music_category_query(query)
        generic_request = query == "เพลงฮิต" or category_request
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
                        "musicRequest": True,
                        "genericMusicRequest": generic_request,
                        "musicRequestKind": "artist" if artist_request else "category" if category_request else "song",
                        "musicCategoryRequest": category_request,
                        "autoPlayFirst": platform == "youtube" and bool(re.search(r"(เปิด|เล่น|ฟัง|สุ่ม|play)", lowered)),
                        "randomizeTop": bool(re.search(r'สุ่ม|\brandom\b', lowered)),
                        "selectionPolicy": "highest_views_among_relevant_results",
                    },
                    requires_approval=False,
                )
            ],
            should_use_llm=False,
        )

    def _route_search(
        self,
        text: str,
        context: dict,
    ) -> RoutedIntent | None:
        lowered = text.lower()
        if not self._is_search_request(lowered):
            return None

        platform = self._search_platform(lowered) or self._platform_from_url(str(context.get("url") or ""))
        query = self._search_query(text, platform)
        if not query:
            return None

        if not platform:
            platform = "google"
            url = self._search_url(platform, query)
            return RoutedIntent(
                intent="browser_search",
                confidence=0.86,
                target=url,
                reasoning="User asked to search without naming a platform; use Google as the flexible default.",
                actions=[
                    IntentAction(
                        type="browser.navigate_to_url",
                        input={
                            "url": url,
                            "platform": platform,
                            "query": query,
                            "readAfterOpen": False,
                        },
                        requires_approval=False,
                    )
                ],
                should_use_llm=False,
            )

        url = self._search_url(platform, query)
        return RoutedIntent(
            intent="browser_search",
            confidence=0.86,
            target=url,
            reasoning=f"User asked to search in {platform}.",
            actions=[
                IntentAction(
                    type="browser.navigate_to_url",
                    input={
                        "url": url,
                        "platform": platform,
                        "query": query,
                        "readAfterOpen": False,
                    },
                    requires_approval=False,
                )
            ],
            should_use_llm=False,
        )

    @staticmethod
    def _is_search_request(text: str) -> bool:
        stripped = re.sub(r"^(?:(?:งั้น|งั้นก็|นีว่า|นี่ว่า|นิวา|niva|ช่วย|รบกวน|please)\s*[,،]?\s*)+", "", text.strip(), flags=re.IGNORECASE)
        search_verbs = ("ค้นหา", "หา", "เสิร์ช", "search", "look up", "find")
        if any(stripped.startswith(verb) for verb in search_verbs):
            return True
        return bool(re.search(
            r"(?:^|\s)(?:ค้นหา|หา|เสิร์ช|search|look up|find)(?:\s|$)|(?:แล้ว|และ|จากนั้น)\s*(?:ค้นหา|หา|เสิร์ช|search|look up|find)(?:\s|$)",
            stripped,
            re.IGNORECASE,
        ))

    def _route_navigation(
        self,
        text: str,
    ) -> RoutedIntent | None:
        website_match = re.match(
            r"^(?:ช่วย|รบกวน|please\s+)?(?:เปิด|เข้า|ไปที่|open|visit)\s*(เว็บไซต์|เว็บ|website|site)\s*(.+)$",
            text,
            re.IGNORECASE,
        )
        match = self._open_prefix.match(text)
        if website_match:
            target = self._cleanup_target(f"{website_match.group(1)} {website_match.group(2)}")
        elif match:
            target = self._cleanup_target(text[match.end():])
        else:
            embedded = self._embedded_open.search(text)
            target = self._cleanup_target(embedded.group(2)) if embedded else ""
            if not target:
                target = self._known_site_from_sentence(text)
            if not target:
                direct_url = re.search(r"https?://[^\s<>()]+", text, re.IGNORECASE)
                if direct_url:
                    target = direct_url.group(0).rstrip(".,;!?)]}")

        if not target:
            return None

        if self._is_website_discovery_target(target):
            query = self._website_discovery_query(target)
            return RoutedIntent(
                intent="browser_search",
                confidence=0.82,
                target=query,
                reasoning="User asked NIVA to choose and open the best matching website, not a search-results page.",
                actions=[IntentAction(
                    type="browser.resolve_best_url",
                    input={"query": query, "strategy": "authority_then_relevance"},
                    requires_approval=False,
                )],
                should_use_llm=False,
            )

        url = self._normalize_url(target)
        if url.startswith("https://www.google.com/search?"):
            query = re.sub(
                r"^(?:เว็บไซต์|เว็บ|เว็ป|ไซต์|ไซท์|ไซด์|website|site)\s*",
                "",
                target,
                flags=re.IGNORECASE,
            ).strip()
            return RoutedIntent(
                intent="browser_search",
                confidence=0.78,
                target=query,
                reasoning="Unknown website name requires resolving a real destination before opening.",
                actions=[IntentAction(
                    type="browser.resolve_best_url",
                    input={"query": query, "strategy": "name_then_authority_then_relevance"},
                    requires_approval=False,
                )],
                should_use_llm=False,
            )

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
                        "readAfterOpen": False,
                    },
                    requires_approval=False,
                )
            ],
            should_use_llm=False,
        )

    @staticmethod
    def _is_website_discovery_target(target: str) -> bool:
        return bool(re.search(
            r"(?:เว็บไซต์|เว็บ|website|site).*(?:เกี่ยวกับ|เกี่ยวข้อง|เรื่อง|สำหรับ)|(?:เว็บแรก|ยอดนิยม|คนเข้าเยอะ|popular|best site)",
            target,
            re.IGNORECASE,
        ))

    @staticmethod
    def _website_discovery_query(target: str) -> str:
        query = re.sub(
            r"^(?:เว็บไซต์|เว็บ|website|site)\s*(?:ที่)?\s*(?:เกี่ยวกับ|เกี่ยวข้องกับ|เรื่อง|สำหรับ)?\s*",
            "",
            target,
            flags=re.IGNORECASE,
        )
        query = re.sub(
            r"\s*(?:เว็บแรก|ยอดนิยม|คนเข้าเยอะ(?:ที่สุด)?|popular|best site)\s*$",
            "",
            query,
            flags=re.IGNORECASE,
        )
        return query.strip() or target.strip()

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
        query = strip_music_wake_prefix(text)
        query = re.sub(r"\s+(?:นีว่า|นิวา|นี่ว่า|นี้ว่า|niva)\s*[.!?]*$", "", query, flags=re.IGNORECASE)
        query = re.sub(r"^(?:นีว่า\s*)?(?:จำไว้(?:ว่า)?|remember(?: that)?)\s*(?:ให้)?\s*", "", query, flags=re.IGNORECASE)
        query = re.sub(r"^(?:(?:ช่วย|รบกวน|please|เอาจี้|นีว่า|นิวา|นี่ว่า|นี้ว่า|มีว่า|ในว่า|niva)\s*)+", "", query, flags=re.IGNORECASE)
        query = re.sub(r'^(?:หา|ค้นหา)\s*(?:เพลง|music|song)\s*', '', query, flags=re.IGNORECASE)
        query = re.sub(r"^สุ่ม\s*", "", query)
        # A platform immediately after the opening verb is a destination, not a song title.
        query = re.sub(r"^(?:เปิด|เล่น|ฟัง|open|play)\s*(?:youtube music|youtube|ยูทูปมิวสิค|ยูทูป|ยูทูบ|spotify|apple music|soundcloud)(?=\s|ให้|เพลง|$)\s*", "", query, flags=re.IGNORECASE)
        query = re.sub(r"เปิด\s*เพลง\s*(ของ|ขอ)?\s*", "", query, flags=re.IGNORECASE)
        query = re.sub(r"(?:อยาก\s*)?(เล่น|ฟัง)\s*เพลง\s*(ของ|ขอ)?\s*", "", query, flags=re.IGNORECASE)
        query = re.sub(r"(เอา\s*สัก\s*เพลง|สัก\s*เพลง|อะไรก็ได้เลย|อะไรก็ได้)\s*", " ", query, flags=re.IGNORECASE)
        query = re.sub(r"(?:เปิด|เล่น|ฟัง|หา)\s*|\b(?:search|play|open)\b\s*", "", query, flags=re.IGNORECASE)
        query = re.sub(r"^\s*(?:songs?|music)\s+by\s+", "", query, flags=re.IGNORECASE)
        query = re.sub(r"(?:เพลง|ศิลปิน)\s*|\b(?:music|song|track|artist)\b\s*", "", query, flags=re.IGNORECASE)
        query = re.sub(r"(?:ให้หน่อย|หน่อย|ด้วย|ครับ|ค่ะ|คับ|จ้า|เอา\s*สัก|สัก)\s*|\bplease\b\s*", " ", query, flags=re.IGNORECASE)
        query = re.sub(r"\b(on|in|บน|ใน)\s*(youtube music|youtubemusic|youtube|yt|spotify|apple music|applemusic|soundcloud)\b", "", query, flags=re.IGNORECASE)
        query = re.sub(r"(บน|ใน)\s*(ยูทูปมิวสิค|ยูทูป|สปอติฟาย)", "", query, flags=re.IGNORECASE)
        query = re.sub(r"^\s*(ขอ|ของ|หา|search for)\s*", "", query, flags=re.IGNORECASE)
        query = query.strip(" :：-")
        # A category or repeated random request is not the literal song title.
        if re.search(r"ฮิต|ยอดนิยม|สุ่ม|\b(?:popular|hits?|random)\b", query, re.IGNORECASE) and re.fullmatch(
            r"(?:(?:ฮิต(?:ยอดนิยม)?|ยอดนิยม|สุ่ม|มา|เลย|popular|hits?|random)|\s)+", query, re.IGNORECASE,
        ):
            query = ""
        if query.lower() in {"any", "some", "a"}:
            query = ""
        return music_title_spelling(query) if query else "เพลงฮิต"

    def _music_url(
        self,
        platform: str,
        query: str,
    ) -> str:
        search_query = f"{query} official music video" if platform == "youtube" else query
        encoded = quote_plus(search_query)
        if platform == "youtube_music":
            return f"https://music.youtube.com/search?q={encoded}"
        if platform == "spotify":
            return f"https://open.spotify.com/search/{encoded}"
        if platform == "apple_music":
            return f"https://music.apple.com/search?term={encoded}"
        if platform == "soundcloud":
            return f"https://soundcloud.com/search?q={encoded}"
        return f"https://www.youtube.com/results?search_query={encoded}"

    def _search_platform(
        self,
        lowered: str,
    ) -> str:
        compact = lowered.replace(" ", "")
        if "youtubemusic" in compact or "ยูทูปมิวสิค" in compact:
            return "youtube_music"

        for alias, platform in sorted(self._search_platforms.items(), key=lambda item: len(item[0]), reverse=True):
            alias_compact = alias.replace(" ", "")
            if alias_compact in compact:
                return platform

        return ""

    def _platform_from_url(
        self,
        url: str,
    ) -> str:
        lowered = url.lower()
        if "youtube.com" in lowered:
            return "youtube_music" if "music.youtube.com" in lowered else "youtube"
        if "facebook.com" in lowered:
            return "facebook"
        if "roblox.com" in lowered:
            return "roblox"
        if "spotify.com" in lowered:
            return "spotify"
        if "github.com" in lowered:
            return "github"
        return ""

    def _search_query(
        self,
        text: str,
        platform: str,
    ) -> str:
        query = re.sub(r"^(?:(?:งั้น|งั้นก็|นีว่า|นี่ว่า|นิวา|niva|ช่วย|รบกวน|please|เอาจี้)\s*[,،]?\s*)+", "", text.strip(), flags=re.IGNORECASE)
        query = re.sub(r"^(?:ค้นหาข้อมูล|หาข้อมูล)\s*(?:เรื่อง|เกี่ยวกับ)?\s*", "หา ", query)
        compound = re.search(rf"(?:แล้ว|และ|จากนั้น)\s*{self._search_verbs}\s+(.+)$", query, re.IGNORECASE)
        if compound:
            query = compound.group(1)
        site_tokens = r"(?:หน้า\s*)?(?:เว็บ|web|website|site)?\s*(?:นี้|ปัจจุบัน|current|youtube music|youtubemusic|youtube|yt|facebook|fb|roblox|google|spotify|github|ยูทูปมิวสิค|ยูทูป|เฟสบุ๊ค|เฟส|โรบล็อกซ์|กูเกิล|สปอติฟาย)?"
        site_prefix = re.compile(rf"^(?:บน|ใน|on|in)\s*{site_tokens}\s*{self._search_verbs}\s+(.+)$", re.IGNORECASE)
        match = site_prefix.match(query)
        if match:
            query = match.group(1)
        else:
            verb_site = re.match(rf"^{self._search_verbs}\s*(?:บน|ใน|on|in)\s*{site_tokens}\s+(.+)$", query, re.IGNORECASE)
            if verb_site:
                query = verb_site.group(1)
            normal = re.match(rf"^{self._search_verbs}\s+(.+)$", query, re.IGNORECASE)
            if normal:
                query = normal.group(1)
            else:
                thai_compact = re.match(r"^(?:ค้นหา|หา|เสิร์ช)\s*(.+)$", query, re.IGNORECASE)
                if thai_compact:
                    query = thai_compact.group(1)

        query = re.sub(rf"(?:บน|ใน|on|in)\s*{site_tokens}\s*$", "", query, flags=re.IGNORECASE)
        query = re.sub(r"(?:บน|ใน|on|in)\s*(?:หน้า\s*)?(?:เว็บ|web|website|site)\s*", " ", query, flags=re.IGNORECASE)
        query = re.sub(r"(ให้หน่อย|หน่อย|ด้วย|ครับ|ค่ะ|คับ|จ้า|please|ให้ได้ไหม|ได้ไหม)\s*$", "", query, flags=re.IGNORECASE)

        for alias in self._search_platforms:
            query = re.sub(rf"\b{re.escape(alias)}\b", " ", query, flags=re.IGNORECASE)
        if platform == "youtube_music":
            query = re.sub(r"ยูทูปมิวสิค|youtube music|youtubemusic", " ", query, flags=re.IGNORECASE)

        query = re.sub(r"(?:บน|ใน|on|in)\s*$", "", query.strip(), flags=re.IGNORECASE)
        query = re.sub(r"^(เรื่อง|คำว่า|เกี่ยวกับ|about)\s+", "", query.strip(" :：-"), flags=re.IGNORECASE)
        query = re.sub(r"\s+", " ", query).strip(" :：-")
        return query

    def _search_url(
        self,
        platform: str,
        query: str,
    ) -> str:
        encoded = quote_plus(query)
        if platform == "youtube":
            return f"https://www.youtube.com/results?search_query={encoded}"
        if platform == "youtube_music":
            return f"https://music.youtube.com/search?q={encoded}"
        if platform == "facebook":
            return f"https://www.facebook.com/search/top?q={encoded}"
        if platform == "roblox":
            return f"https://www.roblox.com/discover/?Keyword={encoded}"
        if platform == "spotify":
            return f"https://open.spotify.com/search/{encoded}"
        if platform == "github":
            return f"https://github.com/search?q={encoded}"
        if platform == "maps":
            return f"https://www.google.com/maps/search/{encoded}"
        return f"https://www.google.com/search?q={encoded}"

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

    @staticmethod
    def _is_close_all_desktop_command(text: str) -> bool:
        """Recognize natural close-everything requests without treating media controls as apps."""
        lowered = re.sub(r"[\s,.!?]+", " ", str(text).lower()).strip()
        lowered = re.sub(
            r"^(?:(?:เฮ้|โอเค|งั้น|เอาล่ะ|ทีนี้)\s*)?(?:(?:นีว่า|นิวา|นี่ว่า|มีว่า|ในว่า)\s*)?(?:ช่วย|รบกวน|please)?\s*",
            "",
            lowered,
        ).strip()
        # These have their own controls; "ปิดเสียงทั้งหมด" must never quit apps.
        if re.search(r"(?:เสียง|ลำโพง|ไมค์|เพลง|วิดีโอ|วีดีโอ|โฆษณา|แท็บ|tab|กล้อง|หน้าจอ)", lowered, re.I):
            return False
        close = any(term in lowered for term in (
            "ปิด", "ออกจาก", "ออกให้", "เลิกใช้", "เคลียร์", "จบการทำงาน", "หยุดการทำงาน",
        )) or bool(re.search(r"\b(?:quit|close|exit|terminate)\b", lowered, re.I))
        all_scope = bool(re.search(
            r"(?:ทั้งหมด|ทั้งเครื่อง|ทุก(?:ตัว|อัน|แอป|แอพ|โปรแกรม|หน้าต่าง|อย่าง)?|ให้หมด|ออกหมด|ปิดหมด|เคลียร์หมด|(?:all|every)\s+(?:apps?|programs?|applications?|windows?)|everything)",
            lowered,
            re.I,
        ))
        desktop_scope = bool(re.search(
            r"(?:แอป|แอพ|โปรแกรม|application|apps?|programs?|หน้าต่าง|ที่เปิดอยู่|ที่ทำงานอยู่|ที่รันอยู่|running|ในเครื่อง|บนเครื่อง|ทั้งเครื่อง)",
            lowered,
            re.I,
        ))
        # A close verb plus an explicit universal is enough ("ปิดให้หมดเลย").
        # Desktop scope also tolerates ASR dropping the universal's last syllable.
        asr_all = desktop_scope and bool(re.search(r"(?:หมด|ทุก|ทั้ง)", lowered))
        return close and (all_scope or asr_all)

    def _casual_desktop_app_target(
        self,
        lowered: str,
    ) -> str:
        if not re.match(r"^(ช่วย|รบกวน|please\s+)?(เปิด|ปิด|launch|open|close|quit)\s*", lowered):
            return ""

        target = re.sub(r"^(ช่วย|รบกวน|please\s+)?(เปิด|ปิด|launch|open|close|quit)\s*", "", lowered, flags=re.IGNORECASE)
        target = self._cleanup_target(target)
        compact = target.replace(" ", "")
        if target in self._desktop_apps:
            return target
        if compact in self._desktop_apps:
            return compact
        return ""

    def _normalize_url(
        self,
        target: str,
    ) -> str:
        if re.match(r"^https?://", target, re.IGNORECASE):
            return target

        target = re.sub(r"^(?:เว็บไซต์|เว็บ|เว็ป|ไซต์|ไซท์|ไซด์|website|site)\s*", "", target, flags=re.IGNORECASE)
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

        if "roblox" in compact or compact in {"โรบล็อก", "โรบล็อกซ์", "โลบอก", "โรบอก"}:
            return "https://www.roblox.com"

        if re.match(r"^[a-z0-9.-]+\.[a-z]{2,}([/?#].*)?$", target, re.IGNORECASE):
            return f"https://{target}"

        return f"https://www.google.com/search?q={quote_plus(target)}"

    def _cleanup_target(
        self,
        value: str,
    ) -> str:
        return re.sub(
            r"\s*(ให้หน่อย|หน่อย|ด้วย|ครับ|ค่ะ|คับ|จ้า|please)$",
            "",
            value.strip(),
            flags=re.IGNORECASE,
        ).strip(" :：-")
