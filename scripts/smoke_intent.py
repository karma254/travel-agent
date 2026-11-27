"""Explicit live smoke test of the final workflow's exact model/schema contract."""
import argparse
import asyncio
from dataclasses import replace

from app.config import Settings
from app.domain import TripState, resolve_date
from app.intent import interpret


async def main():
    parser = argparse.ArgumentParser(description='Validate forced structured intent with the real model; consumes API quota.')
    parser.add_argument('--live', action='store_true', help='Required opt-in to a real, potentially paid model request')
    args = parser.parse_args()
    if not args.live:
        parser.error('Pass --live to explicitly authorize this real model smoke test.')
    cfg = replace(Settings.load(), mode='live')
    if not cfg.model_key or not cfg.model_url:
        raise SystemExit('Configure QWEN_API_KEY and QWEN_BASE_URL first.')
    try:
        intent, metrics = await interpret(cfg, TripState(), [], '查询北京明天的天气')
    except Exception as exc:
        raise SystemExit('Intent smoke failed: ' + type(exc).__name__ + '. Check model tool-choice/schema support.') from None
    print(intent.model_dump_json(indent=2))
    print('Usage:', metrics.get('usage'))
    if intent.action != 'weather' or '北京' not in (intent.weather_location or ''):
        raise SystemExit('FAILED: intent did not identify the requested weather location.')
    if not intent.date_expression or resolve_date(intent.date_expression) != resolve_date('明天'):
        raise SystemExit('FAILED: target date did not match tomorrow in CST.')
    print('PASS: forced structured intent and date were validated; no map request was made.')


if __name__ == '__main__':
    asyncio.run(main())
