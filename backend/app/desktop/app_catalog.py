from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
import re


class AppCatalog:
    aliases = {
        "โครม": "Google Chrome", "โคม": "Google Chrome", "chrome": "Google Chrome",
        "ซาฟารี": "Safari", "safari": "Safari",
        "วีเอสโค้ด": "Visual Studio Code", "วีเอสโคด": "Visual Studio Code", "vsโค้ด": "Visual Studio Code",
        "vsโคด": "Visual Studio Code", "วีเอสcode": "Visual Studio Code", "วิชวลสตูดิโอโค้ด": "Visual Studio Code",
        "vscode": "Visual Studio Code", "vs code": "Visual Studio Code", "visual studio code": "Visual Studio Code",
        "เทอร์มินัล": "Terminal", "terminal": "Terminal",
        "ไฟน์เดอร์": "Finder", "finder": "Finder",
        "โน้ต": "Notes", "notes": "Notes",
        "เอ็กเซล": "Microsoft Excel", "excel": "Microsoft Excel",
        "เวิร์ด": "Microsoft Word", "word": "Microsoft Word",
        "พาวเวอร์พอยต์": "Microsoft PowerPoint", "powerpoint": "Microsoft PowerPoint",
        "ไลน์": "LINE", "line": "LINE",
        "ดิสคอร์ด": "Discord", "discord": "Discord",
        "ไฟร์ฟอกซ์": "Firefox", "firefox": "Firefox",
        "อาร์ค": "Arc", "arc": "Arc",
        "สแลค": "Slack", "slack": "Slack",
        "ซูม": "zoom.us", "zoom": "zoom.us",
        "สปอติฟาย": "Spotify", "spotify": "Spotify",
        "โนชั่น": "Notion", "notion": "Notion",
        "โพสต์แมน": "Postman", "postman": "Postman",
        "ด็อกเกอร์": "Docker", "docker": "Docker",
        "กิตฮับเดสก์ท็อป": "GitHub Desktop", "github desktop": "GitHub Desktop",
    }

    @staticmethod
    def _key(value: str) -> str:
        return re.sub(r"[^a-z0-9\u0E00-\u0E7F]+", "", value.lower())

    @lru_cache(maxsize=1)
    def installed(self) -> tuple[str, ...]:
        names = {"Finder", "Safari", "Terminal", "System Settings"}
        for root in (Path("/Applications"), Path.home() / "Applications", Path("/System/Applications")):
            if not root.exists():
                continue
            for app in root.glob("*.app"):
                names.add(app.stem)
        return tuple(sorted(names))

    def resolve(self, spoken: str) -> dict:
        raw = spoken.strip()
        key = self._key(raw)
        alias = next((name for phrase, name in self.aliases.items() if self._key(phrase) == key), None)
        if alias:
            return {"app": alias, "confidence": 1.0, "matched_by": "alias"}
        ranked = sorted(
            ((SequenceMatcher(None, key, self._key(name)).ratio(), name) for name in self.installed()),
            reverse=True,
        )
        score, name = ranked[0] if ranked else (0.0, raw.title())
        return {"app": name if score >= 0.56 else raw.title(), "confidence": score, "matched_by": "installed_app" if score >= 0.56 else "literal"}


app_catalog = AppCatalog()
