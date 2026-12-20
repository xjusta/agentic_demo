# Part 9: Security: switch to secure mode

> **Part 9 of 14** · Stage 4: Make it safe · About 25 min · Before this: [Part 8](08-langgraph.md) · [All parts](README.md)

**Why:** plain mode trusts everything on your machine. Secure mode adds what production needs:
encrypted connections (TLS), a key for the model proxy and Qdrant, and logins for the agent
through **Keycloak**, an identity provider (the same role Entra ID or Okta play).

## Step 9.1: Switch modes

**Do:**
```
make mode MODE=keycloak
make mode
```

**You should see:** the stack restarts with a fifth container, `keycloak`, and `make mode` shows
`compose.yaml:compose.secure.yaml`. The models and the runbook data are kept, because switching
keeps the volumes. Your old `.env` is saved as `.env.bak`.

**What happened:** `make` created `secrets/`: a private certificate authority (CA), a
certificate per service, and random keys. `secrets/` is in `.gitignore` and never committed.
`.env` now points at those files.

| | Plain | Secure (Keycloak) |
|---|---|---|
| Connections | `http://` | `https://`, checked against `secrets/ca.crt` |
| Model proxy | no key | key in `secrets/ollama_api_key` |
| Qdrant | no key | key in `secrets/qdrant_api_key` |
| Tool server | anyone on this machine | needs a 5-minute token from Keycloak |

**Do:** load the new `.env` in your terminal, then check that the agent still works:
```
set -a; source .env; set +a
make run Q="Why did build-api fail?"
```

## Step 9.2: Try to get in without credentials

**Do:**
```
# the model proxy without its key: refused
curl -s -w ' %{http_code}\n' --cacert secrets/ca.crt https://127.0.0.1:11435/api/tags

# the tool server without a token: refused
curl -s -o /dev/null -w '%{http_code}\n' --cacert secrets/ca.crt -X POST https://127.0.0.1:8000/mcp

# the model proxy with its key, but a forbidden call (download a model): refused
curl -s -w ' %{http_code}\n' --cacert secrets/ca.crt \
  -H "Authorization: Bearer $(cat secrets/ollama_api_key)" \
  https://127.0.0.1:11435/api/pull -d '{"model": "x"}'
```

**You should see:** `missing or wrong API key 401`, then `401`, then
`not an allowed Ollama endpoint 403`.

## Step 9.3: Get a token like the agent does

**Do:**
```
curl -s --cacert secrets/ca.crt \
  https://127.0.0.1:8443/realms/incident-triage/protocol/openid-connect/token \
  -d grant_type=client_credentials -d client_id=triage-agent \
  -d client_secret="$(cat secrets/keycloak_client_secret)" \
  | python3 -c '
import json, sys, base64
reply = json.load(sys.stdin)
payload = reply["access_token"].split(".")[1]
claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
print("expires in", reply["expires_in"], "s | scope:", claims["scope"], "| audience:", claims["aud"])'
```

**You should see:** `expires in 300 s | scope: pipelines:read runbooks:read | audience: incident-triage-mcp`
(the two scopes may come in either order).

**What happened:** the agent proved who it is (client ID and secret) and got a **JWT**: a signed
token that expires in 5 minutes. The tool server checks the signature with Keycloak's public
keys. Each **scope** unlocks one tool: a token without `runbooks:read` doesn't even see
`search_runbooks`. The agent fetches and renews tokens itself (`src/security.py`).

**Read next:** [security](../deep-dives/security.md) explains every layer, and
[request flows](../deep-dives/request-flows.md) shows
who talks to whom, with which credential.

**Check yourself:** why only 5 minutes?

<details><summary>Answer</summary>

A stolen token is useful only until it expires. The client secret never travels to the tool
server, and an admin can disable the client in Keycloak to cut the agent off within minutes.
</details>

> **At work:** Keycloak stands in for the company identity provider (Entra ID, Okta). The files in
> `secrets/` stand in for Vault or the cloud's secret manager, and the dev CA for the company PKI
> or a service mesh. Moving there is configuration, not code: the variables are listed in
> [production gaps, section 1](../deep-dives/production-gaps.md).

---

**Next:** [Part 10: Prompt injection](10-prompt-injection.md) → · ← [Part 8](08-langgraph.md) · [All parts](README.md)

**Stuck?** Run `make doctor`, then see [troubleshooting](../reference/troubleshooting.md). **Go deeper:** [security, every layer](../deep-dives/security.md).
