import importlib.util
import json
from pathlib import Path
import sys

import pytest


def setup_module_object():
    path = Path(__file__).resolve().parents[4] / 'scripts' / 'configure-cloud-text.py'
    spec = importlib.util.spec_from_file_location('gemini_setup_test', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def arguments(tmp_path):
    return ['configure', '--provider', 'gemini', '--prompt-key', '--enable', '--user-data', str(tmp_path)]


def test_cancelled_setup_preserves_existing_provider(monkeypatch, tmp_path):
    module = setup_module_object()
    profile = tmp_path / 'cloud-text.json'
    profile.write_text('{"provider":"typhoon"}')
    monkeypatch.setattr(sys, 'argv', arguments(tmp_path))
    monkeypatch.setattr(sys.stdin, 'isatty', lambda: True)
    monkeypatch.setattr('builtins.input', lambda _: 'cancel')
    with pytest.raises(SystemExit, match='Cancelled'):
        module.main()
    assert profile.read_text() == '{"provider":"typhoon"}'


def test_key_is_hidden_and_profile_pins_free_flash(monkeypatch, tmp_path, capsys):
    module = setup_module_object()
    key = 'fake-secret-for-local-tests-only'
    monkeypatch.setattr(sys, 'argv', arguments(tmp_path))
    monkeypatch.setattr(sys.stdin, 'isatty', lambda: True)
    monkeypatch.setattr('builtins.input', lambda _: 'FREE')
    monkeypatch.setattr(module.getpass, 'getpass', lambda _: key)
    module.main()
    path = tmp_path / 'cloud-text.json'
    value = json.loads(path.read_text())
    assert value['provider'] == 'gemini'
    assert value['model'] == 'gemini-3.6-flash'
    assert value['free_tier_confirmed'] is True
    assert value['api_key'] == key
    assert path.stat().st_mode & 0o777 == 0o600
    assert key not in capsys.readouterr().out


def test_groq_setup_requires_free_confirmation_and_pins_qwen(monkeypatch, tmp_path, capsys):
    module = setup_module_object()
    key = 'fake-groq-secret-for-local-tests'
    monkeypatch.setattr(sys, 'argv', ['configure', '--provider', 'groq', '--prompt-key', '--enable',
                                      '--user-data', str(tmp_path)])
    monkeypatch.setattr(sys.stdin, 'isatty', lambda: True)
    monkeypatch.setattr('builtins.input', lambda _: 'FREE')
    monkeypatch.setattr(module.getpass, 'getpass', lambda _: key)
    module.main()
    path = tmp_path / 'cloud-text.json'
    value = json.loads(path.read_text())
    assert value['provider'] == 'groq'
    assert value['model'] == 'qwen/qwen3.8-27b'
    assert value['api_key'] == key
    assert path.stat().st_mode & 0o777 == 0o600
    assert key not in capsys.readouterr().out
