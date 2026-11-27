"""Business invariants: dates, ambiguity and upstream data never rely on an LLM."""
from dataclasses import replace
from datetime import date, timedelta

import httpx
import pytest

from app.config import Settings, now
from app.provider import Amap, ProviderError, numeric, validate_coordinate


def demo_provider():
    return Amap(replace(Settings.load(), mode='demo'))


async def test_date_selection_returns_only_the_requested_forecast():
    target = (date.fromisoformat(now()[:10]) + timedelta(days=1)).isoformat()
    result = await demo_provider().weather_on_date('110000', target)
    assert result['ok']
    assert result['data']['target_date'] == target
    assert result['data']['forecast']['date'] == target
    assert 'casts' not in result['data']
    assert result['demo'] is True


async def test_out_of_range_never_substitutes_another_date():
    today = date.fromisoformat(now()[:10])
    target = (today + timedelta(days=30)).isoformat()
    result = await demo_provider().weather_on_date('110000', target)
    assert not result['ok']
    assert result['error']['code'] == 'OUT_OF_RANGE'
    assert result['target_date'] == target
    assert result['available_dates'] == [(today + timedelta(days=i)).isoformat() for i in range(4)]
    assert 'data' not in result


@pytest.mark.parametrize('target', ['2026-2-03', '2026-02-30', '20260203', 'tomorrow', '', None])
async def test_invalid_dates_are_rejected_before_upstream_calls(target):
    def handler(request):
        pytest.fail('Invalid dates must not consume an upstream request')
    cfg = replace(Settings.load(), mode='live', amap_key='fake-test-key')
    result = await Amap(cfg, httpx.MockTransport(handler)).weather_on_date('110000', target)
    assert result['error']['code'] == 'BAD_DATE'


async def test_live_response_selects_exact_date_and_keeps_metadata():
    def handler(request):
        assert request.url.path == '/v3/weather/weatherInfo'
        assert request.url.params['extensions'] == 'all'
        return httpx.Response(200, json={'status': '1', 'forecasts': [{
            'city': '北京', 'adcode': '110000', 'reporttime': '2026-11-17 08:00:00',
            'casts': [{'date': '2026-11-17', 'dayweather': '晴'},
                      {'date': '2026-11-18', 'dayweather': '雨'}],
        }]})
    cfg = replace(Settings.load(), mode='live', amap_key='fake-test-key')
    result = await Amap(cfg, httpx.MockTransport(handler)).weather_on_date('110000', '2026-11-18')
    assert result['data']['forecast'] == {'date': '2026-11-18', 'dayweather': '雨'}
    assert result['data']['reporttime'] == '2026-11-17 08:00:00'
    assert result['source'] == '高德 Web 服务'
    assert result['demo'] is False
    assert result['queried_at']


async def test_duplicate_forecast_date_is_not_arbitrarily_selected():
    def handler(request):
        return httpx.Response(200, json={'status': '1', 'forecasts': [{
            'casts': [{'date': '2026-11-18', 'dayweather': '晴'},
                      {'date': '2026-11-18', 'dayweather': '雨'}],
        }]})
    cfg = replace(Settings.load(), mode='live', amap_key='fake-test-key')
    result = await Amap(cfg, httpx.MockTransport(handler)).weather_on_date('110000', '2026-11-18')
    assert result['error']['code'] == 'BAD_WEATHER_RESULT'


async def test_business_failure_is_preserved_by_date_tool():
    result = await demo_provider().weather_on_date('not-an-adcode', '2026-11-18')
    assert result['error']['code'] == 'BAD_ADCODE'


async def test_weather_kind_is_validated_even_without_mcp():
    result = await demo_provider().weather('110000', 'invented')
    assert result['error']['code'] == 'BAD_WEATHER_KIND'


async def test_ambiguous_demo_places_and_city_filter():
    provider = demo_provider()
    airports = (await provider.geocode('机场'))['data']['candidates']
    assert len(airports) == 2
    parks = (await provider.geocode('人民公园'))['data']['candidates']
    assert len(parks) == 2
    chosen = (await provider.geocode('人民公园', '深圳'))['data']['candidates']
    assert len(chosen) == 1
    assert chosen[0]['address'] == '深圳市罗湖区人民公园'
    assert (await provider.geocode('深圳机场'))['data']['candidates'][0] == airports[0]


async def test_explicit_city_does_not_match_every_poi_in_that_city():
    candidates = (await demo_provider().geocode('深圳'))['data']['candidates']
    assert len(candidates) == 1
    assert candidates[0]['level'] == '市'
    assert candidates[0]['address'] == '深圳市'


@pytest.mark.parametrize('coordinate', ['1e-7,23', '113,2E1', ' 113,23', '113,23 ', '113.,23', None])
def test_coordinates_require_plain_decimal_representation(coordinate):
    with pytest.raises(ProviderError) as error:
        validate_coordinate(coordinate)
    assert error.value.code == 'BAD_COORDINATE'


@pytest.mark.parametrize('coordinate', ['113.123456,23.1', '-180,-90', '180,90', '0,0'])
def test_valid_coordinate_boundary_values(coordinate):
    validate_coordinate(coordinate)


@pytest.mark.parametrize('value', ['nan', 'inf', '-inf', '1e999', None, 'missing'])
def test_non_finite_route_measurements_are_unknown(value):
    assert numeric(value) is None


async def test_long_route_discloses_truncated_instructions():
    steps = [{'instruction': f'道路段{i}'} for i in range(25)]
    def handler(request):
        return httpx.Response(200, json={'status': '1', 'route': {'paths': [{
            'distance': '10000', 'cost': {'duration': '1200'}, 'steps': steps,
        }]}})
    cfg = replace(Settings.load(), mode='live', amap_key='fake-test-key')
    result = await Amap(cfg, httpx.MockTransport(handler)).route('113.1,23.1', '114.1,22.1')
    route = result['data']['routes'][0]
    assert route['total_steps'] == 25
    assert route['steps_truncated'] is True
    assert route['steps'] == [row['instruction'] for row in steps[:20]]
    assert route['duration_minutes'] == 20
