"""Policy checks on the merged Compose config, for both modes (docs/deep-dives/security.md, section 2).

`docker compose config` resolves the overlay and the anchors, so this checks what Docker will
actually run. A change that drops a hardening setting, publishes a port beyond 127.0.0.1, or uses
an unpinned image fails here, before anyone runs `make up`. Skipped when Docker is not installed.
"""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MODES = {"plain": "compose.yaml", "keycloak": "compose.yaml:compose.secure.yaml"}
pytestmark = pytest.mark.skipif(shutil.which("docker") is None, reason="needs the docker CLI")


def config(mode: str) -> dict:
    env = {**os.environ, "COMPOSE_FILE": MODES[mode]}
    out = subprocess.run(
        [
            "docker",
            "compose",
            "--profile",
            "agent",
            "--profile",
            "tools",
            "config",
            "--format",
            "json",
        ],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(out.stdout)


@pytest.fixture(scope="module", params=list(MODES))
def cfg(request) -> dict:
    return config(request.param)


def test_every_service_is_hardened(cfg):
    for name, svc in cfg["services"].items():
        assert svc.get("cap_drop") == ["ALL"], f"{name}: cap_drop"
        assert "no-new-privileges:true" in svc.get("security_opt", []), f"{name}: no-new-privileges"
        assert svc.get("read_only") is True, f"{name}: read_only"
        assert svc.get("user") and not svc["user"].startswith(("0", "root")), f"{name}: user"
        assert svc.get("mem_limit") and svc.get("pids_limit"), f"{name}: resource limits"
        assert svc.get("logging", {}).get("options", {}).get("max-size"), f"{name}: log rotation"


def test_ports_bind_to_localhost_only(cfg):
    for name, svc in cfg["services"].items():
        for port in svc.get("ports", []):
            assert port.get("host_ip") == "127.0.0.1", f"{name}: port {port} is not on 127.0.0.1"


def test_only_the_model_download_has_internet(cfg):
    default = cfg["networks"]["default"]
    assert default["driver_opts"]["com.docker.network.bridge.enable_ip_masquerade"] == "false"
    expected = {
        "ollama-pull": {"downloads"},
        "ollama": {"ollama"},
        "ollama-proxy": {"default", "ollama"},
    }
    for name, svc in cfg["services"].items():
        assert set(svc.get("networks", {})) == expected.get(name, {"default"}), name


def test_only_the_proxy_reaches_ollama(cfg):
    """Ollama has no auth: its network is internal, shared with the proxy only, and its model
    volume is read-only, so nothing can skip the proxy's allowlist or change the weights."""
    assert cfg["networks"]["ollama"]["internal"] is True
    members = {n for n, s in cfg["services"].items() if "ollama" in s.get("networks", {})}
    assert members == {"ollama", "ollama-proxy"}
    [models] = [v for v in cfg["services"]["ollama"]["volumes"] if v["target"] == "/models"]
    assert models.get("read_only") is True


def test_images_are_pinned_or_built_from_pinned_bases(cfg):
    for name, svc in cfg["services"].items():
        if "build" in svc:
            dockerfile = Path(svc["build"]["context"]) / svc["build"].get(
                "dockerfile", "Dockerfile"
            )
            froms = [l for l in dockerfile.read_text().splitlines() if l.startswith("FROM ")]
            assert froms and all("@sha256:" in l for l in froms), (
                f"{name}: unpinned FROM in {dockerfile}"
            )
        else:
            assert "@sha256:" in svc["image"], f"{name}: image {svc['image']} is not pinned"


def test_secure_mode_gives_every_model_client_the_key():
    """The proxy checks the key; each service that calls the model API must have it, as a file."""
    cfg = config("keycloak")

    def sources(svc: dict) -> set[str]:
        return {s["source"] for s in svc.get("secrets", [])}

    assert "ollama_api_key" in sources(cfg["services"]["ollama-proxy"])
    clients = [n for n, s in cfg["services"].items() if "LLM_BASE_URL" in s.get("environment", {})]
    assert set(clients) == {"mcp-server", "agent"}, clients
    for name in clients:
        svc = cfg["services"][name]
        assert svc["environment"]["LLM_BASE_URL"] == "https://ollama-proxy:8443/v1", name
        assert svc["environment"].get("LLM_API_KEY_FILE") == "/run/secrets/ollama_api_key", name
        assert "ollama_api_key" in sources(svc), name


def allowed_paths(caddyfile: str) -> set[str]:
    [line] = [
        l
        for l in (ROOT / "src/ollama" / caddyfile).read_text().splitlines()
        if l.strip().startswith("@allowed path")
    ]
    return set(line.split()[2:])


def test_proxy_allows_only_what_the_repo_uses():
    """The model API (OpenAI-compatible, src/llm.py), the Ollama tags list and health checks.
    Never the model-management API: a client may use the models, not replace them."""
    api = {"/api/version", "/api/tags", "/v1/chat/completions", "/v1/embeddings", "/v1/models"}
    assert allowed_paths("Caddyfile") == api | {"/"}
    assert allowed_paths("Caddyfile.tls") == api  # "/" is the key-free health check there
    for paths in (allowed_paths("Caddyfile"), allowed_paths("Caddyfile.tls")):
        assert not {
            p
            for p in paths
            if p.split("/")[-1] in {"pull", "create", "delete", "copy", "push", "blobs"}
        }


def test_containers_reach_the_model_only_through_the_openai_compatible_api():
    for mode in ("plain", "keycloak"):
        for name, svc in config(mode)["services"].items():
            env = svc.get("environment", {})
            assert "OLLAMA_BASE_URL" not in env, f"{mode}/{name}: use LLM_BASE_URL (src/llm.py)"
            if "LLM_BASE_URL" in env:
                assert env["LLM_BASE_URL"].startswith(
                    ("http://ollama-proxy:", "https://ollama-proxy:")
                ), name
                assert env["LLM_BASE_URL"].endswith("/v1"), name


def test_proxy_reaps_its_healthcheck_children():
    """busybox wget (the proxy's healthcheck) forks ssl_client for https; Caddy as PID 1 never
    reaps it, so without an init every check leaks a process until pids_limit is reached."""
    for mode in ("plain", "keycloak"):
        assert config(mode)["services"]["ollama-proxy"].get("init") is True, mode
