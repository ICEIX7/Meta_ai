from app.config.settings import settings
from app.memory.models import MemoryMessage, MemoryType
from app.memory.policy import memory_policy
from app.memory.repository import memory_repository
from app.memory.retrieval import (
    detect_topic,
    embedding_service,
    reranker,
    keyword_score,
    normalize_text,
    topic_compatible,
)
from datetime import UTC, datetime, timedelta


class MemoryService:

    def add_user(
        self,
        content: str,
    ):

        memory_repository.add(
            MemoryMessage(
                role="user",
                content=content,
            )
        )

    def add_assistant(
        self,
        content: str,
    ):

        memory_repository.add(
            MemoryMessage(
                role="assistant",
                content=content,
            )
        )

    def history(
        self,
    ):

        return memory_repository.history()

    def clear(
        self,
    ):

        memory_repository.clear()

    def recent(
        self,
        limit: int = 10,
    ):

        return memory_policy.recent(
            self.history(),
            limit,
        )

    def remember(
        self,
        content: str,
        tags: list[str] | None = None,
        metadata: dict | None = None,
        memory_type: MemoryType | str | None = None,
        ttl_minutes: int | None = None,
    ):
        normalized = content.strip()
        if not normalized:
            raise ValueError("Memory content cannot be empty")
        enriched = dict(metadata or {})
        resolved_type = str(memory_type or enriched.get("memory_type") or MemoryType.NOTE)
        if resolved_type not in {item.value for item in MemoryType}:
            raise ValueError(f"Unknown memory type: {resolved_type}")
        enriched["memory_type"] = resolved_type
        enriched.setdefault("source", "unspecified")
        enriched.setdefault("recorded_at", datetime.now(UTC).isoformat())
        enriched.setdefault("verified", False)
        enriched.setdefault("topic", detect_topic(normalized))
        if resolved_type == MemoryType.TEMPORARY:
            ttl = ttl_minutes or settings.memory_temporary_ttl_minutes
            enriched.setdefault("expires_at", (datetime.now(UTC) + timedelta(minutes=ttl)).isoformat())
        return memory_repository.remember(
            normalized,
            tags or [],
            enriched,
        )

    def remember_profile(self, content: str, **metadata):
        return self.remember(content, metadata=metadata, memory_type=MemoryType.PROFILE)

    def remember_preference(self, content: str, **metadata):
        return self.remember(content, metadata=metadata, memory_type=MemoryType.PREFERENCE)

    def remember_task(self, content: str, **metadata):
        return self.remember(content, metadata=metadata, memory_type=MemoryType.TASK)

    def remember_episode(self, content: str, **metadata):
        return self.remember(content, metadata=metadata, memory_type=MemoryType.EPISODIC)

    def remember_temporary(self, content: str, ttl_minutes: int | None = None, **metadata):
        return self.remember(
            content,
            metadata=metadata,
            memory_type=MemoryType.TEMPORARY,
            ttl_minutes=ttl_minutes,
        )

    def long_term(
        self,
    ):
        memory_repository.prune_expired()
        return memory_repository.long_term()

    def list_by_type(self, memory_type: MemoryType | str):
        resolved = str(memory_type)
        memory_repository.prune_expired()
        return [item for item in memory_repository.long_term() if item.memory_type == resolved]

    def search(
        self,
        query: str,
    ):

        return memory_repository.search(query)

    def relevant(self, query: str, limit: int | None = None, project: str | None = None):
        """Hybrid multilingual retrieval with expiry, topic gating and reranking."""
        normalized_query = normalize_text(query)
        if not normalized_query:
            return []
        limit = limit or settings.memory_max_context_items
        query_topic = detect_topic(normalized_query)
        ranked = []
        now = datetime.now(UTC)
        for memory in memory_repository.long_term():
            if self._expired(memory.metadata.get("expires_at"), now):
                continue
            memory_topic = str(memory.metadata.get("topic") or detect_topic(memory.content))
            memory_project = str(memory.metadata.get("project") or "")
            if memory_project and project and memory_project != project:
                continue
            if memory_project and not project and memory.memory_type in {"task", "episodic", "temporary"}:
                continue
            if settings.memory_topic_gate_enabled and not topic_compatible(
                query_topic, memory_topic, memory.memory_type
            ):
                continue
            document = " ".join([memory.content, *memory.tags])
            lexical = keyword_score(normalized_query, document)
            semantic = embedding_service.similarity(normalized_query, document)
            exact = 1.0 if normalized_query in normalize_text(document) else 0.0
            type_bonus = 0.16 if memory.memory_type in {"profile", "preference"} else 0.0
            topic_bonus = 0.50 if query_topic != "general" and query_topic == memory_topic else 0.0
            rerank = min(1.0, exact + type_bonus + topic_bonus)
            score = (
                lexical * settings.memory_keyword_weight
                + semantic * settings.memory_semantic_weight
                + rerank * settings.memory_rerank_weight
            ) * max(0.1, min(1.0, memory.confidence))
            if score < settings.memory_min_relevance:
                continue
            ranked.append((score, memory))
        ranked.sort(key=lambda item: (item[0], item[1].id), reverse=True)
        candidates = ranked[:settings.retrieval_candidate_limit]
        scores = reranker.scores(normalized_query, [memory.content for _, memory in candidates])
        if scores is not None:
            candidates = [item for _, item in sorted(zip(scores, candidates), key=lambda pair: pair[0], reverse=True)]
            result = [memory for _, memory in candidates[:limit]]
            memory_repository.touch([item.id for item in result])
            return result
        result = [memory for _, memory in ranked[:limit]]
        memory_repository.touch([item.id for item in result])
        return result

    @staticmethod
    def _expired(expires_at, now: datetime) -> bool:
        if not expires_at:
            return False
        try:
            parsed = datetime.fromisoformat(str(expires_at))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=UTC)
            return parsed <= now
        except ValueError:
            return False

    def clear_long_term(
        self,
    ):

        memory_repository.clear_long_term()

    def update_long_term(self, memory_id: int, content: str, tags: list[str] | None = None):
        normalized = content.strip()
        if not normalized:
            raise ValueError("Memory content cannot be empty")
        return memory_repository.update_long_term(memory_id, normalized, tags)

    def delete_long_term(self, memory_id: int) -> bool:
        return memory_repository.delete_long_term(memory_id)


memory_service = MemoryService()
