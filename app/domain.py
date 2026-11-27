"""Business state independent of model messages and transport protocols.

Like Java DTOs, Pydantic models define a boundary: unknown model fields are rejected.
Only application code creates resolved places and successful facts.
"""
import hashlib
import json
from datetime import date, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.config import now

Role = Literal['origin', 'destination', 'weather_place']


class Intent(BaseModel):
    model_config = ConfigDict(extra='forbid')
    action: Literal['chat', 'weather', 'route', 'update', 'export', 'clarify']
    origin: str | None = Field(default=None, max_length=200)
    destination: str | None = Field(default=None, max_length=200)
    weather_location: str | None = Field(default=None, max_length=200)
    date_expression: str | None = Field(default=None, max_length=40)
    mode: Literal['driving', 'walking'] | None = None
    preference: Literal['recommended', 'less_tolls', 'avoid_highways'] | None = None
    ask_weather: bool | None = None
    clarification: str | None = Field(default=None, max_length=500)


class Place(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str
    address: str
    location: str
    adcode: str
    level: str

    @classmethod
    def from_candidate(cls, raw: dict):
        identity = json.dumps(raw, ensure_ascii=False, sort_keys=True)
        return cls(id=hashlib.sha256(identity.encode()).hexdigest()[:16],
                   **{k: str(raw.get(k) or '') for k in ('address', 'location', 'adcode', 'level')})


class Selection(BaseModel):
    model_config = ConfigDict(extra='forbid')
    role: Role
    candidate_id: str = Field(min_length=16, max_length=16, pattern=r'^[0-9a-f]{16}$')


class TripState(BaseModel):
    model_config = ConfigDict(extra='forbid')
    schema_version: Literal[2] = 2
    origin_query: str = ''
    destination_query: str = ''
    weather_query: str = ''
    origin: Place | None = None
    destination: Place | None = None
    weather_place: Place | None = None
    target_date: str = 'current'
    mode: Literal['driving', 'walking'] = 'driving'
    preference: Literal['recommended', 'less_tolls', 'avoid_highways'] = 'recommended'
    wants_route: bool = False
    wants_weather: bool = False
    pending: dict[str, list[Place]] = Field(default_factory=dict)
    facts: dict = Field(default_factory=dict)
    last_errors: list[str] = Field(default_factory=list)
    revision: int = 0


def resolve_date(expression: str, today: date | None = None) -> str:
    """Resolve only explicit supported relative words or strict ISO dates in CST."""
    today = today or date.fromisoformat(now()[:10])
    expression = expression.strip()
    if expression in {'当前', '现在', '实况', 'current'}:
        return 'current'
    offsets = {'今天': 0, '明天': 1, '后天': 2}
    if expression in offsets:
        return (today + timedelta(days=offsets[expression])).isoformat()
    parsed = date.fromisoformat(expression)
    if parsed.isoformat() != expression:
        raise ValueError('日期请使用YYYY-MM-DD格式')
    return parsed.isoformat()


def fact_fingerprint(state: TripState, key: str) -> str | None:
    if key == 'route':
        if not state.origin or not state.destination:
            return None
        parts = [state.origin.location, state.destination.location, state.mode, state.preference]
    elif key.startswith('weather:'):
        role = key.partition(':')[2]
        place = getattr(state, 'weather_place' if role == 'place' else role, None)
        if not place:
            return None
        parts = [place.adcode, state.target_date]
    else:
        return None
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def prune_facts(state: TripState) -> list[str]:
    """Invalidate facts by their actual dependencies, not by chat history length."""
    invalidated = []
    for key in list(state.facts):
        if state.facts[key].get('fingerprint') != fact_fingerprint(state, key):
            invalidated.append(key)
            del state.facts[key]
    return invalidated
