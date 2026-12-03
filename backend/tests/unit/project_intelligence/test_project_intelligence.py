import json

from app.project_intelligence.service import ProjectIntelligenceService


def test_project_index_maps_symbols_imports_and_skips_secrets(tmp_path):
    (tmp_path / "app").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "app" / "service.py").write_text("import json\n\nclass Service:\n    def run(self):\n        return json.dumps({})\n")
    (tmp_path / "tests" / "test_service.py").write_text("from app.service import Service\n\ndef test_run():\n    assert Service().run()\n")
    (tmp_path / ".env").write_text("SECRET=do-not-index")

    service = ProjectIntelligenceService(tmp_path)
    index = service.index()

    paths = {item["path"] for item in index["files"]}
    assert ".env" not in paths
    assert "app/service.py" in paths
    assert service.symbols("Service")[0]["name"] == "Service"
    assert service.dependencies("app/service.py")["imported_by"] == ["tests/test_service.py"]
    assert json.loads((tmp_path / ".niva/project-index.json").read_text())["summary"]["file_count"] == 2


def test_review_evidence_balances_modules_and_never_claims_completion(tmp_path):
    for module in ["api", "ui", "device"]:
        (tmp_path / module).mkdir()
        (tmp_path / module / "main.py").write_text("def run():\n    return 1\n")
    (tmp_path / ".env").write_text("SECRET=hidden")
    service = ProjectIntelligenceService(tmp_path)
    service.index(persist=False)
    result = service.review_evidence()
    assert set(result["modules"]) == {"api", "ui", "device"}
    assert result["coverage"]["sampled_files"] == 3
    assert result["checks_run"] == []
    assert result["completion"].startswith("unknown")
    assert "hidden" not in str(result)


def test_project_context_and_impact_are_workspace_scoped(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "billing.ts").write_text("export function charge(total: number) { return total }\n")
    (tmp_path / "src" / "checkout.ts").write_text("import { charge } from './billing'\ncharge(10)\n")
    service = ProjectIntelligenceService(tmp_path)
    service.index(persist=False)

    assert service.context("charge")["relevant_files"]
    impact = service.impact("src/billing.ts")
    assert impact["direct_importers"] == ["src/checkout.ts"]


def test_dependency_graph_resolves_local_imports(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "billing.ts").write_text("export const total = 1\n")
    (tmp_path / "src" / "checkout.ts").write_text("import { total } from './billing'\n")
    service = ProjectIntelligenceService(tmp_path)
    service.index(persist=False)

    graph = service.dependency_graph()

    assert {item["id"] for item in graph["nodes"]} == {"src/billing.ts", "src/checkout.ts"}
    assert graph["edges"] == [{"source": "src/checkout.ts", "target": "src/billing.ts", "import": "./billing"}]


def test_architecture_summarizes_modules_entry_points_and_tests(tmp_path):
    (tmp_path / "frontend").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "package.json").write_text('{"scripts":{"test":"node --test"}}')
    (tmp_path / "frontend" / "main.tsx").write_text("export const App = () => null\n")
    (tmp_path / "tests" / "app.test.ts").write_text("export const ok = true\n")
    service = ProjectIntelligenceService(tmp_path)
    service.index(persist=False)

    architecture = service.architecture()

    assert architecture["project_name"] == tmp_path.name
    assert "package.json" in architecture["manifests"]
    assert "frontend/main.tsx" in architecture["entry_points"]
    assert "tests/app.test.ts" in architecture["test_files"]
    assert {item["path"] for item in architecture["modules"]} >= {"frontend", "tests"}


def test_index_understands_platformio_firmware_and_skips_internal_or_secret_files(tmp_path):
    firmware = tmp_path / "firmware" / "device"
    firmware.mkdir(parents=True)
    (firmware / "platformio.ini").write_text("[env:esp32]\nplatform = espressif32\n")
    (firmware / "src").mkdir()
    (firmware / "src" / "main.cpp").write_text("void setup() {}\nvoid loop() {}\n")
    (tmp_path / ".niva").mkdir()
    (tmp_path / ".niva" / "project-session.json").write_text("{}")
    (tmp_path / "serviceAccountKey.json").write_text('{"private_key":"secret"}')
    service = ProjectIntelligenceService(tmp_path)

    index = service.index(persist=False)
    paths = {item["path"] for item in index["files"]}
    architecture = service.architecture()

    assert "firmware/device/src/main.cpp" in paths
    assert ".niva/project-session.json" not in paths
    assert "serviceAccountKey.json" not in paths
    assert any(item["framework"] == "platformio" for item in architecture["adapters"])


def test_code_health_skips_lock_files_and_reports_static_evidence(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "used.py").write_text("def used():\n    return 1\n")
    (tmp_path / "src" / "unused.py").write_text("def lonely_helper():\n    return 2\n")
    (tmp_path / "src" / "broken.py").write_text("def broken(:\n    pass\n")
    (tmp_path / "package-lock.json").write_text('{"packages": {"punycode": "old"}}')
    service = ProjectIntelligenceService(tmp_path)

    index = service.index(persist=False)
    health = service.code_health()

    assert "package-lock.json" not in {item["path"] for item in index["files"]}
    assert any(item["symbol"] == "lonely_helper" for item in health["possibly_unused_symbols"])
    assert health["diagnostics"][0]["path"] == "src/broken.py"
    assert "dynamic import" in health["limitations"]


def test_broad_thai_context_contains_actual_overview_and_balanced_modules(tmp_path):
    (tmp_path / "README.md").write_text("# Farm controller\nControls irrigation and sensor readings.\n")
    for module in ["api", "device", "web"]:
        (tmp_path / module).mkdir()
        (tmp_path / module / "main.py").write_text(f"def start_{module}():\n    return 'running'\n")
    service = ProjectIntelligenceService(tmp_path)
    result = service.context("โปรเจกต์นี้ทำอะไรและควรแก้อะไรต่อ")
    assert "Controls irrigation" in str(result["source_excerpts"])
    assert {item["path"] for item in result["source_excerpts"]} >= {
        "README.md", "api/main.py", "device/main.py", "web/main.py"}
    assert result["coverage"]["indexed_files"] == 4
    assert result["coverage"]["complete_files_read"] == 4
    assert not (tmp_path / ".niva").exists()


def test_index_refreshes_after_edit_add_delete_without_persisting(tmp_path):
    source = tmp_path / "main.py"
    source.write_text("def old_name():\n    return 1\n")
    service = ProjectIntelligenceService(tmp_path)
    service.index(persist=False)
    source.write_text("def fresh_implementation():\n    return 1234\n")
    (tmp_path / "extra.py").write_text("def extra():\n    return 2\n")
    assert service.symbols("fresh_implementation")
    assert not service.symbols("old_name")
    assert service.status()["summary"]["file_count"] == 2
    source.unlink()
    assert not service.symbols("fresh_implementation")
    assert service.architecture()["summary"]["file_count"] == 1
    assert not (tmp_path / ".niva").exists()


def test_thai_audio_query_retrieves_english_source_and_direct_callers(tmp_path):
    (tmp_path / "speech.py").write_text("def transcribe_audio():\n    return 'heard'\n")
    (tmp_path / "main.py").write_text("from speech import transcribe_audio\n")
    service = ProjectIntelligenceService(tmp_path)
    result = service.context("ระบบเสียงทำงานยังไง")
    assert any(item["path"] == "speech.py" for item in result["matches"])
    assert {edge["source"] for edge in result["relationships"]} == {"main.py"}


def test_prunes_virtual_environments_and_symlinks(tmp_path):
    (tmp_path / "main.py").write_text("value = 1\n")
    for directory in [".venv-native-audio", "node_modules", ".aws"]:
        (tmp_path / directory).mkdir()
        (tmp_path / directory / "private.py").write_text("excluded_sentinel = 1\n")
    (tmp_path / "alias.py").symlink_to(tmp_path / "main.py")
    service = ProjectIntelligenceService(tmp_path)
    assert [item["path"] for item in service.index(persist=False)["files"]] == ["main.py"]


def test_context_rechecks_safety_after_file_becomes_symlink(tmp_path):
    (tmp_path / "main.py").write_text("public = 1\n")
    secret = tmp_path / ".env"
    secret.write_text("secret_marker=never_share")
    service = ProjectIntelligenceService(tmp_path)
    service.index(persist=False)
    (tmp_path / "main.py").unlink()
    (tmp_path / "main.py").symlink_to(secret)
    assert "never_share" not in str(service.context("secret_marker"))


def test_context_reports_truncation_and_enforces_source_budget(tmp_path):
    for number in range(25):
        (tmp_path / f"module_{number}.py").write_text("# context evidence\n" * 1000)
    result = ProjectIntelligenceService(tmp_path).context("context", limit=10000)
    assert len(result["relevant_files"]) <= 20
    assert sum(len(item["content"]) for item in result["source_excerpts"]) <= 16000
    assert result["coverage"]["complete_files_read"] == 0
    assert result["coverage"]["indexed_files"] == 25


def test_python_imports_resolve_nested_monorepo_package_roots(tmp_path):
    package = tmp_path / "backend" / "app"
    package.mkdir(parents=True)
    (package / "main.py").write_text("from app.service import process\n")
    (package / "service.py").write_text("def process():\n    return 1\n")
    service = ProjectIntelligenceService(tmp_path)
    assert service.dependencies("backend/app/service.py")["imported_by"] == ["backend/app/main.py"]


def test_indexes_common_frontend_firmware_and_manifest_formats(tmp_path):
    names = ["Panel.vue", "App.svelte", "main.dart", "App.kt", "main.cs", "schema.sql",
             "requirements.txt", "go.mod", "CMakeLists.txt", "Makefile"]
    for name in names:
        (tmp_path / name).write_text("source evidence\n")
    index = ProjectIntelligenceService(tmp_path).index(persist=False)
    assert {item["path"] for item in index["files"]} == set(names)
