import importlib
from pathlib import Path

import app


def test_app_modules_import_cleanly():
    failures = []
    app_root = Path(app.__file__).parent

    for file in app_root.rglob("*.py"):
        module_name = ".".join(
            (
                app.__name__,
                *file.relative_to(app_root).with_suffix("").parts,
            )
        )
        if module_name.endswith(".__init__"):
            module_name = module_name[: -len(".__init__")]
        try:
            importlib.import_module(module_name)
        except Exception as exc:
            failures.append(f"{module_name}: {type(exc).__name__}: {exc}")

    assert failures == []
