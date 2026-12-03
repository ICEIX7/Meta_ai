from app.config.settings import settings
from app.llm.task_router import apply_task_profile, supports_vision
from app.memory.retrieval import LocalReranker
from app.memory.retrieval import MultilingualEmbeddingService


def test_code_specialist_is_opt_in_and_keeps_general_smart_model(monkeypatch):
    monkeypatch.setattr(settings, "coding_provider", "ollama")
    monkeypatch.setattr(settings, "coding_model", "test-coder:7b")
    monkeypatch.setattr(settings, "ollama_model", "original")
    monkeypatch.setattr(settings, "llm_provider", "typhoon")
    monkeypatch.setattr(settings, "llm_profile", "fast")
    original = settings.ollama_smart_model
    assert apply_task_profile("coding_task", "แก้โค้ด") == "custom"
    assert settings.ollama_model == "test-coder:7b"
    assert settings.ollama_smart_model == original


def test_qwen3_vision_detected_without_treating_coder_as_vision():
    assert supports_vision("ollama", "qwen3-vl:2b")
    assert not supports_vision("ollama", "qwen3-coder:30b")


def test_disabled_reranker_never_loads(monkeypatch):
    monkeypatch.setattr(settings, "retrieval_reranker_model", "")
    ranker = LocalReranker()
    assert ranker.scores("query", ["doc"]) is None
    assert not ranker._attempted


def test_reranker_bounds_candidates_and_text_and_rejects_nonfinite(monkeypatch):
    monkeypatch.setattr(settings, "retrieval_reranker_model", "local-test")
    monkeypatch.setattr(settings, "retrieval_candidate_limit", 2)
    ranker = LocalReranker()
    ranker._attempted = True
    class Fake:
        def predict(self, pairs, batch_size):
            assert len(pairs) == 2
            assert len(pairs[0][0]) <= 2000 and len(pairs[0][1]) <= 4000
            return [float("nan"), 0.5]
    ranker._model = Fake()
    assert ranker.scores("q" * 5000, ["d" * 8000] * 3) is None


def test_reranker_inference_failure_falls_back(monkeypatch):
    monkeypatch.setattr(settings, "retrieval_reranker_model", "local-test")
    ranker = LocalReranker()
    ranker._attempted = True
    class Fake:
        def predict(self, *args, **kwargs):
            raise RuntimeError("out of memory")
    ranker._model = Fake()
    assert ranker.scores("query", ["doc"]) is None


def test_model_load_is_local_only_without_remote_code(monkeypatch):
    import sys
    from types import SimpleNamespace
    monkeypatch.setattr(settings, "retrieval_reranker_model", "local-test")
    calls = []
    def constructor(name, **kwargs):
        calls.append(kwargs)
        raise OSError("not cached")
    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(CrossEncoder=constructor))
    ranker = LocalReranker()
    assert ranker.scores("query", ["doc"]) is None
    assert calls[0]["local_files_only"] is True
    assert calls[0]["trust_remote_code"] is False
    assert ranker.scores("query", ["doc"]) is None
    assert len(calls) == 1


def test_embedding_failure_falls_back_without_mixing_vector_dimensions(monkeypatch):
    monkeypatch.setattr(settings, "memory_embedding_provider", "local")
    service = MultilingualEmbeddingService()
    class Fake:
        def encode(self, value, **kwargs):
            if value == "left":
                return [0.5, 0.5]
            raise RuntimeError("out of memory")
    service._model = Fake()
    assert service.similarity("left", "right") == 0.0
    assert service._model is None
