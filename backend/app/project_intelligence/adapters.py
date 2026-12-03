import json
import os
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ProjectAdapter:
    id: str
    language: str
    framework: str
    root: str
    manifests: list[str]
    commands: dict[str, list[str]]
    available: dict[str, bool]

    def dump(self) -> dict[str, Any]:
        return asdict(self)


class ProjectAdapterService:
    """Detect project stacks and expose commands without asking an LLM to guess."""

    def __init__(self, workspace: str | Path):
        self.workspace = Path(workspace).resolve()

    def detect(self) -> list[dict[str, Any]]:
        adapters: list[ProjectAdapter] = []
        for root in self._candidate_roots():
            adapter = self._detect_root(root)
            if adapter:
                adapters.append(adapter)
        return [item.dump() for item in adapters]

    def command(self, task: str, adapter_id: str = "") -> tuple[Path, list[str]]:
        adapters = self.detect()
        if adapter_id:
            adapters = [item for item in adapters if item["id"] == adapter_id]
        for item in adapters:
            command = item["commands"].get(task)
            if command:
                return (self.workspace / item["root"]).resolve(), command
        raise ValueError(f"No project adapter provides task: {task}")

    def lsp_status(self) -> list[dict[str, Any]]:
        servers = {
            "python": ["pyright-langserver", "basedpyright-langserver", "pylsp"],
            "typescript": ["typescript-language-server"],
            "rust": ["rust-analyzer"],
            "go": ["gopls"],
            "java": ["jdtls"],
            "swift": ["sourcekit-lsp"],
            "c_cpp": ["clangd"],
        }
        return [
            {"language": language, "server": next((name for name in names if shutil.which(name)), None),
             "available": any(shutil.which(name) for name in names)}
            for language, names in servers.items()
        ]

    def _candidate_roots(self) -> list[Path]:
        manifests = {
            "package.json", "pyproject.toml", "requirements.txt", "Cargo.toml",
            "go.mod", "pom.xml", "build.gradle", "build.gradle.kts", "Package.swift",
            "CMakeLists.txt", "Makefile", "platformio.ini",
        }
        roots = {self.workspace}
        for directory, directories, names in os.walk(self.workspace, followlinks=False):
            root = Path(directory)
            depth = len(root.relative_to(self.workspace).parts)
            directories[:] = sorted(name for name in directories
                if depth < 3 and not name.startswith(".")
                and name not in {"node_modules", "dist", "build", "coverage", "__pycache__"}
                and not (root / name).is_symlink())
            if any(name in manifests and not (root / name).is_symlink() for name in names):
                roots.add(root)
        return sorted(roots)

    def _detect_root(self, root: Path) -> ProjectAdapter | None:
        relative = root.relative_to(self.workspace).as_posix() or "."
        if (root / "platformio.ini").is_file():
            return self._adapter(
                relative, "c/c++", "platformio", ["platformio.ini"],
                {"build": ["pio", "run"], "test": ["pio", "test"]},
            )
        if (root / "package.json").is_file():
            try:
                package = json.loads((root / "package.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                package = {}
            scripts = package.get("scripts", {}) if isinstance(package, dict) else {}
            deps = {**package.get("dependencies", {}), **package.get("devDependencies", {})} if isinstance(package, dict) else {}
            framework = next((name for name in ("next", "vite", "nuxt", "react", "vue", "svelte") if name in deps), "node")
            manager = "pnpm" if (root / "pnpm-lock.yaml").exists() else "yarn" if (root / "yarn.lock").exists() else "npm"
            prefix = [manager, "run"]
            commands = {task: prefix + [script] for task, script in {
                "test": "test", "lint": "lint", "typecheck": "typecheck", "build": "build",
            }.items() if script in scripts}
            return self._adapter(relative, "typescript/javascript", framework, ["package.json"], commands)
        if (root / "pyproject.toml").is_file() or (root / "requirements.txt").is_file():
            runner = ["uv", "run"] if (root / "uv.lock").exists() else []
            project_text = ""
            for name in ("pyproject.toml", "requirements.txt"):
                try:
                    project_text += (root / name).read_text(encoding="utf-8")
                except OSError:
                    pass
            commands = {"test": runner + ["pytest"]}
            if "ruff" in project_text.casefold() or (root / "ruff.toml").exists():
                commands["lint"] = runner + ["ruff", "check", "."]
            if "mypy" in project_text.casefold() or (root / "mypy.ini").exists():
                commands["typecheck"] = runner + ["mypy", "."]
            return self._adapter(relative, "python", "python", [name for name in ("pyproject.toml", "requirements.txt") if (root / name).exists()], commands)
        choices = (
            ("Cargo.toml", "rust", "cargo", {"test": ["cargo", "test"], "lint": ["cargo", "clippy", "--", "-D", "warnings"], "build": ["cargo", "build"]}),
            ("go.mod", "go", "go", {"test": ["go", "test", "./..."], "lint": ["go", "vet", "./..."], "build": ["go", "build", "./..."]}),
            ("pom.xml", "java", "maven", {"test": ["mvn", "test"], "build": ["mvn", "package", "-DskipTests"]}),
            ("build.gradle", "java", "gradle", {"test": ["./gradlew", "test"], "build": ["./gradlew", "build"]}),
            ("build.gradle.kts", "kotlin", "gradle", {"test": ["./gradlew", "test"], "build": ["./gradlew", "build"]}),
            ("Package.swift", "swift", "swift-package", {"test": ["swift", "test"], "build": ["swift", "build"]}),
            ("CMakeLists.txt", "c/c++", "cmake", {"build": ["cmake", "--build", "build"], "test": ["ctest", "--test-dir", "build"]}),
            ("Makefile", "multi", "make", {"test": ["make", "test"], "build": ["make"]}),
        )
        for manifest, language, framework, commands in choices:
            if (root / manifest).is_file():
                return self._adapter(relative, language, framework, [manifest], commands)
        return None

    def _adapter(self, root: str, language: str, framework: str, manifests: list[str], commands: dict[str, list[str]]) -> ProjectAdapter:
        executables = {command[0] for command in commands.values() if command}
        return ProjectAdapter(
            id=f"{framework}:{root}", language=language, framework=framework, root=root,
            manifests=manifests, commands=commands,
            available={name: bool(shutil.which(name) or (self.workspace / root / name).exists()) for name in executables},
        )
