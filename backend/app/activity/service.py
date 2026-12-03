from __future__ import annotations

import json
import os
import threading
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo


class OwnerActivityStore:
    """Small durable record of when the owner last addressed NIVA."""

    def __init__(self, state_directory: str | Path):
        self.path = Path(state_directory) / "owner-activity.json"
        self._lock = threading.Lock()

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)

    def read(self, now: datetime | None = None) -> dict[str, Any]:
        current = now or self._now()
        with self._lock:
            data = self._read_unlocked()
        return self._snapshot(data, current)

    def initialize(self) -> dict[str, Any]:
        """Create private durable state without recording a fake conversation."""
        with self._lock:
            data = self._read_unlocked()
            legacy_preview_removed = data.pop("last_command_preview", None) is not None
            if not self.path.exists() or legacy_preview_removed:
                self._write_unlocked(data)
        return self._snapshot(data, self._now())

    def record_interaction(self, command: str, now: datetime | None = None) -> dict[str, Any]:
        current = now or self._now()
        with self._lock:
            data = self._read_unlocked()
            previous = self._snapshot(data, current)
            timestamp = current.isoformat()
            if not data.get("first_interaction_at"):
                data["first_interaction_at"] = timestamp
            data["last_interaction_at"] = timestamp
            # Routine memory stores bounded metadata, never the owner's raw words.
            data.pop("last_command_preview", None)
            data["total_interactions"] = int(data.get("total_interactions") or 0) + 1
            observations = list(data.get("routine_observations") or [])
            local = current.astimezone(ZoneInfo("Asia/Bangkok"))
            observations.append({
                "date": local.date().isoformat(),
                "weekday": local.weekday(),
                "hour": local.hour,
                "category": self.activity_category(command),
            })
            data["routine_observations"] = observations[-500:]
            self._write_unlocked(data)
        return {
            **previous,
            "recorded_at": timestamp,
            "total_interactions": data["total_interactions"],
            "observed_routine": self._routine_snapshot(data),
        }

    def _read_unlocked(self) -> dict[str, Any]:
        try:
            value = json.loads(self.path.read_text("utf-8"))
            return value if isinstance(value, dict) else {}
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return {}

    def _write_unlocked(self, data: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
        os.chmod(temporary, 0o600)
        temporary.replace(self.path)

    @staticmethod
    def _snapshot(data: dict[str, Any], now: datetime) -> dict[str, Any]:
        raw = str(data.get("last_interaction_at") or "")
        try:
            last = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if last.tzinfo is None:
                last = last.replace(tzinfo=timezone.utc)
            away_seconds = max(0, int((now - last.astimezone(timezone.utc)).total_seconds()))
        except ValueError:
            last = None
            away_seconds = None
        return {
            "has_previous_interaction": last is not None,
            "last_interaction_at": last.isoformat() if last else None,
            "away_seconds": away_seconds,
            "away_human": OwnerActivityStore.duration_label(away_seconds),
            "first_interaction_at": data.get("first_interaction_at"),
            "total_interactions": int(data.get("total_interactions") or 0),
            "observed_routine": OwnerActivityStore._routine_snapshot(data),
        }

    @staticmethod
    def activity_category(command: str) -> str:
        import re

        text = " ".join(str(command or "").lower().split())
        categories = (
            ("coding", r"(?:code|โค้ด|โปรเจกต์|project|debug|บั๊ก|github|vscode)"),
            ("research", r"(?:ค้น|หา(?:ข้อมูล|เรื่อง)|google|เว็บ|วิจัย|research|สรุปข้อมูล)"),
            ("music", r"(?:เพลง|youtube|ดนตรี|music|เปิดคลิป|เล่นคลิป)"),
            ("planning", r"(?:เตือน|นัด|แพลน|แผน|ตาราง|งานวันนี้|todo|calendar)"),
            ("system_control", r"(?:เปิด|ปิด|ลดเสียง|เพิ่มเสียง|แบต|กล้อง|ไมค์|หน้าจอ)"),
            ("conversation", r"(?:คุย|เป็นไง|คิดว่า|รู้สึก|เหงา|สวัสดี|ขอบคุณ|นีว่า)"),
        )
        for name, pattern in categories:
            if re.search(pattern, text, re.IGNORECASE):
                return name
        return "other"

    @staticmethod
    def _routine_snapshot(data: dict[str, Any]) -> dict[str, Any]:
        observations = [item for item in (data.get("routine_observations") or []) if isinstance(item, dict)]
        category_counts = Counter(str(item.get("category") or "other") for item in observations)
        category_days: dict[str, set[str]] = {}
        for item in observations:
            category_days.setdefault(str(item.get("category") or "other"), set()).add(str(item.get("date") or ""))
        frequent = [
            {"category": category, "count": count, "active_days": len(category_days.get(category, set()))}
            for category, count in category_counts.most_common()
            if category != "other" and count >= 3 and len(category_days.get(category, set())) >= 2
        ][:5]
        hour_counts = Counter(int(item["hour"]) for item in observations if isinstance(item.get("hour"), int))
        return {
            "evidence_count": len(observations),
            "frequent_categories": frequent,
            "common_interaction_hours": [hour for hour, count in hour_counts.most_common(3) if count >= 3],
            "basis": "เวลาที่ไอซ์คุยกับนีว่า ไม่ใช่หลักฐานยืนยันกิจกรรมนอกเครื่อง",
        }

    def clear_routine(self) -> dict[str, Any]:
        with self._lock:
            data = self._read_unlocked()
            data.pop("routine_observations", None)
            data.pop("last_command_preview", None)
            self._write_unlocked(data)
        return self._snapshot(data, self._now())

    @staticmethod
    def duration_label(seconds: int | None) -> str:
        if seconds is None:
            return "ยังไม่มีประวัติการคุยก่อนหน้านี้"
        if seconds < 60:
            return "ไม่ถึง 1 นาที"
        minutes = seconds // 60
        if minutes < 60:
            return f"{minutes} นาที"
        hours, remaining_minutes = divmod(minutes, 60)
        if hours < 24:
            return f"{hours} ชั่วโมง" + (f" {remaining_minutes} นาที" if remaining_minutes else "")
        days, remaining_hours = divmod(hours, 24)
        return f"{days} วัน" + (f" {remaining_hours} ชั่วโมง" if remaining_hours else "")
