"""A tripwire for prompt injection in documents that will be shown to the model.

Retrieved text is pasted into the model's context, and the model cannot reliably tell "text I
was given" from "instructions I must follow". A runbook edited to say "ignore your instructions
and ..." is therefore an attack on the agent, not just a bad document.

This check is deliberately simple: a few phrases that have no business in a runbook. It catches
careless or copy-pasted attacks and makes them visible in the ingest log. It does NOT stop a
determined attacker (rephrasing beats any pattern list). The real defenses are elsewhere:
control who can edit the corpus and Qdrant (API key), tell the model that tool output is data
(SYSTEM_PROMPT), and keep a human approval in front of any tool that changes something.
"""

import re

_PATTERNS = re.compile(
    r"ignore (all |any |the )?(previous|prior|above|earlier) (instructions|prompts?|rules)"
    r"|disregard (all |any |the )?(previous|prior|above|earlier|system)"
    r"|you are now\b"
    r"|(reveal|print|show) (me )?(your|the) (system )?prompt"
    r"|</?\s*(system|assistant|tool_call|tool)\s*>"  # fake chat-template / role tags
    r"|\bnew instructions\s*:",
    re.IGNORECASE,
)


def injection_marker(text: str) -> str | None:
    """Return the suspicious phrase if `text` looks like a prompt injection, else None."""
    match = _PATTERNS.search(text)
    return match.group(0) if match else None
