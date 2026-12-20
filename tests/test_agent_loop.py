"""The hand-written agent loop (src/agent/loop.py), with a scripted model and the real MCP server
in-process: no Ollama, no network."""

import asyncio
import json
from types import SimpleNamespace

from fastmcp import Client

from agent import loop
from mcp_server.server import build_server


def tool_call(arguments: str) -> SimpleNamespace:
    return SimpleNamespace(
        id="call-1", function=SimpleNamespace(name="get_pipeline_status", arguments=arguments)
    )


class ScriptedModel:
    """Plays the model: returns the given replies in order and records what it was sent."""

    def __init__(self, *replies):
        self.replies, self.sent = list(replies), []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self.create))

    async def create(self, **request):
        self.sent.append(json.loads(json.dumps(request["messages"])))  # a snapshot
        content, calls = self.replies.pop(0)
        message = SimpleNamespace(
            content=content,
            tool_calls=calls,
            model_dump=lambda **_: {"role": "assistant", "content": content},
        )
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def run(model, monkeypatch, question="Why did build-api fail?"):
    monkeypatch.setenv("CHAT_MODEL", "scripted")
    monkeypatch.setattr(loop.llm, "async_client", lambda: model)
    monkeypatch.setattr(loop, "mcp_client", lambda: Client(build_server(auth=None)))
    return asyncio.run(loop.run_agent(question))


def test_tool_result_goes_back_to_the_model(monkeypatch):
    model = ScriptedModel(
        (None, [tool_call('{"pipeline": "build-api"}')]),
        ("build-api failed in unit-tests.", None),
    )
    result = run(model, monkeypatch)
    assert result == {
        "answer": "build-api failed in unit-tests.",
        "tools_called": ["get_pipeline_status"],
    }
    tool_message = model.sent[1][-1]
    assert tool_message["role"] == "tool" and tool_message["tool_call_id"] == "call-1"
    assert json.loads(tool_message["content"])["failed_stage"] == "unit-tests"


def test_invalid_json_arguments_go_back_to_the_model_instead_of_crashing(monkeypatch):
    # Small models sometimes write broken JSON for the arguments. The loop must hand that back
    # as an error the model can read and correct, like a failing tool.
    model = ScriptedModel(
        (None, [tool_call('{"pipeline": "build-api"')]),  # missing }
        (None, [tool_call('{"pipeline": "build-api"}')]),  # corrected
        ("build-api failed in unit-tests.", None),
    )
    result = run(model, monkeypatch)
    assert result["answer"] == "build-api failed in unit-tests."
    assert model.sent[1][-1]["content"].startswith("Tool error:")


def test_a_model_that_never_answers_is_stopped(monkeypatch):
    model = ScriptedModel(*[(None, [tool_call('{"pipeline": "build-api"}')])] * loop.MAX_ITERATIONS)
    result = run(model, monkeypatch)
    assert result["answer"].startswith("(stopped:")
    assert len(result["tools_called"]) == loop.MAX_ITERATIONS
