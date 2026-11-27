import asyncio

from app.provider import ok


class Amap:
    async def geocode(self, address):
        place = {
            "address": "广州塔",
            "adcode": "440105",
        }
        return ok({"candidates": [place]})

    def meta(self):
        return {
            "source": "我写的模拟数据",
            "queried_at": "12:00",
        }

    async def weather(self, adcode, kind):
        data = {"reporttime": "08:00"}
        return ok(data, **self.meta())


async def main():
    provider = Amap()

    # 1. 查地点，先检查查询是否成功。
    result = await provider.geocode("广州塔")
    if not result["ok"]:
        return

    # 2. 取出候选列表，要求恰好有一个地点。
    data = result["data"]
    candidate = data["candidates"]
    if len(candidate) != 1:
        return

    # 3. 从第一个地点取出 adcode，并用它查实况。
    place = candidate[0]
    adcode = place["adcode"]
    weather = await provider.weather(adcode, "current")

    # 4. 检查天气查询结果，再分层取值。
    if not weather["ok"]:
        return

    weather_data = weather["data"]
    print("来源", weather["source"])
    print("发布时间", weather_data["reporttime"])
    print("查询时间", weather["queried_at"])


asyncio.run(main())