"""src/llm.py: the one place that says how to reach the model (OpenAI-compatible API)."""

import pytest

import llm


def test_plain_mode_sends_a_placeholder_key(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY_FILE", raising=False)
    assert llm.api_key() == "no-key-in-plain-mode"   # the client needs a value; the proxy ignores it


def test_secure_mode_reads_the_key_from_its_file(monkeypatch, tmp_path):
    key = tmp_path / "key"
    key.write_text("k3y-for-the-proxy\n")
    monkeypatch.setenv("LLM_API_KEY_FILE", str(key))
    assert llm.api_key() == "k3y-for-the-proxy"


def test_temperature_is_explicit_and_configurable(monkeypatch):
    monkeypatch.delenv("LLM_TEMPERATURE", raising=False)
    assert llm.temperature() == 0.8                    # never the server's own default
    monkeypatch.setenv("LLM_TEMPERATURE", "0")
    assert llm.temperature() == 0.0


def test_missing_base_url_says_how_to_fix_it(monkeypatch):
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="make mode"):
        llm.base_url()


def test_every_client_uses_the_same_settings(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "http://example.invalid:9/v1")
    monkeypatch.setenv("CHAT_MODEL", "some-model")
    monkeypatch.delenv("LLM_API_KEY_FILE", raising=False)
    for client in (llm.sync_client(), llm.async_client()):
        assert str(client.base_url).rstrip("/") == "http://example.invalid:9/v1"
    chat = llm.chat_model()
    assert chat.model_name == "some-model" and chat.temperature == 0.8
    assert chat.use_responses_api is False             # Chat Completions: what Ollama and vLLM serve
