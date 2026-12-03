"""Unit 6 reference service. Start through the accompanying STDIO client."""
import asyncio
import logging
import sys
from typing import Literal

from fastmcp import FastMCP


logging.basicConfig(stream=sys.stderr, level=logging.INFO)
logger = logging.getLogger(__name__)
mcp = FastMCP("Unit06Lab")


def add_numbers(a: int, b: int) -> int:
    """Ordinary business function: independent of MCP."""
    return a + b


@mcp.tool()
async def add(a: int, b: int) -> dict:
    """Add two integers and return their sum."""
    logger.info("add called")
    return {"ok": True, "data": {"value": add_numbers(a, b)}}


@mcp.tool()
async def calculate(
    a: int, b: int, operation: Literal["add", "divide"] = "add"
) -> dict:
    """Add or divide two integers. Division by zero is a business failure."""
    if operation == "divide" and b == 0:
        return {"ok": False, "error": {"code": "ZERO_DIVISION", "message": "除数不能为零"}}
    value = add_numbers(a, b) if operation == "add" else a / b
    return {"ok": True, "data": {"value": value}}


@mcp.tool()
async def delayed_echo() -> dict:
    """Wait two seconds to support a local timeout experiment; no side effects."""
    await asyncio.sleep(2)
    return {"ok": True, "data": {"value": "finished"}}


if __name__ == "__main__":
    mcp.run(transport="stdio")
