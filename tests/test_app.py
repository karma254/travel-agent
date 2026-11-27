from dataclasses import replace
from uuid import uuid4
from fastapi.testclient import TestClient
from app.config import Settings
from app.main import create_app

def test_demo_full_flow_and_ownership(tmp_path):
    cfg = replace(Settings.load(),mode='demo',data_dir=tmp_path)
    with TestClient(create_app(cfg)) as client:
        assert client.get('/api/health').json()['mode'] == 'demo'
        assert client.get('/').status_code == 200
        sid = client.post('/api/sessions',json={}).json()['session_id']
        payload = {'message':'北京当前天气','request_id':str(uuid4())}
        first = client.post(f'/api/sessions/{sid}/chat',json=payload)
        assert first.status_code == 200
        assert first.json()['status'] == 'completed'
        assert [t['tool'] for t in first.json()['traces']] == ['geocode','query_weather']
        assert first.json()['traces'][1]['result']['ok']
        assert client.post(f'/api/sessions/{sid}/chat',json=payload).json() == first.json()
        conflict = payload | {'message':'different'}
        assert client.post(f'/api/sessions/{sid}/chat',json=conflict).status_code == 409
        saved = client.post(f'/api/sessions/{sid}/chat',json={'message':'导出刚才的结果','request_id':str(uuid4())}).json()
        assert saved['files']
        url = saved['files'][0]['url']
        assert client.get(url).status_code == 200
        assert '模拟' in client.get(url).text
        cookie = client.cookies.get('travel_owner')
        client.cookies.clear()
        assert client.get(url).status_code == 401
        sid2 = client.post('/api/sessions',json={}).json()['session_id']
        assert sid2 != sid
        assert client.get(url).status_code == 404
        assert client.get(f'/api/sessions/{sid}').status_code == 404
        client.cookies.clear()
        client.cookies.set('travel_owner',cookie)
        assert client.get(f'/api/sessions/{sid}').status_code == 200
        assert client.post('/api/sessions',json={},headers={'Origin':'https://evil.example'}).status_code == 403

def test_blank_message_and_route(tmp_path):
    cfg = replace(Settings.load(),mode='demo',data_dir=tmp_path)
    with TestClient(create_app(cfg)) as client:
        sid = client.post('/api/sessions',json={}).json()['session_id']
        assert client.post(f'/api/sessions/{sid}/chat',json={'message':'   ','request_id':str(uuid4())}).status_code == 422
        response = client.post(f'/api/sessions/{sid}/chat',json={
            'message':'广州塔到深圳北站，驾车少收费路线', 'request_id':str(uuid4())}).json()
        assert response['traces'][-1]['tool'] == 'plan_route'
        assert response['traces'][-1]['result']['data']['preference'] == 'less_tolls'
