"""自作MCPを、実際のMCPクライアントから標準入出力でつないで確かめる。"""
import asyncio, json, sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]


def test_mcp_roundtrip():
    async def go():
        async with stdio_client(StdioServerParameters(command=sys.executable, args=[str(ROOT / "naiken_mcp.py")])) as (r, w):
            async with ClientSession(r, w) as c:
                await c.initialize()
                names = {t.name for t in (await c.list_tools()).tools}
                assert {"check_property", "build_property", "audit_property", "make_site"} <= names
                ok = json.loads((await c.call_tool("check_property", {"property_id": "testfield_1ldk"})).content[0].text)
                assert ok["ok"] and ok["jo"]
                assert (await c.call_tool("check_property", {"property_id": "../../etc/passwd"})).is_error
    asyncio.run(asyncio.wait_for(go(), 60))
