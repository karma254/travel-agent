"""Render factual answers and reports from successful, dependency-valid facts."""
from app.domain import TripState, fact_fingerprint

ROLE_NAMES = {'origin': '起点', 'destination': '终点', 'weather_place': '天气地点'}


def render_facts(state: TripState) -> str:
    lines = []
    lines.append('需求日期：' + ('当前' if state.target_date == 'current' else state.target_date))
    if state.wants_route and state.origin:
        lines.append('起点：' + state.origin.address)
    if state.wants_route and state.destination:
        lines.append('终点：' + state.destination.address)
    labels = {'recommended': '推荐', 'less_tolls': '少收费', 'avoid_highways': '不走高速'}
    if state.wants_route:
        lines.append(f'方式：{"驾车" if state.mode == "driving" else "步行"}；偏好：{labels[state.preference]}')
    for key, fact in state.facts.items():
        result = fact.get('result', {})
        if not result.get('ok') or fact.get('fingerprint') != fact_fingerprint(state, key):
            continue
        data = result['data']
        lines.append('')
        if key == 'route':
            for index, route in enumerate(data['routes'], 1):
                def display(value, unit):
                    return '未提供' if value is None else f'{value}{unit}'
                lines.append(f'路线{index}：{display(route.get("distance_km"), "公里")}；'
                             f'当前预计耗时{display(route.get("duration_minutes"), "分钟")}；'
                             f'通行费{display(route.get("tolls_yuan"), "元")}')
                if route.get('steps'):
                    lines.append('道路摘要：' + ' → '.join(route['steps']))
                if route.get('steps_truncated'):
                    lines.append(f'道路摘要仅展示前20段，共{route["total_steps"]}段。')
        else:
            cast = data.get('forecast')
            area = data.get('city') or data.get('adcode')
            if cast:
                lines.append(f'{area} {data["target_date"]}预报：白天{cast.get("dayweather", "未提供")}，'
                             f'{cast.get("daytemp", "未提供")}℃；夜间{cast.get("nightweather", "未提供")}，'
                             f'{cast.get("nighttemp", "未提供")}℃。')
            else:
                lines.append(f'{area} 当前天气：{data.get("weather", "未提供")}，'
                             f'{data.get("temperature", "未提供")}℃。')
            lines.append('数据发布时间：' + str(data.get('reporttime', '未提供')))
        lines.append(f'来源：{result.get("source", "未提供")}；查询时间：{result.get("queried_at", "未提供")}')
        if result.get('demo'):
            lines.append('【教学模拟数据，不可用于真实出行】')
    if state.last_errors:
        lines.append('\n未完成部分：\n' + '\n'.join(state.last_errors))
    expected = ['route'] if state.wants_route else []
    if state.wants_weather:
        expected += ['weather:origin', 'weather:destination'] if state.wants_route else ['weather:place']
    missing = [key for key in expected if key not in state.facts]
    if missing:
        lines.append('尚无有效结果的项目：' + '、'.join(missing))
    if state.pending:
        lines.append('仍有地点候选尚未确认。')
    lines.append('\n适用限制：天气仅覆盖接口返回的日期；路线耗时是查询时估算；少收费不等于免费。')
    return '\n'.join(lines)


def render_report(state: TripState) -> str:
    if not any(f.get('result', {}).get('ok') and f.get('fingerprint') == fact_fingerprint(state, key)
               for key, f in state.facts.items()):
        raise ValueError('没有可导出的有效查询事实，请先完成查询。')
    return f'状态版本：{state.revision}\n\n' + render_facts(state)
