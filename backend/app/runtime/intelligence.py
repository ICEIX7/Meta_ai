import json
import sqlite3
import uuid
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.config.settings import settings


class IntelligenceStore:
    def __init__(self, db_path: str | Path | None = None):
        self.db_path = Path(db_path or settings.memory_db_path)
        if not self.db_path.is_absolute():
            self.db_path = Path.cwd() / self.db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self):
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _init_db(self):
        with self._connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS workflows (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, trigger TEXT,
                    steps TEXT NOT NULL, created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS knowledge_entities (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL,
                    properties TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS knowledge_edges (
                    id TEXT PRIMARY KEY, source_id TEXT NOT NULL, relation TEXT NOT NULL,
                    target_id TEXT NOT NULL, properties TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS workflow_patterns (
                    signature TEXT PRIMARY KEY, command TEXT NOT NULL,
                    occurrences INTEGER NOT NULL, last_seen_at TEXT NOT NULL,
                    suggested INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS activity_timeline (
                    id TEXT PRIMARY KEY, event_type TEXT NOT NULL,
                    summary TEXT NOT NULL, metadata TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS learned_rules (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL,
                    trigger TEXT NOT NULL UNIQUE, intent TEXT NOT NULL,
                    actions TEXT NOT NULL, priority INTEGER NOT NULL,
                    confidence REAL NOT NULL, observations INTEGER NOT NULL,
                    successful_observations INTEGER NOT NULL,
                    status TEXT NOT NULL, risk TEXT NOT NULL,
                    source TEXT NOT NULL, created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
            """)

    @staticmethod
    def _decode_json(value: str, fallback: Any):
        try:
            return json.loads(value)
        except (TypeError, ValueError):
            return fallback

    @classmethod
    def _learned_rule(cls, row: sqlite3.Row) -> dict[str, Any]:
        item = dict(row)
        item["actions"] = cls._decode_json(item.get("actions", "[]"), [])
        return item

    def upsert_learned_rule(
        self, *, trigger: str, intent: str, actions: list[dict[str, Any]],
        risk: str, source: str = "verified_execution", confidence: float = 0.0,
    ) -> dict[str, Any]:
        now = datetime.now(UTC).isoformat()
        with self._connect() as db:
            row = db.execute("SELECT * FROM learned_rules WHERE trigger = ?", (trigger,)).fetchone()
            # Approval applies to exact actions, not to any future replacement
            # the model might propose for the same words.
            if row and (json.loads(row["actions"]) != actions or row["intent"] != intent or row["risk"] != risk):
                row = None
            observations = int(row["observations"]) + 1 if row else 1
            successes = int(row["successful_observations"]) + 1 if row else 1
            if row and row["status"] in {"active", "rejected", "disabled", "pending_approval"}:
                status = row["status"]
            elif successes >= 3:
                status = "pending_approval"
            else:
                status = "candidate"
            rule_id = row["id"] if row else str(uuid.uuid4())
            created_at = row["created_at"] if row else now
            name = f"learned:{intent}:{rule_id[:8]}"
            db.execute(
                """INSERT OR REPLACE INTO learned_rules
                (id, name, trigger, intent, actions, priority, confidence, observations,
                 successful_observations, status, risk, source, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (rule_id, name, trigger, intent, json.dumps(actions, ensure_ascii=False), 400,
                 max(float(confidence), float(row["confidence"]) if row else 0.0),
                 observations, successes, status, risk, source, created_at, now),
            )
            saved = db.execute("SELECT * FROM learned_rules WHERE id = ?", (rule_id,)).fetchone()
        return self._learned_rule(saved)

    def learned_rules(self, status: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as db:
            if status:
                rows = db.execute(
                    "SELECT * FROM learned_rules WHERE status = ? ORDER BY updated_at DESC", (status,),
                ).fetchall()
            else:
                rows = db.execute("SELECT * FROM learned_rules ORDER BY updated_at DESC").fetchall()
        return [self._learned_rule(row) for row in rows]

    def find_active_learned_rule(self, trigger: str) -> dict[str, Any] | None:
        with self._connect() as db:
            row = db.execute(
                "SELECT * FROM learned_rules WHERE trigger = ? AND status = 'active'", (trigger,),
            ).fetchone()
        return self._learned_rule(row) if row else None

    def set_learned_rule_status(self, rule_id: str, status: str) -> dict[str, Any]:
        if status not in {"candidate", "shadow", "pending_approval", "active", "rejected", "disabled"}:
            raise ValueError(f"Invalid learned rule status: {status}")
        with self._connect() as db:
            row = db.execute("SELECT * FROM learned_rules WHERE id = ?", (rule_id,)).fetchone()
            if not row:
                raise KeyError(f"Unknown learned rule id: {rule_id}")
            db.execute(
                "UPDATE learned_rules SET status = ?, updated_at = ? WHERE id = ?",
                (status, datetime.now(UTC).isoformat(), rule_id),
            )
            saved = db.execute("SELECT * FROM learned_rules WHERE id = ?", (rule_id,)).fetchone()
        return self._learned_rule(saved)

    def save_workflow(self, name: str, steps: list[dict[str, Any]], trigger: str | None = None):
        item = {"id": str(uuid.uuid4()), "name": name, "trigger": trigger, "steps": steps,
                "created_at": datetime.now(UTC).isoformat()}
        with self._connect() as db:
            db.execute("INSERT INTO workflows VALUES (?, ?, ?, ?, ?)",
                       (item["id"], name, trigger, json.dumps(steps, ensure_ascii=False), item["created_at"]))
        return item

    def workflows(self):
        with self._connect() as db:
            rows = db.execute("SELECT * FROM workflows ORDER BY created_at DESC").fetchall()
        return [{**dict(row), "steps": json.loads(row["steps"])} for row in rows]

    def observe_pattern(self, signature: str, command: str, threshold: int = 3):
        now = datetime.now(UTC).isoformat()
        with self._connect() as db:
            row = db.execute("SELECT * FROM workflow_patterns WHERE signature = ?", (signature,)).fetchone()
            occurrences = int(row["occurrences"]) + 1 if row else 1
            suggested = bool(row["suggested"]) if row else False
            should_suggest = occurrences >= threshold and not suggested
            db.execute(
                "INSERT OR REPLACE INTO workflow_patterns VALUES (?, ?, ?, ?, ?)",
                (signature, command, occurrences, now, int(suggested or should_suggest)),
            )
        return {"signature": signature, "occurrences": occurrences, "should_suggest": should_suggest,
                "message": "พบงานที่ทำซ้ำ ต้องการบันทึกเป็น workflow หรือไม่" if should_suggest else None}

    def upsert_entity(self, name: str, kind: str, properties: dict[str, Any] | None = None):
        entity_id = f"{kind}:{name}".lower().replace(" ", "-")
        item = {"id": entity_id, "name": name, "kind": kind, "properties": properties or {},
                "updated_at": datetime.now(UTC).isoformat()}
        with self._connect() as db:
            db.execute("INSERT OR REPLACE INTO knowledge_entities VALUES (?, ?, ?, ?, ?)",
                       (entity_id, name, kind, json.dumps(item["properties"], ensure_ascii=False), item["updated_at"]))
        return item

    def link(self, source_id: str, relation: str, target_id: str, properties: dict[str, Any] | None = None):
        edge_id = str(uuid.uuid4())
        item = {"id": edge_id, "source_id": source_id, "relation": relation, "target_id": target_id,
                "properties": properties or {}, "updated_at": datetime.now(UTC).isoformat()}
        with self._connect() as db:
            db.execute("INSERT INTO knowledge_edges VALUES (?, ?, ?, ?, ?, ?)",
                       (edge_id, source_id, relation, target_id, json.dumps(item["properties"], ensure_ascii=False), item["updated_at"]))
        return item

    def graph(self, query: str = ""):
        needle = f"%{query.lower()}%"
        with self._connect() as db:
            entities = db.execute(
                "SELECT * FROM knowledge_entities WHERE lower(name) LIKE ? OR lower(kind) LIKE ? ORDER BY updated_at DESC LIMIT 100",
                (needle, needle),
            ).fetchall()
            ids = [row["id"] for row in entities]
            edges = [] if not ids else db.execute(
                f"SELECT * FROM knowledge_edges WHERE source_id IN ({','.join('?' * len(ids))}) OR target_id IN ({','.join('?' * len(ids))}) LIMIT 200",
                (*ids, *ids),
            ).fetchall()
        return {
            "entities": [{**dict(row), "properties": json.loads(row["properties"])} for row in entities],
            "edges": [{**dict(row), "properties": json.loads(row["properties"])} for row in edges],
        }

    def relevant_entities(self, query: str, limit: int = 8):
        terms = [term for term in re.findall(r"[\w\u0E00-\u0E7F]+", query.lower()) if len(term) > 1]
        if not terms:
            return []
        clauses = " OR ".join("lower(name) LIKE ? OR lower(kind) LIKE ? OR lower(properties) LIKE ?" for _ in terms)
        params = tuple(value for term in terms for value in (f"%{term}%", f"%{term}%", f"%{term}%"))
        with self._connect() as db:
            rows = db.execute(
                f"SELECT * FROM knowledge_entities WHERE {clauses} ORDER BY updated_at DESC LIMIT ?",
                (*params, limit),
            ).fetchall()
        return [{**dict(row), "properties": json.loads(row["properties"])} for row in rows]

    def add_timeline_event(self, event_type: str, summary: str, metadata: dict[str, Any] | None = None):
        item = {"id": str(uuid.uuid4()), "event_type": event_type, "summary": summary,
                "metadata": metadata or {}, "created_at": datetime.now(UTC).isoformat()}
        with self._connect() as db:
            db.execute("INSERT INTO activity_timeline VALUES (?, ?, ?, ?, ?)",
                       (item["id"], event_type, summary, json.dumps(item["metadata"], ensure_ascii=False), item["created_at"]))
        return item

    def timeline(self, limit: int = 100, query: str = ""):
        with self._connect() as db:
            if query:
                rows = db.execute(
                    "SELECT * FROM activity_timeline WHERE lower(summary) LIKE ? ORDER BY created_at DESC LIMIT ?",
                    (f"%{query.lower()}%", limit),
                ).fetchall()
            else:
                rows = db.execute("SELECT * FROM activity_timeline ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [{**dict(row), "metadata": json.loads(row["metadata"])} for row in rows]


intelligence_store = IntelligenceStore()
