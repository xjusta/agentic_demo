# Part 5: MCP: serving tools over the network

> **Part 5 of 14** · Stage 2: The building blocks · About 15 min · Before this: [Part 4](04-rag.md) · [All parts](README.md)

**Why:** the agent doesn't import the tool functions. It calls them over HTTP, through the
`mcp-server` container. **MCP** (Model Context Protocol) is a standard API for tools whose
caller is a model: a client asks "which tools do you have?", then "call this one with these
arguments".

## Step 5.1: Ask the server what it offers

**Do:** (with `.env` loaded, see [Step 4.3](04-rag.md#step-43-search))
```
PYTHONPATH=src uv run python -c '
import asyncio
from security import mcp_client
async def main():
    async with mcp_client() as client:
        for tool in await client.list_tools():
            print(tool.name, "-", tool.description.splitlines()[0])
asyncio.run(main())'
```

**You should see:**
```
get_pipeline_status - Get the current state of a CI pipeline by name ...
search_runbooks - Search the team's incident runbooks. ...
```

**What happened:** that list, with the parameter schemas, is exactly what the agent passes to
the model. The agent knows only the server's URL (`MCP_SERVER_URL` in `.env`), not the tools
themselves.

## Step 5.2: Read the server

**Do:** open `src/mcp_server/server.py` and find `build_server`.

**What happened:** one line, `mcp.tool(get_pipeline_status, ...)`, turns a plain function into a
network tool. The type hints become the parameter schema, and the docstring becomes the
description. Also note `READ_ONLY`: every tool here only reads, and a test fails if someone adds
one that doesn't say so.

**Check yourself:** why put tools behind a server instead of importing them into the agent?

<details><summary>Answer</summary>

The same reasons you put any capability behind an API. Tools can live on another machine, be
shared by many agents, be secured and logged in one place, and be changed without redeploying
the agents.
</details>

> **At work:** Many products ship an MCP server (GitHub, GitLab, Atlassian, Kubernetes, the cloud
> providers), and IDE assistants and agent platforms are MCP clients. A team writes one server
> for an internal system, and every agent can use it. Treat a third-party MCP server like any
> dependency: pin its version, review it, and give it the least access that works.

---

**Next:** [Part 6: The agent loop](06-agent-loop.md) → · ← [Part 4](04-rag.md) · [All parts](README.md)

**Stuck?** Run `make doctor`, then see [troubleshooting](../reference/troubleshooting.md). **Go deeper:** [agents, section 2: the MCP server](../deep-dives/agents.md).
