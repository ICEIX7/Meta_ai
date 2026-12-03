import json
import sqlite3
from datetime import UTC
from datetime import datetime
from pathlib import Path

from app.config.settings import settings
from app.memory.models import LongTermMemory, MemoryMessage
from app.memory.retrieval import normalize_text


class MemoryRepository:

    def __init__(
        self,
        db_path: str | Path | None = None,
        persistent: bool = False,
    ):

        self._messages: list[MemoryMessage] = []

        self._long_term: list[LongTermMemory] = []

        self._next_long_term_id = 1
        self._persistent = persistent
        self._db_path = self._resolve_db_path(db_path)

        if self._persistent:
            self._init_db()
            self._load_long_term()

    def add(
        self,
        message: MemoryMessage,
    ):

        self._messages.append(message)

    def history(
        self,
    ) -> list[MemoryMessage]:

        return self._messages.copy()

    def clear(
        self,
    ):

        self._messages.clear()

    def remember(
        self,
        content: str,
        tags: list[str] | None = None,
        metadata: dict | None = None,
    ) -> LongTermMemory:
        enriched_metadata = self._enrich_metadata(metadata or {})
        normalized_content = content.strip()
        fingerprint = str(enriched_metadata.get("fingerprint") or normalize_text(normalized_content))
        enriched_metadata["fingerprint"] = fingerprint

        existing = next(
            (
                item for item in reversed(self._long_term)
                if item.account_id == str(enriched_metadata.get("account_id", "local"))
                and item.memory_type == str(enriched_metadata.get("memory_type", "note"))
                and str(item.metadata.get("fingerprint") or normalize_text(item.content)) == fingerprint
            ),
            None,
        )
        if existing is not None:
            updated_metadata = {**existing.metadata, **enriched_metadata, "updated_at": datetime.now(UTC).isoformat()}
            return self._replace(existing.model_copy(update={
                "content": normalized_content,
                "tags": sorted(set([*existing.tags, *(tags or [])])),
                "metadata": updated_metadata,
                "confidence": max(existing.confidence, float(updated_metadata.get("confidence", 1.0))),
            }))

        memory = LongTermMemory(
            id=self._next_long_term_id,
            content=normalized_content,
            tags=tags or [],
            metadata=enriched_metadata,
            account_id=str(enriched_metadata.get("account_id", "local")),
            memory_type=str(enriched_metadata.get("memory_type", "note")),
            confidence=float(enriched_metadata.get("confidence", 1.0)),
            created_at=str(enriched_metadata.get("created_at")),
            last_used_at=enriched_metadata.get("last_used_at"),
        )

        self._next_long_term_id += 1

        self._long_term.append(memory)

        if self._persistent:
            self._persist_memory(memory)

        return memory

    def _replace(self, memory: LongTermMemory) -> LongTermMemory:
        for index, current in enumerate(self._long_term):
            if current.id == memory.id:
                self._long_term[index] = memory
                break
        if self._persistent:
            self._persist_memory(memory)
        return memory

    def long_term(
        self,
    ) -> list[LongTermMemory]:

        return self._long_term.copy()

    def search(
        self,
        query: str,
    ) -> list[LongTermMemory]:

        normalized_query = query.lower()

        return [
            memory
            for memory in self._long_term
            if normalized_query in memory.content.lower()
            or any(normalized_query in tag.lower() for tag in memory.tags)
        ]

    def clear_long_term(
        self,
    ):

        self._long_term.clear()

        self._next_long_term_id = 1

        if self._persistent:
            self._execute("DELETE FROM long_term_memory")

    def update_long_term(
        self,
        memory_id: int,
        content: str,
        tags: list[str] | None = None,
    ) -> LongTermMemory | None:
        for index, memory in enumerate(self._long_term):
            if memory.id != memory_id:
                continue
            updated = memory.model_copy(update={
                "content": content,
                "tags": memory.tags if tags is None else tags,
            })
            self._long_term[index] = updated
            if self._persistent:
                self._persist_memory(updated)
            return updated
        return None

    def delete_long_term(self, memory_id: int) -> bool:
        original_count = len(self._long_term)
        self._long_term = [memory for memory in self._long_term if memory.id != memory_id]
        deleted = len(self._long_term) != original_count
        if deleted and self._persistent:
            self._execute("DELETE FROM long_term_memory WHERE id = ?", (memory_id,))
        return deleted

    def touch(self, memory_ids: list[int]) -> None:
        now = datetime.now(UTC).isoformat()
        targets = set(memory_ids)
        for memory in list(self._long_term):
            if memory.id in targets:
                self._replace(memory.model_copy(update={
                    "last_used_at": now,
                    "metadata": {**memory.metadata, "last_used_at": now},
                }))

    def prune_expired(self, now: datetime | None = None) -> int:
        instant = now or datetime.now(UTC)
        expired = []
        for memory in self._long_term:
            value = memory.metadata.get("expires_at")
            if not value:
                continue
            try:
                parsed = datetime.fromisoformat(str(value))
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=UTC)
                if parsed <= instant:
                    expired.append(memory.id)
            except ValueError:
                continue
        for memory_id in expired:
            self.delete_long_term(memory_id)
        return len(expired)

    def _resolve_db_path(
        self,
        db_path: str | Path | None,
    ) -> Path:
        path = Path(db_path or settings.memory_db_path)
        if path.is_absolute():
            return path
        return Path.cwd() / path

    def _init_db(
        self,
    ):
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._execute(
            """
            CREATE TABLE IF NOT EXISTS long_term_memory (
                id INTEGER PRIMARY KEY,
                content TEXT NOT NULL,
                tags TEXT NOT NULL,
                metadata TEXT NOT NULL
            )
            """
        )

    def _load_long_term(
        self,
    ):
        rows = self._fetch_all(
            "SELECT id, content, tags, metadata FROM long_term_memory ORDER BY id"
        )
        self._long_term = [
            self._memory_from_row(row)
            for row in rows
        ]
        if self._long_term:
            self._next_long_term_id = max(memory.id for memory in self._long_term) + 1

    def _persist_memory(
        self,
        memory: LongTermMemory,
    ):
        self._execute(
            """
            INSERT OR REPLACE INTO long_term_memory (id, content, tags, metadata)
            VALUES (?, ?, ?, ?)
            """,
            (
                memory.id,
                memory.content,
                json.dumps(memory.tags, ensure_ascii=False),
                json.dumps(memory.metadata, ensure_ascii=False),
            ),
        )

    def _memory_from_row(
        self,
        row: sqlite3.Row,
    ) -> LongTermMemory:
        metadata = json.loads(str(row["metadata"] or "{}"))
        return LongTermMemory(
            id=int(row["id"]),
            content=str(row["content"]),
            tags=json.loads(str(row["tags"] or "[]")),
            metadata=metadata,
            account_id=str(metadata.get("account_id", "local")),
            memory_type=str(metadata.get("memory_type", "note")),
            confidence=float(metadata.get("confidence", 1.0)),
            created_at=metadata.get("created_at"),
            last_used_at=metadata.get("last_used_at"),
        )

    def _enrich_metadata(
        self,
        metadata: dict,
    ) -> dict:
        now = datetime.now(UTC).isoformat()
        return {
            "account_id": metadata.get("account_id", "local"),
            "memory_type": metadata.get("memory_type", "note"),
            "confidence": metadata.get("confidence", 1.0),
            "created_at": metadata.get("created_at", now),
            "last_used_at": metadata.get("last_used_at"),
            **metadata,
        }

    def _connect(
        self,
    ) -> sqlite3.Connection:
        connection = sqlite3.connect(self._db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _execute(
        self,
        query: str,
        params: tuple = (),
    ):
        with self._connect() as connection:
            connection.execute(query, params)

    def _fetch_all(
        self,
        query: str,
        params: tuple = (),
    ) -> list[sqlite3.Row]:
        with self._connect() as connection:
            return list(connection.execute(query, params))


memory_repository = MemoryRepository(persistent=True)
