"""A bounded hybrid agent: model intent + deterministic LangGraph business flow.

The graph has no execution checkpointer. TripState is committed by the API with
the visible turn, so completed conversations survive a restart, mid-run jobs do not.
"""
import time
from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from app.agent import demo_answer, live_answer
from app.domain import Intent, Place, Selection, TripState, fact_fingerprint, prune_facts, resolve_date
from app.intent import IntentError, interpret
from app.reporting import ROLE_NAMES, render_facts, render_report


class Work(TypedDict, total=False):
    state: TripState
    intent: Intent
    content: str
    status: str
    halt: bool
    export: bool
    refresh: bool
    errors: list
    events: list
    metrics: dict


def event(work, node, detail):
    return work.get('events', []) + [{'node': node, 'detail': detail}]


def apply_intent(state: TripState, intent: Intent) -> list[str]:
    """Apply only user-facing fields, and invalidate their dependent facts."""
    if intent.date_expression:
        state.target_date = resolve_date(intent.date_expression)
    for field, query_key in (('origin', 'origin_query'), ('destination', 'destination_query'),
                             ('weather_location', 'weather_query')):
        value = getattr(intent, field)
        role = 'weather_place' if field == 'weather_location' else field
        if value is not None and value.strip() != getattr(state, query_key):
            setattr(state, query_key, value.strip())
            setattr(state, role, None)
            state.pending.pop(role, None)
    if intent.mode:
        state.mode = intent.mode
        if intent.mode == 'walking' and intent.preference is None:
            state.preference = 'recommended'
    if intent.preference:
        state.preference = intent.preference
    if state.mode == 'walking' and state.preference != 'recommended':
        raise ValueError('步行不支持少收费或不走高速偏好，请改用推荐或驾车。')
    if intent.action == 'route':
        state.wants_route = True
        state.wants_weather = bool(intent.ask_weather)
        state.weather_query = ''
        state.weather_place = None
        state.pending.pop('weather_place', None)
        state.facts.pop('weather:place', None)
    elif intent.action == 'weather':
        state.wants_weather = True
        state.wants_route = False
        state.facts.pop('route', None)
        state.facts.pop('weather:origin', None)
        state.facts.pop('weather:destination', None)
        state.pending.pop('origin', None)
        state.pending.pop('destination', None)
    if intent.ask_weather is not None and intent.action != 'route':
        state.wants_weather = intent.ask_weather
    return prune_facts(state)


async def run_turn(cfg, gateway, history, message, state=None, selection=None, variant='guarded'):
    started = time.monotonic()
    old = TripState.model_validate(state or {})
    if variant == 'baseline':
        handler = demo_answer(gateway, history, message) if cfg.mode == 'demo' else live_answer(cfg, gateway, history, message)
        content = await handler
        return {'content': content, 'state': old.model_dump(), 'status': 'completed',
                'events': [{'node': 'baseline', 'detail': '自由工具调用基线；无结构化业务状态保证'}],
                'metrics': {'model_calls': 0 if cfg.mode == 'demo' else None, 'usage': None,
                            'elapsed_ms': round((time.monotonic()-started)*1000)}}
    if variant != 'guarded':
        raise ValueError('Unknown workflow variant')

    async def interpret_node(work: Work):
        if selection:
            intent, metrics = Intent(action='update'), {'model_calls': 0, 'usage': None}
        else:
            try:
                intent, metrics = await interpret(cfg, work['state'], history, message)
            except IntentError as exc:
                return {'halt': True, 'status': 'failed', 'content': str(exc),
                        'events': event(work, 'interpret', '结构化意图校验失败，未执行业务工具')}
        return {'intent': intent, 'metrics': metrics,
                'events': event(work, 'interpret', '规则式模拟意图' if cfg.mode == 'demo' else '模型返回已校验的结构化意图')}

    def apply_node(work: Work):
        if work.get('halt'):
            return {}
        draft = work['state'].model_copy(deep=True)
        intent = work['intent']
        if intent.action in {'chat', 'clarify'}:
            return {'halt': True, 'status': 'needs_input' if intent.action == 'clarify' else 'completed',
                    'content': intent.clarification or '请提供城市或明确起终点。',
                    'events': event(work, 'apply', '本轮不进行查询')}
        if intent.action == 'export':
            return {'export': True, 'events': event(work, 'apply', '仅导出已有的有效查询事实')}
        try:
            if selection:
                choice = Selection.model_validate(selection)
                candidates = draft.pending.get(choice.role, [])
                selected = next((p for p in candidates if p.id == choice.candidate_id), None)
                if selected is None:
                    raise ValueError('候选已失效或不属于本会话，请刷新并重新选择。')
                setattr(draft, choice.role, selected)
                draft.pending.pop(choice.role)
            invalidated = apply_intent(draft, intent)
        except ValueError as exc:
            return {'halt': True, 'status': 'needs_input', 'content': str(exc),
                    'events': event(work, 'apply', '输入或候选校验失败，保留此前状态')}
        draft.revision += 1
        draft.last_errors = []
        return {'state': draft, 'refresh': intent.action in {'weather', 'route'},
                'events': event(work, 'apply', '已应用变更；失效事实：' + (', '.join(invalidated) or '无'))}

    async def resolve_node(work: Work):
        if work.get('halt') or work.get('export'):
            return {}
        draft = work['state']
        roles = ['origin', 'destination'] if draft.wants_route else (['weather_place'] if draft.wants_weather else [])
        missing = []
        errors = []
        for role in roles:
            place = getattr(draft, role)
            if place:
                continue
            query = getattr(draft, 'weather_query' if role == 'weather_place' else role + '_query')
            if not query:
                missing.append(ROLE_NAMES[role])
                continue
            if role in draft.pending:
                continue
            result = await gateway.invoke('geocode', {'address': query})
            if not result.get('ok'):
                errors.append(result['error']['code'] + '：' + result['error']['message'])
                continue
            candidates = [Place.from_candidate(raw) for raw in result['data'].get('candidates', [])]
            if not candidates:
                missing.append(ROLE_NAMES[role] + '（未找到“' + query + '”，请补充城市和具体地址）')
            elif len(candidates) > 1:
                draft.pending[role] = candidates
            else:
                setattr(draft, role, candidates[0])
        # Even an explicitly selected city center cannot masquerade as a route endpoint.
        for role in ('origin', 'destination') if draft.wants_route else ():
            place = getattr(draft, role)
            if place and place.level in {'国家', '省', '市', '区县', '城市', '区', '县'}:
                setattr(draft, role, None)
                missing.append(ROLE_NAMES[role] + '（当前仅匹配到行政区，请提供具体地点）')
        prune_facts(draft)
        if errors:
            draft.last_errors = errors
            return {'state': draft, 'halt': True, 'status': 'failed', 'content': '\n'.join(errors),
                    'events': event(work, 'resolve', '地点工具失败')}
        if missing or draft.pending:
            parts = ['请补充：' + '、'.join(missing) + '。'] if missing else []
            for role, candidates in draft.pending.items():
                parts.append('请确认' + ROLE_NAMES[role] + '：' + '；'.join(f'{i}. {p.address}' for i, p in enumerate(candidates, 1)))
            return {'state': draft, 'halt': True, 'status': 'needs_input', 'content': '\n'.join(parts),
                    'events': event(work, 'resolve', '等待用户补充或通过候选按钮确认地点')}
        if not roles:
            return {'halt': True, 'status': 'needs_input', 'content': '请先提出天气或路线查询，并提供城市或起终点。'}
        return {'state': draft, 'events': event(work, 'resolve', '必需地点已明确，坐标仅来自工具结果')}

    async def query_node(work: Work):
        if work.get('halt') or work.get('export'):
            return {}
        draft = work['state']
        tasks = []
        if draft.wants_route:
            tasks.append(('route', 'plan_route', {'origin': draft.origin.location, 'destination': draft.destination.location,
                                                'mode': draft.mode, 'preference': draft.preference}))
        if draft.wants_weather:
            places = [('origin', draft.origin), ('destination', draft.destination)] if draft.wants_route else [('place', draft.weather_place)]
            for role, place in places:
                tool = 'query_weather' if draft.target_date == 'current' else 'query_weather_on_date'
                args = {'adcode': place.adcode, 'kind': 'current'} if draft.target_date == 'current' else {'adcode': place.adcode, 'target_date': draft.target_date}
                tasks.append(('weather:' + role, tool, args))
        errors = []
        for key, tool, args in tasks:
            if key in draft.facts and not work.get('refresh'):
                continue
            # Do not present an older success as this attempt's success after a failure.
            draft.facts.pop(key, None)
            result = await gateway.invoke(tool, args)
            if result.get('ok'):
                draft.facts[key] = {'fingerprint': fact_fingerprint(draft, key), 'result': result}
            else:
                message_text = result['error']['code'] + '：' + result['error']['message']
                if result.get('available_dates'):
                    message_text += '；可查询日期：' + '、'.join(result['available_dates'])
                errors.append(message_text)
        draft.last_errors = errors
        return {'state': draft, 'errors': errors, 'status': 'failed' if errors else 'completed',
                'events': event(work, 'query', f'查询完成；失败项{len(errors)}；复用事实保留原查询时间')}

    async def render_node(work: Work):
        if work.get('halt'):
            return {}
        if work.get('export'):
            try:
                body = render_report(work['state'])
            except ValueError as exc:
                return {'content': str(exc), 'status': 'needs_input'}
            result = await gateway.invoke('export_report', {'title': '出行查询报告', 'content': body})
            return {'content': '报告已保存，请点击下载按钮。' if result.get('ok') else '导出失败，请查看工具记录。',
                    'status': 'completed' if result.get('ok') else 'failed',
                    'events': event(work, 'render', '根据有效工具事实生成Markdown，模型不提供事实正文')}
        content = render_facts(work['state'])
        return {'content': content, 'events': event(work, 'render', '按成功工具事实渲染，失败项明确披露')}

    graph = StateGraph(Work)
    for name, node in [('interpret', interpret_node), ('apply', apply_node), ('resolve', resolve_node),
                       ('query', query_node), ('render', render_node)]:
        graph.add_node(name, node)
    graph.add_edge(START, 'interpret')
    for left, right in [('interpret', 'apply'), ('apply', 'resolve'), ('resolve', 'query'), ('query', 'render')]:
        graph.add_edge(left, right)
    graph.add_edge('render', END)
    result = await graph.compile().ainvoke({'state': old.model_copy(deep=True), 'events': [], 'metrics': {}, 'errors': []})
    return {'content': result.get('content', ''), 'status': result.get('status', 'completed'),
            'state': result['state'].model_dump(), 'events': result['events'],
            'metrics': {**result.get('metrics', {}), 'elapsed_ms': round((time.monotonic()-started)*1000)}}
