from pathlib import Path

from app.config.settings import settings
from app.memory.service import memory_service
from app.tools.base import Tool


class KnowledgeTool(Tool):
    name = "knowledge"
    capability = "knowledge_search"
    description = "Search NIVA memory and readable personal/workspace documents"
    schema = {"type": "object", "required": ["action", "query"], "properties": {
        "action": {"const": "search"}, "query": {"type": "string"}, "path": {"type": "string"},
        "limit": {"type": "integer"},
    }}

    async def execute(self, arguments: dict):
        if arguments.get("action") != "search":
            raise ValueError(f"Unknown knowledge action: {arguments.get('action')}")
        query = str(arguments.get("query") or "").strip().lower()
        if not query:
            raise ValueError("Search query is required")
        limit = min(20, max(1, int(arguments.get("limit") or 8)))
        root = Path(arguments.get("path") or settings.project_workspace_path or Path.cwd()).expanduser().resolve()
        results = [
            {"source": "memory", "id": item.id, "text": item.content, "memory_type": item.memory_type}
            for item in memory_service.relevant(query, limit=limit, project=str(root))
        ]
        allowed = {".md", ".txt", ".py", ".ts", ".tsx", ".js", ".json", ".yaml", ".yml"}
        if root.exists() and root.is_dir():
            for path in root.rglob("*"):
                if len(results) >= limit or not path.is_file() or path.suffix.lower() not in allowed:
                    continue
                if any(part.startswith(".") or part in {"node_modules", ".venv"} for part in path.relative_to(root).parts):
                    continue
                try:
                    text = path.read_text(encoding="utf-8", errors="ignore")[:200_000]
                except OSError:
                    continue
                offset = text.lower().find(query)
                if offset >= 0:
                    results.append({"source": "file", "path": str(path), "excerpt": text[max(0, offset - 160):offset + len(query) + 320]})
        return results[:limit]


knowledge_tool = KnowledgeTool()
