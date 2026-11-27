from typing import Literal
from fastmcp import FastMCP
from app.provider import Amap, ProviderError, failed

mcp = FastMCP('TravelWeather')
provider = Amap()

@mcp.tool()
async def query_weather(adcode: str, kind: Literal['current', 'forecast'] = 'current') -> dict:
    """用地点解析工具返回的六位行政区编码查询天气。current 是实况；forecast 返回可用日期的预报，不能覆盖任意未来日期。"""
    try:
        return await provider.weather(adcode, kind)
    except ProviderError as exc:
        return failed(exc.code, exc.message)

@mcp.tool()
async def query_weather_on_date(adcode: str, target_date: str) -> dict:
    """查询明确日期的天气预报。adcode来自地点解析，target_date必须是YYYY-MM-DD。程序只返回该日期的一条预报；超出接口实际日期范围返回OUT_OF_RANGE及available_dates，禁止用实况或其他日期替代。"""
    try:
        return await provider.weather_on_date(adcode, target_date)
    except ProviderError as exc:
        return failed(exc.code, exc.message)

if __name__ == '__main__':
    mcp.run(transport='stdio')
