"""Read-only provider functions shared by weather and maps MCP servers."""
import asyncio
import copy
import math
import re
import time
from datetime import date, timedelta
from typing import Literal
import httpx
from app.config import Settings, now

class ProviderError(Exception):
    def __init__(self, code: str, message: str):
        self.code, self.message = code, message
        super().__init__(message)

def ok(data, **meta):
    return {'ok': True, 'data': data, **meta}

def failed(code, message):
    return {'ok': False, 'error': {'code': code, 'message': message}}

def numeric(value, divisor=1):
    try:
        number = float(value) / divisor
        return round(number, 2) if math.isfinite(number) else None
    except (TypeError, ValueError, OverflowError, ZeroDivisionError):
        return None

class Amap:
    def __init__(self, settings=None, transport=None):
        self.cfg = settings or Settings.load()
        self.transport = transport
        self.cache = {}

    async def get(self, path, **params):
        if not self.cfg.amap_key:
            raise ProviderError('MISSING_KEY', '未配置高德 Web 服务 Key')
        key = (path, tuple(sorted(params.items())))
        cached = self.cache.get(key)
        if cached and time.monotonic() - cached[0] < 120:
            return copy.deepcopy(cached[1])
        # Only read-only requests are retried. Never log a URL containing the key.
        for attempt in range(2):
            try:
                async with httpx.AsyncClient(timeout=10, transport=self.transport) as client:
                    response = await client.get('https://restapi.amap.com' + path,
                                                params={'key': self.cfg.amap_key, **params})
                if response.status_code == 429 or response.status_code >= 500:
                    if attempt == 0:
                        await asyncio.sleep(0.5)
                        continue
                response.raise_for_status()
                body = response.json()
            except (httpx.TimeoutException, httpx.NetworkError):
                if attempt == 0:
                    await asyncio.sleep(0.5)
                    continue
                raise ProviderError('UPSTREAM_TIMEOUT', '高德接口连接失败或超时') from None
            except (httpx.HTTPStatusError, ValueError):
                raise ProviderError('UPSTREAM_HTTP', '高德接口返回 HTTP 或数据格式错误') from None
            if not isinstance(body, dict):
                raise ProviderError('UPSTREAM_HTTP', '高德接口返回的数据结构错误')
            if body.get('status') != '1':
                # Return a stable code, not potentially sensitive raw upstream text.
                code = str(body.get('infocode', 'UNKNOWN'))
                raise ProviderError('AMAP_' + code, '高德接口拒绝请求，请检查权限、配额和 Key 类型')
            if len(self.cache) >= 200:
                self.cache.clear()
            self.cache[key] = (time.monotonic(), body)
            return copy.deepcopy(body)
        raise ProviderError('UPSTREAM_UNAVAILABLE', '高德接口暂不可用')

    def meta(self):
        return {'source': '教学模拟数据' if self.cfg.mode == 'demo' else '高德 Web 服务',
                'queried_at': now(), 'demo': self.cfg.mode == 'demo'}

    async def geocode(self, address: str, city: str = ''):
        if not isinstance(address, str) or not 1 <= len(address.strip()) <= 200:
            return failed('BAD_ADDRESS', '地址须为1到200字')
        if not isinstance(city, str) or len(city) > 80:
            return failed('BAD_ADDRESS', '城市须为不超过80字的文本')
        address, city = address.strip(), city.strip()
        if self.cfg.mode == 'demo':
            records = [
                {'address': '广州市海珠区广州塔', 'location': '113.324553,23.106414', 'adcode': '440105', 'level': '兴趣点'},
                {'address': '深圳市龙华区深圳北站', 'location': '114.029663,22.609875', 'adcode': '440309', 'level': '兴趣点'},
                {'address': '深圳市宝安区深圳宝安国际机场', 'location': '113.814607,22.639484', 'adcode': '440306', 'level': '兴趣点'},
                {'address': '广州市白云区广州白云国际机场', 'location': '113.298786,23.392436', 'adcode': '440111', 'level': '兴趣点'},
                {'address': '广州市越秀区人民公园', 'location': '113.264717,23.128825', 'adcode': '440104', 'level': '兴趣点'},
                {'address': '深圳市罗湖区人民公园', 'location': '114.121176,22.553711', 'adcode': '440303', 'level': '兴趣点'},
                {'address': '北京市', 'location': '116.407526,39.904030', 'adcode': '110000', 'level': '市'},
                {'address': '上海市', 'location': '121.473701,31.230416', 'adcode': '310000', 'level': '市'},
                {'address': '广州市', 'location': '113.264385,23.129112', 'adcode': '440100', 'level': '市'},
                {'address': '深圳市', 'location': '114.057868,22.543099', 'adcode': '440300', 'level': '市'},
            ]
            aliases = {'深圳机场': '深圳宝安国际机场', '宝安机场': '深圳宝安国际机场',
                       '深圳宝安机场': '深圳宝安国际机场', '广州机场': '广州白云国际机场',
                       '白云机场': '广州白云国际机场'}
            query = aliases.get(address, address)
            city_name = next((name for name in ('北京', '上海', '广州', '深圳')
                              if query in {name, name + '市'}), None)
            if city_name:
                exact = [r for r in records if r['address'] == city_name + '市'
                         and (not city or city in r['address'])]
            else:
                exact = [r for r in records if query in r['address'] and (not city or city in r['address'])]
            return ok({'candidates': exact[:5]}, **self.meta())
        body = await self.get('/v3/geocode/geo', address=address, city=city)
        results = [{'address': r.get('formatted_address'), 'location': r.get('location'),
                    'adcode': r.get('adcode'), 'level': r.get('level')}
                   for r in body.get('geocodes', [])[:5]]
        return ok({'candidates': results}, **self.meta())

    async def weather(self, adcode: str, kind: Literal['current', 'forecast']):
        if not isinstance(adcode, str) or not re.fullmatch(r'[0-9]{6}', adcode):
            return failed('BAD_ADCODE', '请先解析地点，使用六位行政区编码')
        if kind not in {'current', 'forecast'}:
            return failed('BAD_WEATHER_KIND', '天气类型只能是current或forecast')
        if self.cfg.mode == 'demo':
            cities = {'11': '北京', '31': '上海', '44': '广东示例地区'}
            region = cities.get(adcode[:2], '示例地区')
            if kind == 'current':
                data = {'city': region, 'adcode': adcode, 'weather': '晴（模拟）',
                        'temperature': '23', 'humidity': '55', 'windpower': '≤3', 'reporttime': now()}
            else:
                today = date.fromisoformat(now()[:10])
                data = {'city': region, 'adcode': adcode, 'reporttime': now(), 'casts': [
                    {'date': (today + timedelta(days=i)).isoformat(), 'dayweather': '晴（模拟）',
                     'nightweather': '多云（模拟）', 'daytemp': str(25+i), 'nighttemp': '18'} for i in range(4)]}
            return ok(data, **self.meta())
        body = await self.get('/v3/weather/weatherInfo', city=adcode,
                              extensions='base' if kind == 'current' else 'all')
        rows = body.get('lives' if kind == 'current' else 'forecasts', [])
        if not rows:
            return failed('NO_WEATHER', '该区域没有可用天气数据，可尝试所在城市编码')
        return ok(rows[0], **self.meta())

    async def weather_on_date(self, adcode: str, target_date: str):
        """Select an exact forecast date in code; never substitute current weather.

        The provider's forecast window is authoritative. A future or past date
        outside that window is an ordinary business error, not a model task.
        """
        if not isinstance(target_date, str) or not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', target_date):
            return failed('BAD_DATE', '日期必须是有效的YYYY-MM-DD格式')
        try:
            date.fromisoformat(target_date)
        except ValueError:
            return failed('BAD_DATE', '日期必须是有效的YYYY-MM-DD格式')
        result = await self.weather(adcode, 'forecast')
        if not result.get('ok'):
            return result
        data = result['data']
        casts = data.get('casts', [])
        if not isinstance(casts, list) or any(not isinstance(row, dict) for row in casts):
            return failed('BAD_WEATHER_RESULT', '天气接口的预报记录结构错误')
        available = sorted({row['date'] for row in casts if isinstance(row.get('date'), str)})
        matches = [row for row in casts if row.get('date') == target_date]
        meta = {key: result[key] for key in ('source', 'queried_at', 'demo') if key in result}
        if not matches:
            return {**failed('OUT_OF_RANGE', '接口未返回目标日期的预报，请查看available_dates'),
                    'target_date': target_date, 'available_dates': available, **meta}
        if len(matches) != 1:
            return {**failed('BAD_WEATHER_RESULT', '接口对目标日期返回了重复预报，无法确定唯一记录'), **meta}
        return ok({'city': data.get('city'), 'adcode': data.get('adcode', adcode),
                   'reporttime': data.get('reporttime'), 'target_date': target_date,
                   'forecast': copy.deepcopy(matches[0])}, **meta)

    async def route(self, origin: str, destination: str, mode='driving', preference='recommended'):
        validate_coordinate(origin)
        validate_coordinate(destination)
        if mode not in {'driving', 'walking'} or preference not in {'recommended', 'less_tolls', 'avoid_highways'}:
            return failed('BAD_ROUTE_OPTION', '不支持的路线方式或偏好')
        if mode == 'walking' and preference != 'recommended':
            return failed('BAD_ROUTE_OPTION', '步行不支持驾车偏好')
        if self.cfg.mode == 'demo':
            distance = 142000 if mode == 'driving' else 160000
            result = [{'distance_km': distance / 1000, 'duration_minutes': 125 if mode == 'driving' else 2000,
                       'tolls_yuan': 65 if mode == 'driving' else None,
                       'steps': ['模拟路线第一段', '模拟路线第二段'],
                       'total_steps': 2, 'steps_truncated': False}]
        else:
            params = {'origin': origin, 'destination': destination, 'show_fields': 'cost'}
            if mode == 'driving':
                params['strategy'] = {'recommended': '32', 'less_tolls': '36', 'avoid_highways': '35'}[preference]
            body = await self.get('/v5/direction/' + mode, **params)
            result = []
            for path in body.get('route', {}).get('paths', [])[:3]:
                cost = path.get('cost') or {}
                steps = path.get('steps') or []
                result.append({'distance_km': numeric(path.get('distance'), 1000),
                               'duration_minutes': numeric(cost.get('duration'), 60),
                               'tolls_yuan': numeric(cost.get('tolls')),
                               'steps': [s.get('instruction', '') for s in steps[:20]],
                               'total_steps': len(steps), 'steps_truncated': len(steps) > 20})
        if not result:
            return failed('NO_ROUTE', '没有找到路线，请核对坐标和出行方式')
        return ok({'origin': origin, 'destination': destination, 'coordinate_system': 'GCJ-02',
                   'mode': mode, 'preference': preference, 'routes': result,
                   'notice': '当前查询估算，不能承诺未来出发时的交通耗时；少收费不等于免费。'}, **self.meta())

def validate_coordinate(value: str):
    try:
        if not isinstance(value, str):
            raise ValueError
        parts = value.split(',')
        # Do not accept scientific notation, NaN, whitespace or >6 decimals.
        # A float() range check alone would silently accept e.g. "1e-7,23".
        decimal = r'-?(?:0|[1-9][0-9]*)(?:\.[0-9]{1,6})?'
        if len(parts) != 2 or any(not re.fullmatch(decimal, part) for part in parts):
            raise ValueError
        lng, lat = map(float, parts)
        if not (-180 <= lng <= 180 and -90 <= lat <= 90):
            raise ValueError
    except (TypeError, ValueError):
        raise ProviderError('BAD_COORDINATE', '坐标必须是经度,纬度，最多六位小数') from None
