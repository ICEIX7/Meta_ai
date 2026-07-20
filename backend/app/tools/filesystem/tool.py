from pathlib import Path

from app.tools.base import Tool


class FilesystemTool(Tool):

    name = "filesystem"

    capability = "filesystem"

    description = "Read, write, and list local files"

    schema = {
        "required": [
            "action",
        ],
    }

    async def execute(
        self,
        arguments: dict,
    ):

        action = arguments.get("action")

        if action == "read":
            return self._read(arguments)

        if action == "write":
            return self._write(arguments)

        if action == "list":
            return self._list(arguments)

        if action == "exists":
            return self._exists(arguments)

        raise ValueError(f"Unknown filesystem action: {action}")

    def _path(
        self,
        arguments: dict,
    ) -> Path:

        path = arguments.get("path")

        if not path:
            raise ValueError("Missing required argument: path")

        return Path(path).expanduser()

    def _read(
        self,
        arguments: dict,
    ) -> dict:

        path = self._path(arguments)

        return {
            "path": str(path),
            "content": path.read_text(),
        }

    def _write(
        self,
        arguments: dict,
    ) -> dict:

        path = self._path(arguments)

        content = arguments.get("content")

        if content is None:
            raise ValueError("Missing required argument: content")

        path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        path.write_text(content)

        return {
            "path": str(path),
            "bytes": len(content.encode()),
        }

    def _list(
        self,
        arguments: dict,
    ) -> dict:

        path = self._path(arguments)

        return {
            "path": str(path),
            "entries": sorted(
                item.name for item in path.iterdir()
            ),
        }

    def _exists(
        self,
        arguments: dict,
    ) -> dict:

        path = self._path(arguments)

        return {
            "path": str(path),
            "exists": path.exists(),
        }
