"""Tool 1: get_pipeline_status. Mocked data: there is no real CI system behind it."""

import re
from typing import TypedDict

# The model picks the argument, so treat it as untrusted input. Today it only indexes a dict,
# but a real CI integration would put it in a URL or an API call: validate before that happens.
_VALID_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,63}")


class PipelineStatus(TypedDict):
    pipeline: str
    status: str  # "passed" | "failed" | "running"
    last_run: str  # ISO 8601 timestamp
    failed_stage: str | None  # None unless status == "failed"


# A fixed table keeps the demo (and the evals) deterministic.
_PIPELINES: dict[str, PipelineStatus] = {
    "build-api": {
        "pipeline": "build-api",
        "status": "failed",
        "last_run": "2026-10-10T08:42:00Z",
        "failed_stage": "unit-tests",
    },
    "deploy-web": {
        "pipeline": "deploy-web",
        "status": "failed",
        "last_run": "2026-10-10T09:15:00Z",
        "failed_stage": "deploy",
    },
    "nightly-tests": {
        "pipeline": "nightly-tests",
        "status": "passed",
        "last_run": "2026-10-10T02:00:00Z",
        "failed_stage": None,
    },
    "payments-release": {
        "pipeline": "payments-release",
        "status": "running",
        "last_run": "2026-10-10T10:05:00Z",
        "failed_stage": None,
    },
    "infra-terraform": {
        "pipeline": "infra-terraform",
        "status": "failed",
        "last_run": "2026-10-09T22:30:00Z",
        "failed_stage": "terraform-plan",
    },
}


def get_pipeline_status(pipeline: str) -> PipelineStatus:
    """Get the current state of a CI pipeline by name (for example build-api or deploy-web).

    Returns whether its latest run passed, failed or is running, when it ran, and which stage
    failed. This is the ONLY source for that: runbooks cannot tell you. Call it first whenever
    the question names a pipeline.

    An unknown name returns status "unknown" instead of raising, so the model can read the
    result and recover (for example by asking the user) rather than the loop crashing.
    """
    key = pipeline.strip().lower()
    if _VALID_NAME.fullmatch(key) and key in _PIPELINES:
        return dict(_PIPELINES[key])  # type: ignore[return-value]  # copy: callers can't mutate our table
    # Echo back at most 64 characters, so a long injected string is not reflected into the
    # model's context.
    return {"pipeline": pipeline[:64], "status": "unknown", "last_run": "", "failed_stage": None}
