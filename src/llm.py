"""How every part of the repo reaches the model: one URL, one key, one temperature.

The agents (chat) and RAG (embeddings) talk the **OpenAI-compatible API** (`/v1/chat/completions`,
`/v1/embeddings`). Ollama serves it, and so do vLLM and most hosted APIs. So moving from the
Ollama in this repo to vLLM or a hosted model is configuration, not code:

  LLM_BASE_URL      the API's URL, ending in /v1   (here: ollama-proxy, http(s)://...:11435/v1)
  LLM_API_KEY_FILE  a file holding its key         (here: the key ollama-proxy checks; unset in plain mode)
  LLM_TEMPERATURE   randomness, 0 = least random   (default 0.8)
  CHAT_MODEL, EMBED_MODEL                          the model names that server knows

Course Part 13 (docs/course/13-from-demo-to-real-work.md) walks through such a move.
Ollama's own API (`/api/...`) is still used, but only for Ollama jobs that have no OpenAI
equivalent: the model pin check (scripts/check_models.py) and `make doctor`.
"""

import os

import httpx2  # the HTTP library the openai client is built on
from langchain_openai import ChatOpenAI
from openai import AsyncOpenAI, OpenAI

from security import read_secret, tls_verify

# Made explicit, so behaviour doesn't depend on the server: Ollama's own API defaults to 0.8,
# its OpenAI-compatible API to 1.0, and other servers have their own defaults.
DEFAULT_TEMPERATURE = 0.8


def base_url() -> str:
    url = os.environ.get("LLM_BASE_URL")
    if not url:
        raise RuntimeError(
            "Missing environment variable LLM_BASE_URL. Your .env may be older than "
            "the switch to the OpenAI-compatible API: run `make mode MODE=plain` (or "
            "MODE=keycloak) to copy the current settings; `make doctor` checks it."
        )
    return url


def api_key() -> str:
    """The key from LLM_API_KEY_FILE. In plain mode there is none; the client library still
    wants a value, and the plain proxy ignores it."""
    return read_secret("LLM_API_KEY_FILE") or "no-key-in-plain-mode"


def temperature() -> float:
    return float(os.environ.get("LLM_TEMPERATURE", DEFAULT_TEMPERATURE))


def async_client() -> AsyncOpenAI:
    """For the loop agent: the plain `openai` client, nothing in between."""
    return AsyncOpenAI(
        base_url=base_url(),
        api_key=api_key(),
        http_client=httpx2.AsyncClient(verify=tls_verify(), timeout=120),
    )


def sync_client() -> OpenAI:
    """For RAG: embeddings are computed in plain, synchronous code."""
    return OpenAI(
        base_url=base_url(),
        api_key=api_key(),
        http_client=httpx2.Client(verify=tls_verify(), timeout=120),
    )


def chat_model() -> ChatOpenAI:
    """For the LangGraph agents: LangChain's wrapper around the same API and settings."""
    return ChatOpenAI(
        model=os.environ["CHAT_MODEL"],
        base_url=base_url(),
        api_key=api_key(),
        temperature=temperature(),
        use_responses_api=False,  # chat completions only
        http_client=httpx2.Client(verify=tls_verify(), timeout=120),
        http_async_client=httpx2.AsyncClient(verify=tls_verify(), timeout=120),
    )
