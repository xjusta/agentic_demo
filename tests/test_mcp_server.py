import asyncio

from fastmcp import Client

from mcp_server.server import build_server

# Auth off, built here rather than imported from the module: the module's server reads
# MCP_JWKS_URI from the environment, so a shell with the secure-mode .env loaded would turn
# auth on and hide every tool. tests/test_security.py covers the server with auth on.
mcp = build_server(auth=None)


def test_server_lists_both_tools():
    async def run():
        async with Client(mcp) as client:  # in-process: no network, no Ollama
            return {t.name for t in await client.list_tools()}

    assert run_sync(run) == {"get_pipeline_status", "search_runbooks"}


def test_pipeline_tool_call_over_mcp():
    async def run():
        async with Client(mcp) as client:
            return await client.call_tool("get_pipeline_status", {"pipeline": "build-api"})

    result = run_sync(run)
    assert result.structured_content["failed_stage"] == "unit-tests"


def run_sync(fn):
    return asyncio.run(fn())
