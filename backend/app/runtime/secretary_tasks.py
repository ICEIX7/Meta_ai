"""Persistent secretary ledger. Completion is owner-reported, never inferred."""
import re
import sqlite3
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from app.config.settings import settings


def connect():
    path = Path(settings.niva_state_directory) / 'secretary.sqlite3'
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute('CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY, title TEXT NOT NULL, due TEXT, priority INTEGER NOT NULL DEFAULT 2, status TEXT NOT NULL DEFAULT "pending", evidence TEXT, reminded TEXT)')
    return db


def tasks():
    with connect() as db:
        return [dict(row) for row in db.execute('SELECT * FROM tasks ORDER BY CASE WHEN status="pending" THEN 0 ELSE 1 END, priority, COALESCE(due,"9999"), id LIMIT 100')]


def command(text):
    text = text.strip()
    add = re.fullmatch(r'(?:เพิ่มงาน|บันทึกงาน)\s+(.{1,500})', text)
    update = re.fullmatch(r'(ปิดงาน|ยกเลิกงาน|เปิดงานใหม่)\s*#?(\d+)', text)
    due = re.fullmatch(r'กำหนดส่งงาน\s*#?(\d+)\s+(\d{4}-\d{2}-\d{2})', text)
    priority = re.fullmatch(r'ความสำคัญงาน\s*#?(\d+)\s+(สูง|กลาง|ต่ำ)', text)
    if add:
        with connect() as db:
            row = db.execute('INSERT INTO tasks(title) VALUES (?)', (add[1],))
            return f'บันทึกงาน #{row.lastrowid}: {add[1]} แล้ว'
    if update or due or priority:
        match = update or due or priority
        task_id = int(match[2] if update else match[1])
        with connect() as db:
            if not db.execute('SELECT id FROM tasks WHERE id=?', (task_id,)).fetchone():
                return 'ไม่พบหมายเลขงานนี้'
            if update:
                status = {'ปิดงาน':'completed','ยกเลิกงาน':'cancelled','เปิดงานใหม่':'pending'}[update[1]]
                db.execute('UPDATE tasks SET status=?, evidence=?, reminded=NULL WHERE id=?', (status, 'owner_reported', task_id))
            elif due:
                try: datetime.strptime(due[2], '%Y-%m-%d')
                except ValueError: return 'วันที่ไม่ถูกต้อง ใช้ ปี-เดือน-วัน เช่น 2026-11-01'
                db.execute('UPDATE tasks SET due=?,reminded=NULL WHERE id=?', (due[2],task_id))
            else:
                db.execute('UPDATE tasks SET priority=? WHERE id=?', ({'สูง':1,'กลาง':2,'ต่ำ':3}[priority[2]],task_id))
        return f'อัปเดตงาน #{task_id} แล้ว' + (' · สถานะตามที่ไอซ์ยืนยัน' if update else '')
    if text in {'งานวันนี้','สรุปงานวันนี้','รายการงาน','งานค้าง','ทำอะไรต่อดี'}:
        pending = [row for row in tasks() if row['status']=='pending']
        return '\n'.join(f"#{row['id']} {row['title']} · ความสำคัญ {row['priority']}" + (f" · ส่ง {row['due']}" if row['due'] else '') for row in pending) or 'ไม่มีงานค้างในสมุดงาน'
    return None


def due_reminder():
    today=datetime.now(ZoneInfo('Asia/Bangkok')).date().isoformat()
    with connect() as db:
        rows=db.execute('SELECT * FROM tasks WHERE status="pending" AND due<=? AND (reminded IS NULL OR reminded<>?) ORDER BY due,priority LIMIT 3',(today,today)).fetchall()
        if not rows:return None
        # Reserve before speaking to avoid duplicate reminders on concurrent polls.
        db.executemany('UPDATE tasks SET reminded=? WHERE id=?',[(today,row['id']) for row in rows])
        return 'ไอซ์ มีงานถึงกำหนดแล้ว: '+ ' และ '.join(f"งานหมายเลข {row['id']} {row['title']}" for row in rows)+ ' จะให้ช่วยเริ่มจากงานไหน'
