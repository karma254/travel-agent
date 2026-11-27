import asyncio
import time


async def query(label: str):
    print("进入 query", label)
    await asyncio.sleep(0.2)
    return {"label": label, "demo": True}


async def main():
    started = time.perf_counter()
    first = await query("起点")
    second = await query("终点")
    print("顺序", first, second, time.perf_counter() - started)

    started = time.perf_counter()
    results = await asyncio.gather(query("起点"), query("终点"))
    print("并发", results, time.perf_counter() - started)
    try:
        result=await asyncio.wait_for(query("起点"), timeout=0.01)
    except asyncio.TimeoutError:
        print("超时：查询未在0.01秒内完成")
    else:
        print("查询成功", result)


asyncio.run(main())