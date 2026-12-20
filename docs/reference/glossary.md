# Glossary

Every AI term the course uses, and the part that explains it. A piece of software rather than
a term (Grype, Caddy, uv, ...)? See the [tech stack](tech-stack.md).

| Term | Meaning |
|---|---|
| **Agent** | code that loops: ask the model, run the tools it requests, give it the results, until it answers. [Part 6](../course/06-agent-loop.md) |
| **Chunk** | a piece of a document, here one runbook section, searched and given to the model on its own. [Part 4](../course/04-rag.md) |
| **Embedding** | a list of numbers (here 768) that represents a text's meaning; similar meanings get close numbers. [Part 4](../course/04-rag.md) |
| **Eval** | a fixed set of questions with pass/fail checks, run repeatedly to measure an agent. [Part 7](../course/07-evals.md) |
| **Hallucination** | a confident, made-up answer. [Part 2](../course/02-language-model.md) |
| **Ingest** | chunk, embed and store documents so they can be searched. [Part 4](../course/04-rag.md) |
| **JWT** | a signed, expiring token that proves who the caller is and what it may do. [Part 9](../course/09-secure-mode.md) |
| **Keycloak** | an identity provider: issues tokens to clients that prove who they are. [Part 9](../course/09-secure-mode.md) |
| **LangChain** | a library of building blocks for LLM applications (model clients, messages, tools). [Part 8](../course/08-langgraph.md) |
| **LangGraph** | a framework that builds agents as graphs of nodes and edges, with pause and resume. [Part 8](../course/08-langgraph.md) |
| **LLM** | large language model: a program that continues text, trained on a lot of text. [Part 2](../course/02-language-model.md) |
| **MCP** | Model Context Protocol: a standard API for listing and calling tools. [Part 5](../course/05-mcp.md) |
| **Model / weights** | the file of numbers an LLM learned; `llama3.2:3b` has 3 billion. [Part 2](../course/02-language-model.md) |
| **OpenAI-compatible API** | the `/v1/chat/completions` and `/v1/embeddings` request format that most model servers and hosted APIs accept, vLLM and Ollama included; this repo uses it everywhere. [Part 2](../course/02-language-model.md) |
| **Ollama** | the server that runs models and answers HTTP requests; runs on any laptop, with or without a GPU. [Part 2](../course/02-language-model.md) |
| **Prompt** | everything sent to the model: system prompt, conversation, tool results. [Part 6](../course/06-agent-loop.md) |
| **Prompt injection** | text in the model's input that tries to give it new instructions. [Part 10](../course/10-prompt-injection.md) |
| **Qdrant** | the vector database used here. [Part 4](../course/04-rag.md) |
| **RAG** | retrieval-augmented generation: find relevant text first, then answer from it. [Part 4](../course/04-rag.md) |
| **Scope** | a permission inside a token; here one per tool. [Part 9](../course/09-secure-mode.md) |
| **System prompt** | the hidden first message with the model's role and rules. [Part 6](../course/06-agent-loop.md) |
| **Temperature** | how random the model's choice of each next word is; 0 is the least random. [Part 2](../course/02-language-model.md) |
| **Token (model)** | a piece of a word; models read and write in tokens (speed is measured in tokens per second, hosted APIs bill per token). [Part 2](../course/02-language-model.md) |
| **Token (security)** | a credential, here a JWT. [Part 9](../course/09-secure-mode.md) |
| **Tool** | a function the model can ask the agent to run, described by name, description and parameters. [Part 3](../course/03-tools.md) |
| **Vector database** | a database that finds stored items closest in meaning to a query. [Part 4](../course/04-rag.md) |
| **vLLM** | a model server built for many users at once on GPU servers; the usual production choice instead of Ollama. [Part 13](../course/13-from-demo-to-real-work.md) |
