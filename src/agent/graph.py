"""Agent 2 of 3: the same agent as loop.py, written as an explicit LangGraph StateGraph.

This is the main lesson. Read it next to loop.py: every piece below replaces a few lines there.

    START -> [model] --tool call?--yes--> [tools] -> back to [model]
                      \\--no--> END

A graph is just the loop drawn as boxes (nodes) and arrows (edges):
  * state  = what is passed around (here: the list of messages, like `messages` in loop.py)
  * node   = a step that reads the state and returns an update to it
  * edge   = which step comes next; a *conditional* edge chooses based on the state
What the framework adds over the loop: you can pause/resume (checkpoints), stream steps, ask a
human to approve a tool call, and branch into several paths without rewriting the control flow.
"""

import os
from collections.abc import Callable
from typing import Literal

from langchain.mcp import MCPAdapter
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_ollama import ChatOllama
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.types import Command, interrupt

from agent.loop import MAX_ITERATIONS, SYSTEM_PROMPT  # same prompt and limit: a fair comparison
from security import mcp_client, ollama_headers, tls_verify  # connection settings only (TLS, token): docs/deep-dives/security.md


def build_graph(tools: list, human_approval: bool = False):
    """Assemble the graph. `tools` are LangChain tools that call the MCP server over HTTP.

    human_approval=True is the stretch goal: an extra node pauses the run before any tool runs
    and waits for a yes/no. It needs a checkpointer, so the paused state has somewhere to live.
    """
    # Replaces: AsyncClient(...) and the hand-built tool schemas in loop.py. bind_tools() turns
    # the tools into the schemas Ollama expects (loop.py: the `tools = [...]` list).
    llm = ChatOllama(model=os.environ["CHAT_MODEL"], base_url=os.environ["OLLAMA_BASE_URL"],
                     client_kwargs={"verify": tls_verify(), "headers": ollama_headers()})
    llm_with_tools = llm.bind_tools(tools)

    # NODE 1: call the model. Replaces: `reply = (await llm.chat(...)).message` and
    # `messages.append(reply)`. We return only the new message; MessagesState appends it.
    async def call_model(state: MessagesState) -> dict:
        reply = await llm_with_tools.ainvoke([SystemMessage(SYSTEM_PROMPT), *state["messages"]])
        return {"messages": [reply]}

    # EDGE LOGIC: replaces `if not reply.tool_calls: return ...` in loop.py.
    # Returns the name of the next node, or END to stop.
    def route_after_model(state: MessagesState) -> str:
        if not state["messages"][-1].tool_calls:
            return END
        return "approve" if human_approval else "tools"

    # STRETCH NODE (no equivalent in loop.py): human approval. interrupt() stops the graph and
    # saves its state in the checkpointer. The caller resumes with Command(resume=True/False)
    # and that value becomes interrupt()'s return value. On resume this node re-runs from the
    # top, so nothing before interrupt() may have side effects.
    def approve(state: MessagesState) -> Command[Literal["tools", "model"]]:
        calls = state["messages"][-1].tool_calls
        if interrupt([{"name": c["name"], "args": c["args"]} for c in calls]):
            return Command(goto="tools")
        # Rejected: every tool call needs an answer message, so tell the model it was denied.
        denied = [ToolMessage("Rejected by the user. Do not retry; answer without this tool.",
                              tool_call_id=c["id"]) for c in calls]
        return Command(goto="model", update={"messages": denied})

    # NODE 2: run the requested tools. Replaces the whole `for call in reply.tool_calls:` block
    # (call the tool over MCP, wrap the result in a "tool" message, append it). ToolNode is
    # prebuilt, and passes tool errors back to the model instead of crashing, like our try/except.
    run_tools = ToolNode(tools)

    graph = StateGraph(MessagesState)
    graph.add_node("model", call_model)
    graph.add_node("tools", run_tools)
    graph.add_edge(START, "model")                         # start by asking the model
    graph.add_conditional_edges("model", route_after_model)  # tool call? -> tools, else END
    graph.add_edge("tools", "model")                       # replaces `for ...:` going round again
    if not human_approval:
        return graph.compile()
    graph.add_node("approve", approve)                     # routes itself via Command(goto=...)
    # In-memory checkpointer: pause/resume works within this process; state is lost on exit.
    return graph.compile(checkpointer=InMemorySaver())


async def run_agent(question: str,
                    ask_human: Callable[[list[dict]], bool] | None = None) -> dict:
    """Answer one question. Returns {"answer": str, "tools_called": [tool names]}.

    Pass ask_human(tool_calls) -> bool to require approval before tools run (evals do not).
    """
    async with MCPAdapter(mcp_client()) as adapter:
        tools = await adapter.list_tools()
        agent = build_graph(tools, human_approval=ask_human is not None)
        try:
            # Replaces MAX_ITERATIONS. One loop = a model step + a tools step (+ approve step),
            # so allow that many graph steps per iteration (plus one for the final answer).
            steps_per_loop = 3 if ask_human else 2
            # thread_id names this conversation in the checkpointer; resuming needs the same id.
            config = {"recursion_limit": steps_per_loop * MAX_ITERATIONS + 1,
                      "configurable": {"thread_id": "triage"}}
            final = await agent.ainvoke({"messages": [HumanMessage(question)]}, config=config)
            while ask_human and final.get("__interrupt__"):  # paused: ask, then resume
                approved = ask_human(final["__interrupt__"][0].value)
                final = await agent.ainvoke(Command(resume=approved), config=config)
        except GraphRecursionError:
            return {"answer": "(stopped: reached the iteration limit without a final answer)",
                    "tools_called": []}

    messages = final["messages"]
    tools_called = [c["name"] for m in messages if isinstance(m, AIMessage) for c in m.tool_calls]
    return {"answer": str(messages[-1].content), "tools_called": tools_called}


if __name__ == "__main__":
    import asyncio
    import sys

    def ask(calls: list[dict]) -> bool:
        print(f"\nThe agent wants to run: {calls}")
        return input("Approve? [y/N] ").strip().lower() == "y"

    args = sys.argv[1:]
    approve_tools = "--approve" in args  # stretch demo: ask before every tool call
    question = " ".join(a for a in args if a != "--approve") or "Why did the build-api pipeline fail?"
    result = asyncio.run(run_agent(question, ask if approve_tools else None))
    print(f"tools: {result['tools_called']}\n\n{result['answer']}")
