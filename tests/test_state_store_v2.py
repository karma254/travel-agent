"""Persistence contracts: additive migration and atomic state/receipt commits."""
import json
import sqlite3
from uuid import uuid4

import pytest

from app.store import Store


def test_original_schema_migrates_without_losing_history_or_ownership(tmp_path):
    sid = str(uuid4())
    old_response = {'content': '旧版本查询结果', 'traces': [], 'files': []}
    with sqlite3.connect(tmp_path / 'travel.db') as db:
        db.executescript('''
            CREATE TABLE sessions(
                id TEXT PRIMARY KEY, owner TEXT NOT NULL, title TEXT NOT NULL, created TEXT NOT NULL);
            CREATE TABLE turns(
                seq INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
                request_id TEXT NOT NULL, message TEXT NOT NULL, response TEXT NOT NULL,
                created TEXT NOT NULL, UNIQUE(session_id, request_id));
        ''')
        db.execute('INSERT INTO sessions VALUES(?,?,?,?)', (sid, 'legacy-owner', '旧会话', '2026-11-05'))
        db.execute('INSERT INTO turns(session_id,request_id,message,response,created) VALUES(?,?,?,?,?)',
                   (sid, 'legacy-request', '北京天气', json.dumps(old_response), '2026-11-05'))
    store = Store(tmp_path)
    assert store.owns('legacy-owner', sid)
    assert not store.owns('different-owner', sid)
    assert store.history(sid)[0]['response'] == old_response
    assert store.state(sid) == {}
    assert store.request_key(sid, 'legacy-request') == ''
    next_state = {'schema_version': 2, 'revision': 1}
    next_response = {'content': '新版结果', 'state': next_state}
    store.add(sid, 'new-request', '新查询', next_response, state=next_state, request_key='payload-digest')
    reopened = Store(tmp_path)
    assert len(reopened.history(sid)) == 2
    assert reopened.state(sid) == next_state
    assert reopened.receipt(sid, 'new-request') == ('新查询', next_response)
    assert reopened.request_key(sid, 'new-request') == 'payload-digest'


def test_state_write_failure_rolls_back_the_turn_receipt_and_session_title(tmp_path):
    store = Store(tmp_path)
    sid = store.create('owner-a')
    with store.db() as db:
        db.executescript('''
            CREATE TRIGGER reject_state_change BEFORE UPDATE OF state ON sessions
            BEGIN SELECT RAISE(ABORT, 'simulated state write failure'); END;
        ''')
    with pytest.raises(sqlite3.IntegrityError, match='simulated state write failure'):
        store.add(sid, 'r1', '不应提交的第一轮', {'content': '不应提交的回复'},
                  state={'revision': 1}, request_key='not-committed')
    assert store.history(sid) == []
    assert store.receipt(sid, 'r1') is None
    assert store.request_key(sid, 'r1') == ''
    assert store.state(sid) == {}
    assert store.sessions('owner-a')[0]['title'] == '新会话'


def test_duplicate_request_constraint_does_not_overwrite_the_existing_state(tmp_path):
    store = Store(tmp_path)
    sid = store.create('owner-a')
    state = {'schema_version': 2, 'revision': 1}
    response = {'content': '已完成', 'state': state}
    store.add(sid, 'r1', '第一次查询', response, state=state, request_key='original-key')
    with pytest.raises(sqlite3.IntegrityError):
        store.add(sid, 'r1', '不同查询', {'content': '不能覆盖'},
                  state={'revision': 999}, request_key='forged-key')
    assert store.state(sid) == state
    assert store.receipt(sid, 'r1') == ('第一次查询', response)
    assert store.request_key(sid, 'r1') == 'original-key'
    assert len(store.history(sid)) == 1
