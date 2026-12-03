from __future__ import annotations

import json
import os
import threading
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.checkpoints.models import CheckpointStatus, ExecutionCheckpoint
from app.executor.models import ExecutorResult
from app.planner.models import Plan


class CheckpointStore:

    def __init__(
        self,
        path: str | Path | None = None,
    ):
        self._checkpoints: dict[str, ExecutionCheckpoint] = {}
        self._path = Path(path).expanduser() if path else None
        self._lock = threading.RLock()
        self._load()

    def create(
        self,
        plan: Plan,
        metadata: dict | None = None,
    ) -> ExecutionCheckpoint:

        checkpoint = ExecutionCheckpoint(
            id=str(uuid4()),
            plan=plan,
            metadata=metadata or {},
        )

        with self._lock:
            self._checkpoints[checkpoint.id] = checkpoint
            self._persist()

        return checkpoint

    def get(
        self,
        checkpoint_id: str,
    ) -> ExecutionCheckpoint | None:

        with self._lock:
            return self._checkpoints.get(checkpoint_id)

    def running(self, checkpoint_id: str) -> ExecutionCheckpoint:
        return self._update(checkpoint_id, CheckpointStatus.RUNNING, None)

    def sync(self, checkpoint_id: str) -> ExecutionCheckpoint:
        """Persist in-place plan status changes made by the executor."""
        with self._lock:
            checkpoint = self._checkpoints[checkpoint_id]
            checkpoint.updated_at = datetime.now(UTC)
            self._persist()
            return checkpoint

    def complete(
        self,
        checkpoint_id: str,
        results: list[ExecutorResult],
    ) -> ExecutionCheckpoint:

        return self._update(
            checkpoint_id,
            CheckpointStatus.COMPLETED,
            results,
        )

    def fail(
        self,
        checkpoint_id: str,
        results: list[ExecutorResult] | None = None,
    ) -> ExecutionCheckpoint:

        return self._update(
            checkpoint_id,
            CheckpointStatus.FAILED,
            results or [],
        )

    def list(
        self,
    ) -> list[ExecutionCheckpoint]:

        with self._lock:
            return list(self._checkpoints.values())

    def clear(
        self,
    ):

        with self._lock:
            self._checkpoints.clear()
            self._persist()

    def _update(
        self,
        checkpoint_id: str,
        status: str,
        results: list[ExecutorResult] | None,
    ) -> ExecutionCheckpoint:

        with self._lock:
            checkpoint = self._checkpoints[checkpoint_id]
            checkpoint.status = status
            if results is not None:
                checkpoint.results = results
            checkpoint.updated_at = datetime.now(UTC)
            self._persist()

        return checkpoint

    def _load(self):
        if not self._path or not self._path.exists():
            return
        try:
            rows = json.loads(self._path.read_text())
            for row in rows if isinstance(rows, list) else []:
                checkpoint = ExecutionCheckpoint.model_validate(row)
                if checkpoint.status == CheckpointStatus.RUNNING:
                    checkpoint.status = CheckpointStatus.NEEDS_ATTENTION
                    checkpoint.metadata["recovered_after_restart"] = True
                self._checkpoints[checkpoint.id] = checkpoint
        except (OSError, ValueError, TypeError):
            # A corrupt journal must not prevent NIVA from starting. Preserve it
            # for diagnosis and begin a clean bounded journal.
            try:
                self._path.replace(self._path.with_suffix(self._path.suffix + ".corrupt"))
            except OSError:
                pass

    def _persist(self):
        if not self._path:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        rows = sorted(self._checkpoints.values(), key=lambda item: item.updated_at, reverse=True)[:128]
        temporary = self._path.with_suffix(self._path.suffix + ".tmp")
        descriptor = os.open(temporary, os.O_CREAT | os.O_TRUNC | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "w") as stream:
            json.dump([item.model_dump(mode="json") for item in rows], stream, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, self._path)


from app.config.settings import settings

checkpoint_store = CheckpointStore(Path(settings.niva_state_directory) / "checkpoints.json")
