import pytest

from app.memory import service as memory_module
from app.memory.repository import MemoryRepository
from app.runtime.intelligence import intelligence_store


@pytest.fixture(autouse=True)
def isolated_test_memory(monkeypatch, tmp_path):
    """Tests must never persist example objectives into the owner's memory."""
    monkeypatch.setattr(memory_module, "memory_repository", MemoryRepository())
    monkeypatch.setattr(intelligence_store, "db_path", tmp_path / "test-intelligence.sqlite3")
    intelligence_store._init_db()
    from app.executor.safety import effect_ledger
    monkeypatch.setattr(effect_ledger, "path", tmp_path / "test-effect-receipts.sqlite3")
    from app.editor.service import editor_context_service
    monkeypatch.setattr(editor_context_service, "token_path", tmp_path / "editor-token")
    from app.config.settings import settings
    monkeypatch.setattr(settings, 'niva_state_directory', str(tmp_path / 'state'))
    # Provider tests choose their own policy instead of inheriting the owner's .env.
    monkeypatch.setattr(settings, 'local_models_only', False)
    monkeypatch.setattr(settings, 'desktop_cloud_text_only', False)
    monkeypatch.setattr(settings, 'desktop_cloud_provider', 'openai')
    monkeypatch.setattr(settings, 'voice_local_only', False)
    monkeypatch.setattr(settings, 'local_asr_pair_enabled', False)
    monkeypatch.setattr(settings, 'mlx_asr_enabled', False)
