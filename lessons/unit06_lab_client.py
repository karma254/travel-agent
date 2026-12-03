"""Executable reference and contract checks for Unit 6 (FastMCP 2.14.5)."""
import asyncio
import json
import sys
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport


ROOT = Path(__file__).resolve().parents[1]


def business_result(response) -> dict:
    if response.is_error:
        raise RuntimeError("MCP tool execution failed")
    for value in (response.data, response.structured_content):
        if isinstance(value, dict) and "ok" in value:
            return value
    for block in response.content:
        if getattr(block, "type", None) == "text":
            value = json.loads(block.text)
            if isinstance(value, dict) and "ok" in value:
                return value
    raise ValueError("Missing business result envelope")


async def main():
    transport = StdioTransport(
        command=sys.executable,
        args=["-m", "lessons.unit06_lab_server"],
        cwd=str(ROOT),
        env={"PYTHONUTF8": "1"},
    )
    async with Client(transport, timeout=5) as client:
        tools = {tool.name: tool for tool in await client.list_tools()}
        for tool in tools.values():
            print(json.dumps({"name": tool.name, "description": tool.description,
                              "inputSchema": tool.inputSchema}, ensure_ascii=False, indent=2))
        assert {"add", "calculate", "delayed_echo"} <= tools.keys()
        assert set(tools["add"].inputSchema["required"]) == {"a", "b"}
        operation = tools["calculate"].inputSchema["properties"]["operation"]
        assert set(operation["enum"]) == {"add", "divide"}
        assert operation["default"] == "add"
        print("PASS discovery and schema")

        result = business_result(await client.call_tool("add", {"a": 2, "b": 3}))
        assert result == {"ok": True, "data": {"value": 5}}
        print("PASS add:", result)

        result = business_result(await client.call_tool("calculate", {"a": 8, "b": 2}))
        assert result["data"]["value"] == 10
        result = business_result(await client.call_tool("calculate", {
            "a": 8, "b": 2, "operation": "divide"}))
        assert result["data"]["value"] == 4
        print("PASS default and divide")

        response = await client.call_tool("calculate", {
            "a": 8, "b": 0, "operation": "divide"})
        assert response.is_error is False
        result = business_result(response)
        assert result["ok"] is False and result["error"]["code"] == "ZERO_DIVISION"
        print("PASS business failure:", result)

        for name, arguments in [
            ("add", {"a": "not-an-integer", "b": 2}),
            ("add", {"a": 1}),
            ("calculate", {"a": 1, "b": 2, "operation": "multiply"}),
            ("missing_tool", {}),
        ]:
            response = await client.call_tool(name, arguments, raise_on_error=False)
            assert response.is_error is True
            print("PASS rejected:", name, arguments)

        try:
            await asyncio.wait_for(client.call_tool("delayed_echo", {}), timeout=0.2)
        except TimeoutError:
            print("PASS timeout: outcome unconfirmed; this tool has no side effects")
        else:
            raise AssertionError("Expected timeout")
    print("PASS client context closed; STDIO transport cleanup completed")


if __name__ == "__main__":
    asyncio.run(main())
