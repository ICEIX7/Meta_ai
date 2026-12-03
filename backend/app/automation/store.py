from collections import Counter
from contextlib import closing
from datetime import datetime, UTC
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import uuid


class AutomationStore:
    def __init__(self, path):
        self.path = Path(path)

    def _db(self):
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        db = sqlite3.connect(self.path, timeout=5)
        db.execute('CREATE TABLE IF NOT EXISTS batches (id TEXT PRIMARY KEY, chat TEXT NOT NULL, fingerprint TEXT NOT NULL, body TEXT NOT NULL, created TEXT NOT NULL, UNIQUE(chat,fingerprint))')
        self.path.chmod(0o600)
        return db

    def prepare(self, *, chat_id, name, target, source_hash, table, mapping, key_column):
        if not name.strip() or not target.strip() or not chat_id.strip():
            raise ValueError('ระบุชื่อแผน ปลายทาง และแชตก่อนค่ะ')
        if key_column not in table['headers'] or not mapping or len(mapping) > 20:
            raise ValueError('เลือกคอลัมน์รหัสรายการและจับคู่ช่องก่อนค่ะ')
        if any(key not in table['headers'] or not value.strip() or len(value) > 120 for key, value in mapping.items()):
            raise ValueError('การจับคู่คอลัมน์ไม่ถูกต้องค่ะ')
        if len({value.strip() for value in mapping.values()}) != len(mapping):
            raise ValueError('ช่องปลายทางต้องไม่ซ้ำกันค่ะ')
        if any(re.search(r'password|รหัสผ่าน|api.?key|access.?token|secret', value, re.I)
               for value in [key_column, *mapping.keys(), *mapping.values()]):
            raise ValueError('ไม่เก็บรหัสผ่านหรือโทเคนในแผนงานค่ะ')
        keys = Counter(row[key_column].strip() for row in table['rows'])
        rows = []
        for index, source in enumerate(table['rows'], 1):
            key = source[key_column].strip()
            fields = {destination.strip(): source[column] for column, destination in mapping.items()}
            errors = []
            if not key:
                errors.append('ไม่มีรหัสรายการ')
            elif keys[key] > 1:
                errors.append('รหัสรายการซ้ำในไฟล์')
            if any(not value.strip() for value in fields.values()):
                errors.append('มีช่องที่ยังไม่มีข้อมูล')
            if any(value.lstrip().startswith(('=', '+', '@')) for value in [key, *fields.values()]):
                errors.append('มีข้อความที่อาจเป็นสูตร ต้องตรวจสอบก่อน')
            rows.append({'number': index, 'key': key, 'fields': fields,
                         'status': 'needs_attention' if errors else 'prepared', 'errors': errors})
        identity = json.dumps([source_hash, table['sheet'], name, target, mapping, key_column], sort_keys=True, ensure_ascii=False)
        fingerprint = hashlib.sha256(identity.encode()).hexdigest()
        now = datetime.now(UTC).isoformat()
        batch = {'id': str(uuid.uuid4()), 'chat_id': chat_id, 'name': name, 'target': target,
                 'source_hash': source_hash, 'sheet': table['sheet'], 'mapping': mapping,
                 'key_column': key_column, 'rows': rows, 'created_at': now,
                 'status': 'prepared_not_executed', 'execution_available': False,
                 'requires': 'target_adapter_and_owner_execution_approval',
                 'counts': {'total': len(rows), 'prepared': sum(not row['errors'] for row in rows),
                            'needs_attention': sum(bool(row['errors']) for row in rows), 'completed': 0}}
        with closing(self._db()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            previous = db.execute('SELECT body FROM batches WHERE chat=? AND fingerprint=?', (chat_id, fingerprint)).fetchone()
            if previous:
                return json.loads(previous[0])
            count = db.execute('SELECT COUNT(*) FROM batches').fetchone()[0]
            if count >= 100:
                raise ValueError('มีแผนเก็บครบ 100 งานแล้วค่ะ ลบงานที่ไม่ต้องการก่อน')
            db.execute('INSERT INTO batches VALUES (?,?,?,?,?)', (batch['id'], chat_id, fingerprint, json.dumps(batch, ensure_ascii=False), now))
        return batch

    def list(self, chat_id):
        with closing(self._db()) as db, db:
            records = db.execute('SELECT body FROM batches WHERE chat=? ORDER BY created DESC LIMIT 100', (chat_id,)).fetchall()
        return [json.loads(row[0]) for row in records]

    def delete(self, chat_id, batch_id):
        with closing(self._db()) as db, db:
            return db.execute('DELETE FROM batches WHERE id=? AND chat=?', (batch_id, chat_id)).rowcount == 1

    def delete_chat(self, chat_id):
        with closing(self._db()) as db, db:
            return db.execute('DELETE FROM batches WHERE chat=?', (chat_id,)).rowcount
