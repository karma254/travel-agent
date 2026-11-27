"""SQLite stores visible conversation history, traces and completed request receipts."""
import json
import sqlite3
from contextlib import contextmanager
from uuid import uuid4
from app.config import now

class Store:
    def __init__(self, folder):
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / 'travel.db'
        with self.db() as db:
            db.executescript('''
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS sessions(
                id TEXT PRIMARY KEY, owner TEXT NOT NULL, title TEXT NOT NULL, created TEXT NOT NULL,
                state TEXT NOT NULL DEFAULT '{}');
            CREATE TABLE IF NOT EXISTS turns(
                seq INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
                request_id TEXT NOT NULL, message TEXT NOT NULL, response TEXT NOT NULL,
                created TEXT NOT NULL, UNIQUE(session_id, request_id));
            CREATE INDEX IF NOT EXISTS turns_session ON turns(session_id, seq);
            ''')
            # Additive migration preserves sessions created by the first tutorial.
            columns = {row['name'] for row in db.execute('PRAGMA table_info(sessions)')}
            if 'state' not in columns:
                db.execute("ALTER TABLE sessions ADD COLUMN state TEXT NOT NULL DEFAULT '{}'")
            turn_columns = {row['name'] for row in db.execute('PRAGMA table_info(turns)')}
            if 'request_key' not in turn_columns:
                db.execute("ALTER TABLE turns ADD COLUMN request_key TEXT NOT NULL DEFAULT ''")

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            db.row_factory = sqlite3.Row
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def create(self, owner):
        sid = str(uuid4())
        with self.db() as db:
            count = db.execute('SELECT COUNT(*) FROM sessions WHERE owner=?', (owner,)).fetchone()[0]
            if count >= 100:
                raise ValueError('此浏览器最多保留100个会话，请使用已有会话')
            db.execute('INSERT INTO sessions(id,owner,title,created) VALUES(?,?,?,?)', (sid, owner, '新会话', now()))
        return sid

    def owns(self, owner, sid):
        with self.db() as db:
            return db.execute('SELECT 1 FROM sessions WHERE id=? AND owner=?', (sid, owner)).fetchone() is not None

    def sessions(self, owner):
        with self.db() as db:
            return [dict(r) for r in db.execute('SELECT id,title,created FROM sessions WHERE owner=? ORDER BY created DESC', (owner,))]

    def history(self, sid):
        with self.db() as db:
            return [dict(r) | {'response': json.loads(r['response'])}
                    for r in db.execute('SELECT request_id,message,response,created FROM turns WHERE session_id=? ORDER BY seq', (sid,))]

    def receipt(self, sid, rid):
        with self.db() as db:
            row = db.execute('SELECT message,response FROM turns WHERE session_id=? AND request_id=?', (sid, rid)).fetchone()
        return (row['message'], json.loads(row['response'])) if row else None

    def state(self, sid):
        with self.db() as db:
            row = db.execute('SELECT state FROM sessions WHERE id=?', (sid,)).fetchone()
        return json.loads(row['state']) if row else {}

    def request_key(self, sid, rid):
        with self.db() as db:
            row = db.execute('SELECT request_key FROM turns WHERE session_id=? AND request_id=?', (sid, rid)).fetchone()
        return row['request_key'] if row else ''

    def add(self, sid, rid, message, response, state=None, request_key=''):
        with self.db() as db:
            count = db.execute('SELECT COUNT(*) FROM turns WHERE session_id=?', (sid,)).fetchone()[0]
            if count >= 300:
                raise ValueError('本会话已达300轮，请新建会话')
            db.execute('INSERT INTO turns(session_id,request_id,message,response,created,request_key) VALUES(?,?,?,?,?,?)',
                       (sid, rid, message, json.dumps(response, ensure_ascii=False), now(), request_key))
            if count == 0:
                db.execute('UPDATE sessions SET title=? WHERE id=?', (message[:24], sid))
            if state is not None:
                db.execute('UPDATE sessions SET state=? WHERE id=?', (json.dumps(state, ensure_ascii=False), sid))
