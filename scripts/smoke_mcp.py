import asyncio
import json
from uuid import uuid4
from app.config import Settings
from app.gateway import Gateway, Turn, current_turn

async def main():
    cfg = Settings.load()
    async with Gateway(cfg) as gateway:
        print('Tools:', ', '.join(gateway.catalog))
        token = current_turn.set(Turn(str(uuid4()), 10))
        try:
            geo = await gateway.invoke('geocode', {'address': '北京市'})
            print(json.dumps(geo, ensure_ascii=False, indent=2))
            candidates = geo.get('data', {}).get('candidates', [])
            if not geo.get('ok') or not candidates:
                raise SystemExit('Geocode failed: stop before weather lookup')
            weather = await gateway.invoke('query_weather', {'adcode': candidates[0]['adcode'], 'kind': 'current'})
            print(json.dumps(weather, ensure_ascii=False, indent=2))
            if not weather.get('ok'):
                raise SystemExit('Weather failed')
        finally:
            current_turn.reset(token)

asyncio.run(main())
