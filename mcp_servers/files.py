from fastmcp import FastMCP
from app.files import save_report
from app.provider import ok, failed

mcp = FastMCP('TravelFiles')

@mcp.tool()
async def export_report(session_id: str, title: str, content: str) -> dict:
    """用户要求导出时保存Markdown行程单。session_id由应用注入，不由模型生成。内容须包含来源、查询时间和不确定性。"""
    try:
        return ok(save_report(session_id, title, content))
    except ValueError as exc:
        return failed('BAD_EXPORT', str(exc))
    except OSError:
        return failed('WRITE_FAILED', '文件保存失败，请检查磁盘空间与目录权限')

if __name__ == '__main__':
    mcp.run(transport='stdio')
