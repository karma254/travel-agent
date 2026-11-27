import asyncio
from dataclasses import replace
from uuid import uuid4

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def send(client, sid, message, **extra):
    return client.post(f'/api/sessions/{sid}/chat', json={
        'message': message, 'request_id': str(uuid4()), **extra})


def test_state_changes_report_and_restart(tmp_path):
    cfg = replace(Settings.load(), mode='demo', engine='guarded', data_dir=tmp_path)
    with TestClient(create_app(cfg)) as client:
        sid = client.post('/api/sessions', json={}).json()['session_id']
        first = send(client, sid, '明天从广州塔到深圳北站，驾车少收费，查询两地天气').json()
        assert first['status'] == 'completed'
        old_origin_weather = first['state']['facts']['weather:origin']
        changed = send(client, sid, '目的地改成深圳机场').json()
        assert changed['status'] == 'completed'
        assert changed['state']['destination']['adcode'] == '440306'
        assert changed['state']['facts']['weather:origin'] == old_origin_weather
        assert [row['tool'] for row in changed['traces']] == ['geocode', 'plan_route', 'query_weather_on_date']
        exported = send(client, sid, '导出报告').json()
        body = client.get(exported['files'][0]['url']).text
        assert '深圳宝安国际机场' in body
        assert '深圳北站' not in body
        cookie = client.cookies.get('travel_owner')
        state = changed['state']
    with TestClient(create_app(cfg)) as restarted:
        restarted.cookies.set('travel_owner', cookie)
        restored = restarted.get(f'/api/sessions/{sid}').json()
        assert restored['state'] == state
        assert len(restored['turns']) == 3


def test_candidate_selection_is_part_of_request_identity(tmp_path):
    cfg = replace(Settings.load(), mode='demo', engine='guarded', data_dir=tmp_path)
    with TestClient(create_app(cfg)) as client:
        sid = client.post('/api/sessions', json={}).json()['session_id']
        pending = send(client, sid, '从广州塔到机场，驾车').json()
        assert pending['status'] == 'needs_input'
        assert not any(t['tool'] == 'plan_route' for t in pending['traces'])
        options = pending['state']['pending']['destination']
        rid = str(uuid4())
        payload = {'message': '确认地点', 'request_id': rid,
                   'selection': {'role': 'destination', 'candidate_id': options[0]['id']}}
        endpoint = f'/api/sessions/{sid}/chat'
        first = client.post(endpoint, json=payload)
        assert first.json()['status'] == 'completed'
        assert client.post(endpoint, json=payload).json() == first.json()
        payload['selection']['candidate_id'] = options[1]['id']
        assert client.post(endpoint, json=payload).status_code == 409
        history = client.get(f'/api/sessions/{sid}').json()['turns']
        assert history[-1]['message'] == '确认地点'


def test_capacity_queue_has_timeout_and_no_partial_receipt(tmp_path):
    cfg = replace(Settings.load(), mode='demo', data_dir=tmp_path, queue_timeout=0.01)
    app = create_app(cfg)
    with TestClient(app) as client:
        sid = client.post('/api/sessions', json={}).json()['session_id']
        app.state.capacity = asyncio.Semaphore(0)
        response = send(client, sid, '北京当前天气')
        assert response.status_code == 429
        assert app.state.store.history(sid) == []
        assert app.state.store.state(sid) == {}


def test_timeout_preserves_previous_committed_state(tmp_path, monkeypatch):
    cfg = replace(Settings.load(), mode='demo', data_dir=tmp_path)
    app = create_app(cfg)
    with TestClient(app) as client:
        sid = client.post('/api/sessions', json={}).json()['session_id']
        previous = send(client, sid, '北京当前天气').json()['state']

        async def timeout(*args, **kwargs):
            raise asyncio.TimeoutError

        monkeypatch.setattr('app.main.run_turn', timeout)
        result = send(client, sid, '上海当前天气').json()
        assert result['status'] == 'failed'
        assert result['state'] == previous
        assert client.get(f'/api/sessions/{sid}').json()['state'] == previous
