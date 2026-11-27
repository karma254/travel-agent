from dataclasses import replace
from uuid import uuid4
import httpx
import pytest
from app.config import Settings
from app.files import save_report, report_path
from app.provider import Amap, ProviderError, validate_coordinate
from app.store import Store

def test_export_is_scoped_and_idempotent(tmp_path):
    a, b = str(uuid4()), str(uuid4())
    one = save_report(a, '行程', '正文', tmp_path)
    two = save_report(a, '行程', '正文', tmp_path)
    assert one == two
    assert report_path(tmp_path, a, one['file_id']).is_file()
    assert not report_path(tmp_path, b, one['file_id']).exists()

@pytest.mark.parametrize('title', ['../outside', 'C:\\secret', 'bad\nname', 'a/b', ''])
def test_export_rejects_paths(tmp_path, title):
    with pytest.raises(ValueError):
        save_report(str(uuid4()), title, '正文', tmp_path)

def test_export_rejects_large_payload(tmp_path):
    with pytest.raises(ValueError):
        save_report(str(uuid4()), '行程', '中'*40000, tmp_path)

@pytest.mark.parametrize('value', ['181,0', '1,91', 'nan,0', '1,2,3', '113.1234567,23', 'hello'])
def test_bad_coordinates(value):
    with pytest.raises(ProviderError):
        validate_coordinate(value)

def test_history_survives_new_store(tmp_path):
    first = Store(tmp_path)
    sid = first.create('owner-a')
    first.add(sid, 'r1', '你好', {'content':'你好','traces':[],'files':[]})
    second = Store(tmp_path)
    assert second.owns('owner-a', sid)
    assert not second.owns('owner-b', sid)
    assert second.history(sid)[0]['response']['content'] == '你好'

async def test_provider_rejects_business_error_without_retry():
    count = 0
    def handler(request):
        nonlocal count
        count += 1
        return httpx.Response(200, json={'status':'0','infocode':'10001'})
    cfg = replace(Settings.load(), mode='live', amap_key='fake-test-key')
    provider = Amap(cfg, httpx.MockTransport(handler))
    with pytest.raises(ProviderError) as exc:
        await provider.geocode('北京')
    assert exc.value.code == 'AMAP_10001'
    assert count == 1

async def test_provider_retry_and_cache():
    count = 0
    def handler(request):
        nonlocal count
        count += 1
        if count == 1:
            return httpx.Response(503)
        return httpx.Response(200, json={'status':'1', 'geocodes':[]})
    cfg = replace(Settings.load(), mode='live', amap_key='fake-test-key')
    provider = Amap(cfg, httpx.MockTransport(handler))
    await provider.geocode('北京')
    await provider.geocode('北京')
    assert count == 2

async def test_route_v5_missing_cost_is_not_zero():
    def handler(request):
        assert request.url.path == '/v5/direction/driving'
        assert request.url.params['show_fields'] == 'cost'
        assert request.url.params['strategy'] == '36'
        return httpx.Response(200, json={'status':'1','route':{'paths':[{'distance':'1234','steps':[]}]}})
    cfg = replace(Settings.load(), mode='live', amap_key='fake-test-key')
    result = await Amap(cfg,httpx.MockTransport(handler)).route('113.1,23.1','114.1,22.1',preference='less_tolls')
    assert result['data']['routes'][0]['distance_km'] == 1.23
    assert result['data']['routes'][0]['duration_minutes'] is None

async def test_forecast_returns_explicit_dates():
    cfg = replace(Settings.load(), mode='demo')
    result = await Amap(cfg).weather('110000','forecast')
    assert result['demo'] is True
    assert len(result['data']['casts']) == 4
    assert result['data']['casts'][0]['date'] != result['data']['casts'][1]['date']
