from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from functools import lru_cache

from app.config.settings import settings


TOPIC_MARKERS = {
    "battery": ("แบต", "ชาร์จ", "สายชาร์จ", "battery", "charger"),
    "weather": ("อากาศ", "ฝน", "พายุ", "อุณหภูมิ", "weather", "rain", "storm"),
    "relationship": ("แฟน", "ความรัก", "ชอบเขา", "คนรัก", "relationship", "girlfriend", "boyfriend"),
    "music": ("เพลง", "youtube", "spotify", "music"),
    "coding": ("โค้ด", "โปรแกรม", "github", "vscode", "code", "bug"),
    "calendar": ("ปฏิทิน", "นัด", "แพลน", "calendar", "schedule"),
    "device": ("เครื่องร้อน", "cpu", "gpu", "ram", "อุณหภูมิเครื่อง", "mac"),
}


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())


def tokens(value: str) -> list[str]:
    normalized = normalize_text(value)
    words = re.findall(r"[a-z0-9_]+|[\u0E00-\u0E7F]+", normalized, re.IGNORECASE)
    thai_chars = [char for char in normalized if "\u0e00" <= char <= "\u0e7f"]
    thai_bigrams = ["".join(thai_chars[index:index + 2]) for index in range(len(thai_chars) - 1)]
    return words + thai_bigrams


def detect_topic(value: str) -> str:
    lowered = normalize_text(value)
    scores = {
        topic: sum(1 for marker in markers if marker in lowered)
        for topic, markers in TOPIC_MARKERS.items()
    }
    topic, score = max(scores.items(), key=lambda item: item[1], default=("general", 0))
    return topic if score else "general"


def topic_compatible(query_topic: str, memory_topic: str, memory_type: str) -> bool:
    if memory_type in {"profile", "preference"}:
        return True
    if query_topic == "general" or memory_topic == "general":
        return True
    return query_topic == memory_topic


class MultilingualEmbeddingService:
    """Optional sentence-transformer embeddings with a Thai-safe local fallback."""

    def __init__(self):
        self._model = None
        if settings.memory_embedding_provider == "sentence_transformers":
            try:
                from sentence_transformers import SentenceTransformer
                self._model = SentenceTransformer(settings.memory_embedding_model, local_files_only=True, trust_remote_code=False)
            except (ImportError, OSError, ValueError, TypeError):
                self._model = None

    @lru_cache(maxsize=2048)
    def embed(self, value: str) -> tuple[float, ...]:
        if self._model is not None:
            try:
                vector = self._model.encode(value, normalize_embeddings=True)
                result = tuple(float(item) for item in vector)
                if result and all(math.isfinite(item) for item in result):
                    return result
            except (ValueError, TypeError, RuntimeError):
                pass
            self._model = None
            self.embed.cache_clear()
        return self._hashed_embedding(value)

    def similarity(self, left: str, right: str) -> float:
        a = self.embed(normalize_text(left))
        b = self.embed(normalize_text(right))
        if len(a) != len(b):
            return 0.0
        return max(0.0, sum(x * y for x, y in zip(a, b)))

    def _hashed_embedding(self, value: str) -> tuple[float, ...]:
        dimensions = max(64, settings.memory_embedding_dimensions)
        vector = [0.0] * dimensions
        normalized = f" {normalize_text(value)} "
        features = tokens(normalized)
        features.extend(normalized[index:index + 3] for index in range(max(0, len(normalized) - 2)))
        for feature in features:
            digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest, "big") % dimensions
            vector[index] += -1.0 if digest[0] & 1 else 1.0
        norm = math.sqrt(sum(item * item for item in vector)) or 1.0
        return tuple(item / norm for item in vector)


class LocalReranker:
    """Bounded, opt-in cross-encoder ranking without downloads or remote code."""

    def __init__(self):
        self._model = None
        self._attempted = False

    def scores(self, query: str, documents: list[str]) -> list[float] | None:
        if not settings.retrieval_reranker_model or not documents:
            return None
        if not self._attempted:
            self._attempted = True
            try:
                from sentence_transformers import CrossEncoder
                self._model = CrossEncoder(settings.retrieval_reranker_model, local_files_only=True, trust_remote_code=False, max_length=512)
            except (ImportError, OSError, ValueError, TypeError):
                return None
        if self._model is None:
            return None
        try:
            bounded = documents[:settings.retrieval_candidate_limit]
            scores = [float(value) for value in self._model.predict([(query[:2000], doc[:4000]) for doc in bounded], batch_size=4)]
            return scores if len(scores) == len(bounded) and all(math.isfinite(score) for score in scores) else None
        except (ValueError, TypeError, RuntimeError):
            return None


reranker = LocalReranker()


def keyword_score(query: str, document: str) -> float:
    query_terms = Counter(tokens(query))
    document_terms = Counter(tokens(document))
    if not query_terms:
        return 0.0
    matched = sum(min(count, document_terms.get(term, 0)) for term, count in query_terms.items())
    return matched / sum(query_terms.values())


embedding_service = MultilingualEmbeddingService()
