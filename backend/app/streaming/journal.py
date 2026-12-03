"""Exclusive local job history. Recovery reports uncertainty; it never replays."""
import json
from contextlib import closing
from pathlib import Path
import sqlite3


class TaskJournal:
    def __init__(self, path):
        self.path = Path(path)
        self.lock = None

    def _db(self):
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        if self.lock is None:
            import fcntl
            handle = self.path.with_suffix('.lock').open('a+')
            self.path.with_suffix('.lock').chmod(0o600)
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                handle.close()
                raise RuntimeError('มี NIVA อีกตัวดูแลงานเบื้องหลังอยู่ กรุณาปิดตัวเดิมก่อนค่ะ') from None
            self.lock = handle
        db = sqlite3.connect(self.path, timeout=5)
        db.execute('CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, body TEXT NOT NULL)')
        self.path.chmod(0o600)
        return db

    def load(self):
        with closing(self._db()) as db, db:
            rows = db.execute('SELECT body FROM jobs ORDER BY rowid DESC LIMIT 64').fetchall()
        return [json.loads(row[0]) for row in reversed(rows)]

    def save(self, job):
        with closing(self._db()) as db, db:
            db.execute('INSERT OR REPLACE INTO jobs VALUES (?,?)', (job['id'], json.dumps(job, ensure_ascii=False)))

    def delete(self, key):
        with closing(self._db()) as db, db:
            db.execute('DELETE FROM jobs WHERE id=?', (key,))

    def close(self):
        if self.lock:
            self.lock.close()
            self.lock = None
