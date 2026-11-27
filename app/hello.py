import asyncio
import json

async def query_demo(city: str) -> dict:
    await asyncio.sleep(0.1)
    return {"city": city, "temperature": 23, "demo": True}

async def main():
    result = await query_demo("北京")
    print(json.dumps(result, ensure_ascii=False))

asyncio.run(main())