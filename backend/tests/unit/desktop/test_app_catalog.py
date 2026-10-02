from app.desktop.app_catalog import AppCatalog


def test_app_catalog_resolves_thai_alias():
    result = AppCatalog().resolve("วีเอสโค้ด")

    assert result == {
        "app": "Visual Studio Code",
        "confidence": 1.0,
        "matched_by": "alias",
    }


def test_app_catalog_fuzzy_matches_installed_app(monkeypatch):
    catalog = AppCatalog()
    monkeypatch.setattr(catalog, "installed", lambda: ("Google Chrome", "Visual Studio Code"))

    result = catalog.resolve("Google Chome")

    assert result["app"] == "Google Chrome"
    assert result["confidence"] >= 0.8
