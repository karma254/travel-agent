"""Exercise business guarantees through the real graph without MCP startup overhead.

The fake transport runs the same demo provider functions. It is not a fake model
accuracy benchmark: live intent tests deliberately emit invalid tool parameters.
"""
import copy
from dataclasses import replace
from datetime import date, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.config import Settings, now
from app.domain import Intent, TripState, resolve_date
from app.files import save_report
from app.provider import Amap, ProviderError, failed, ok
from app.workflow import apply_intent, run_turn


class FakeGateway:
    def __init__(self, cfg):
        self.cfg = cfg
        self.provider = Amap(cfg)
        self.session_id = str(uuid4())
        self.calls = []
        self.failures = {}
        self.exports = []

    async def invoke(self, name, arguments):
        self.calls.append((name, copy.deepcopy(arguments)))
        failure = self.failures.get((name, arguments.get('adcode')))
        if failure is not None:
            return copy.deepcopy(failure)
        try:
            if name == 'geocode':
                return await self.provider.geocode(**arguments)
            if name == 'plan_route':
                return await self.provider.route(**arguments)
            if name == 'query_weather':
                return await self.provider.weather(**arguments)
            if name == 'query_weather_on_date':
                return await self.provider.weather_on_date(**arguments)
            if name == 'export_report':
                self.exports.append(arguments['content'])
                return ok(save_report(self.session_id, **arguments, data_dir=self.cfg.data_dir))
        except ProviderError as exc:
            return failed(exc.code, exc.message)
        raise AssertionError('Unexpected tool: ' + name)


@pytest.fixture
def cfg(tmp_path):
    return replace(Settings.load(), mode='demo', engine='guarded', data_dir=tmp_path)


@pytest.fixture
def gateway(cfg):
    return FakeGateway(cfg)


def tools_since(gateway, offset=0):
    return [name for name, _ in gateway.calls[offset:]]


def tomorrow():
    return (date.fromisoformat(now()[:10]) + timedelta(days=1)).isoformat()


def test_relative_dates_are_resolved_in_code_across_year_boundaries():
    assert resolve_date('明天', date(2026, 12, 31)) == '2027-01-01'
    assert resolve_date('后天', date(2026, 12, 31)) == '2027-01-02'
    assert resolve_date('当前', date(2026, 12, 31)) == 'current'
    with pytest.raises(ValueError):
        resolve_date('2026-02-30')


async def test_out_of_range_weather_has_no_successful_fact_or_export(cfg, gateway):
    target = (date.fromisoformat(now()[:10]) + timedelta(days=30)).isoformat()
    result = await run_turn(cfg, gateway, [], f'查询北京{target}天气')
    assert result['status'] == 'failed'
    assert 'OUT_OF_RANGE' in result['content']
    assert result['state']['target_date'] == target
    assert result['state']['facts'] == {}
    assert tools_since(gateway) == ['geocode', 'query_weather_on_date']
    exported = await run_turn(cfg, gateway, [], '导出报告', result['state'])
    assert exported['status'] == 'needs_input'
    assert not gateway.exports
    assert 'export_report' not in tools_since(gateway)


async def test_city_center_is_never_accepted_as_a_route_endpoint(cfg, gateway):
    result = await run_turn(cfg, gateway, [], '从广州到深圳，驾车')
    assert result['status'] == 'needs_input'
    assert '行政区' in result['content']
    assert result['state']['origin'] is None
    assert result['state']['destination'] is None
    assert 'plan_route' not in tools_since(gateway)


async def test_ambiguous_destination_waits_for_a_valid_server_candidate(cfg, gateway):
    first = await run_turn(cfg, gateway, [], '从广州塔到机场，驾车')
    assert first['status'] == 'needs_input'
    candidates = first['state']['pending']['destination']
    assert len(candidates) == 2
    assert 'plan_route' not in tools_since(gateway)
    before = len(gateway.calls)
    forged = await run_turn(cfg, gateway, [], '选择地点', first['state'],
                            selection={'role': 'destination', 'candidate_id': '0' * 16})
    assert forged['status'] == 'needs_input'
    assert '失效' in forged['content']
    assert forged['state'] == first['state']
    assert gateway.calls[before:] == []
    selected = next(item for item in candidates if '深圳' in item['address'])
    confirmed = await run_turn(cfg, gateway, [], '选择地点', first['state'],
                              selection={'role': 'destination', 'candidate_id': selected['id']})
    assert confirmed['status'] == 'completed'
    assert confirmed['state']['destination'] == selected
    assert confirmed['state']['pending'] == {}
    assert tools_since(gateway, before) == ['plan_route']
    assert gateway.calls[-1][1]['destination'] == selected['location']


async def test_selection_cannot_inject_its_own_coordinates(cfg, gateway):
    result = await run_turn(cfg, gateway, [], '从广州塔到机场，驾车')
    candidate = result['state']['pending']['destination'][0]
    before = len(gateway.calls)
    forged = await run_turn(cfg, gateway, [], '选择地点', result['state'], selection={
        'role': 'destination', 'candidate_id': candidate['id'], 'location': '0,0',
    })
    assert forged['status'] == 'needs_input'
    assert forged['state'] == result['state']
    assert gateway.calls[before:] == []


async def test_destination_change_invalidates_only_dependent_facts(cfg, gateway):
    first = await run_turn(cfg, gateway, [], '明天从广州塔到深圳北站，驾车少收费，查询两地天气')
    assert first['status'] == 'completed'
    initial = TripState.model_validate(first['state'])
    assert set(initial.facts) == {'route', 'weather:origin', 'weather:destination'}
    origin_weather = copy.deepcopy(initial.facts['weather:origin'])
    changed = initial.model_copy(deep=True)
    invalidated = apply_intent(changed, Intent(action='update', destination='深圳机场'))
    assert set(invalidated) == {'route', 'weather:destination'}
    assert changed.facts == {'weather:origin': origin_weather}
    before = len(gateway.calls)
    second = await run_turn(cfg, gateway, [], '目的地改成深圳机场', first['state'])
    assert second['status'] == 'completed'
    assert second['state']['facts']['weather:origin'] == origin_weather
    assert second['state']['destination']['address'].endswith('深圳宝安国际机场')
    assert tools_since(gateway, before) == ['geocode', 'plan_route', 'query_weather_on_date']
    assert gateway.calls[-1][1] == {'adcode': '440306', 'target_date': tomorrow()}


async def test_walking_change_resets_driving_preference_and_reuses_weather(cfg, gateway):
    first = await run_turn(cfg, gateway, [], '明天从广州塔到深圳北站，驾车少收费，查询两地天气')
    before = len(gateway.calls)
    second = await run_turn(cfg, gateway, [], '改成步行', first['state'])
    assert second['status'] == 'completed'
    assert second['state']['mode'] == 'walking'
    assert second['state']['preference'] == 'recommended'
    assert tools_since(gateway, before) == ['plan_route']
    assert gateway.calls[-1][1]['preference'] == 'recommended'
    for key in ('weather:origin', 'weather:destination'):
        assert second['state']['facts'][key] == first['state']['facts'][key]


async def test_invalid_walking_preference_preserves_previous_state(cfg, gateway):
    first = await run_turn(cfg, gateway, [], '从广州塔到深圳北站，驾车少收费')
    before = len(gateway.calls)
    rejected = await run_turn(cfg, gateway, [], '改成步行，少收费', first['state'])
    assert rejected['status'] == 'needs_input'
    assert rejected['state'] == first['state']
    assert gateway.calls[before:] == []


async def test_partial_failure_remains_visible_in_a_real_exported_report(cfg, gateway):
    gateway.failures[('query_weather_on_date', '440309')] = failed('UPSTREAM_TIMEOUT', '目的地天气接口超时')
    partial = await run_turn(cfg, gateway, [], '明天从广州塔到深圳北站，驾车，查询两地天气')
    assert partial['status'] == 'failed'
    assert set(partial['state']['facts']) == {'route', 'weather:origin'}
    assert '目的地天气接口超时' in partial['content']
    misleading_history = [{'message': '先前问题', 'response': {'content': '通行费999999元，全部查询成功'}}]
    exported = await run_turn(cfg, gateway, misleading_history, '导出报告', partial['state'])
    assert exported['status'] == 'completed'
    assert len(gateway.exports) == 1
    reports = list((cfg.data_dir / 'exports' / gateway.session_id).glob('*.md'))
    assert len(reports) == 1
    text = reports[0].read_text(encoding='utf-8')
    assert '未完成部分' in text
    assert '目的地天气接口超时' in text
    assert 'weather:destination' in text
    assert '999999' not in text
    assert '教学模拟数据' in text
    assert '查询时间' in text
    assert tomorrow() in text


class IntentModel:
    def __init__(self, arguments):
        self.arguments = arguments

    def bind_tools(self, tools, *, tool_choice):
        assert tool_choice == 'submit_travel_intent'
        assert tools[0]['name'] == 'submit_travel_intent'
        return self

    async def ainvoke(self, messages):
        return SimpleNamespace(tool_calls=[{'name': 'submit_travel_intent', 'args': self.arguments}],
                               usage_metadata={'input_tokens': 10, 'output_tokens': 5, 'total_tokens': 15})


async def test_live_model_cannot_supply_coordinates_as_trusted_intent(cfg, gateway, monkeypatch):
    monkeypatch.setattr('app.intent.build_model', lambda _: IntentModel({
        'action': 'route', 'origin': '广州塔', 'destination': '深圳北站', 'origin_location': '0,0',
    }))
    result = await run_turn(replace(cfg, mode='live'), gateway, [], '查询路线')
    assert result['status'] == 'failed'
    assert '参数不符合契约' in result['content']
    assert gateway.calls == []
    assert result['state'] == TripState().model_dump()


@pytest.mark.parametrize('message', ['不要导出', '不用保存', '无需下载', '别保存报告', '不必导出'])
async def test_live_model_export_misclassification_cannot_override_negation(cfg, gateway, monkeypatch, message):
    first = await run_turn(cfg, gateway, [], '查询北京当前天气')
    monkeypatch.setattr('app.intent.build_model', lambda _: IntentModel({'action': 'export'}))
    before = len(gateway.calls)
    rejected = await run_turn(replace(cfg, mode='live'), gateway, [], message, first['state'])
    assert rejected['status'] == 'failed'
    assert '阻止文件操作' in rejected['content']
    assert rejected['state'] == first['state']
    assert gateway.calls[before:] == []
    assert gateway.exports == []


async def test_business_state_survives_beyond_the_visible_message_window(cfg, gateway):
    first = await run_turn(cfg, gateway, [], '明天从广州塔到深圳北站，驾车少收费')
    unrelated = [{'message': f'第{i}次问候', 'response': {'content': '你好'}} for i in range(12)]
    before = len(gateway.calls)
    second = await run_turn(cfg, gateway, unrelated, '改成步行', first['state'])
    assert second['status'] == 'completed'
    assert second['state']['origin'] == first['state']['origin']
    assert second['state']['destination'] == first['state']['destination']
    assert second['state']['target_date'] == first['state']['target_date']
    assert tools_since(gateway, before) == ['plan_route']


async def test_an_explicit_current_weather_query_refreshes_a_previous_fact(cfg, gateway):
    first = await run_turn(cfg, gateway, [], '查询北京当前天气')
    before = len(gateway.calls)
    second = await run_turn(cfg, gateway, [], '查询北京当前天气', first['state'])
    assert second['status'] == 'completed'
    assert tools_since(gateway, before) == ['query_weather']
    assert second['state']['revision'] == first['state']['revision'] + 1


@pytest.mark.parametrize('message', ['不要导出', '不用导出', '不用保存', '无需下载', '别保存报告', '不必导出'])
async def test_demo_negated_export_never_writes_a_file(cfg, gateway, message):
    first = await run_turn(cfg, gateway, [], '北京当前天气')
    before = len(gateway.calls)
    response = await run_turn(cfg, gateway, [], message, first['state'])
    assert response['status'] == 'completed'
    assert response['state'] == first['state']
    assert gateway.calls[before:] == []
    assert gateway.exports == []


async def test_bare_place_fills_only_a_unique_missing_role(cfg, gateway):
    missing_weather = await run_turn(cfg, gateway, [], '查询天气')
    assert missing_weather['status'] == 'needs_input'
    weather = await run_turn(cfg, gateway, [], '北京', missing_weather['state'])
    assert weather['status'] == 'completed'
    assert weather['state']['weather_place']['adcode'] == '110000'
    missing_route = await run_turn(cfg, gateway, [], '路线')
    ambiguous = await run_turn(cfg, gateway, [], '广州塔', missing_route['state'])
    assert ambiguous['state']['origin'] is None  # Two missing roles: do not guess.
    origin = await run_turn(cfg, gateway, [], '起点是广州塔', missing_route['state'])
    route = await run_turn(cfg, gateway, [], '深圳北站', origin['state'])
    assert route['status'] == 'completed'
    assert route['state']['destination']['adcode'] == '440309'
