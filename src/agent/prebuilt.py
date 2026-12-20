"""Agent 3 of 3: the same agent in one call. This is what you would use day to day.

`create_agent` builds the graph from graph.py for you: a model node, a tool node, and the
"tool call? -> tools, else end" edge. Read graph.py first so you know what is inside the box.

Which API this is, and why: current LangChain docs use `langchain.agents.create_agent`. Many
older tutorials use `langgraph.prebuilt.create_react_agent`; that still exists in the installed
version but is the older entry point, so it is not used here. See docs/deep-dives/agents.md.
"""

import os

from langchain.agents import create_agent
from langchain.mcp import MCPAdapter
from langchain_core.messages import AIMessage, HumanMessage
from langchain_ollama import ChatOllama
from langgraph.errors import GraphRecursionError

from agent.loop import MAX_ITERATIONS, SYSTEM_PROMPT  # same prompt and limit: a fair comparison
from security import mcp_client, ollama_headers, tls_verify  # connection settings only (TLS, token): docs/deep-dives/security.md


async def run_agent(question: str) -> dict:
    """Answer one question. Returns {"answer": str, "tools_called": [tool names]}."""
    async with MCPAdapter(mcp_client()) as adapter:
        tools = await adapter.list_tools()
        model = ChatOllama(model=os.environ["CHAT_MODEL"], base_url=os.environ["OLLAMA_BASE_URL"],
                           client_kwargs={"verify": tls_verify(), "headers": ollama_headers()})

        # The whole agent: model + tools + system prompt. The loop is built in.
        agent = create_agent(model, tools, system_prompt=SYSTEM_PROMPT)
        try:
            final = await agent.ainvoke(
                {"messages": [HumanMessage(question)]},
                config={"recursion_limit": 2 * MAX_ITERATIONS + 1},  # same guard as graph.py
            )
        except GraphRecursionError:
            return {"answer": "(stopped: reached the iteration limit without a final answer)",
                    "tools_called": []}

    messages = final["messages"]
    tools_called = [c["name"] for m in messages if isinstance(m, AIMessage) for c in m.tool_calls]
    return {"answer": str(messages[-1].content), "tools_called": tools_called}


if __name__ == "__main__":
    import asyncio
    import sys

    question = " ".join(sys.argv[1:]) or "Why did the build-api pipeline fail?"
    result = asyncio.run(run_agent(question))
    print(f"tools: {result['tools_called']}\n\n{result['answer']}")
