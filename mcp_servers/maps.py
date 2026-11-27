from typing import Literal
from fastmcp import FastMCP
from app.provider import Amap, ProviderError, failed

mcp = FastMCP('TravelMaps')
provider = Amap()

@mcp.tool()
async def geocode(address: str, city: str = '') -> dict:
    """解析用户明确给出的地点，返回地址、GCJ-02经纬度、行政区编码和匹配级别。多个候选需要用户确认；城市级坐标不是用户的具体出发位置。"""
    if not 1 <= len(address.strip()) <= 200 or len(city) > 80:
        return failed('BAD_ADDRESS', '地址长度不合适')
    try:
        return await provider.geocode(address.strip(), city.strip())
    except ProviderError as exc:
        return failed(exc.code, exc.message)

@mcp.tool()
async def plan_route(origin: str, destination: str,
                     mode: Literal['driving', 'walking'] = 'driving',
                     preference: Literal['recommended', 'less_tolls', 'avoid_highways'] = 'recommended') -> dict:
    """用已确认地点的经纬度查询驾车或步行路线。坐标必须来自地点解析；偏好分别为推荐、少收费、不走高速。时间是查询时估算，不是未来交通预测。"""
    try:
        return await provider.route(origin, destination, mode, preference)
    except ProviderError as exc:
        return failed(exc.code, exc.message)

if __name__ == '__main__':
    mcp.run(transport='stdio')
