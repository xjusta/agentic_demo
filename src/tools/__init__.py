"""The two tools of the incident-triage demo. Pure Python: no MCP, no LLM, no framework.

The MCP server (src/mcp_server/, course Part 5) wraps these functions; the agents never import them directly.
Keeping them plain means they are easy to test and reusable outside this demo.
"""

from tools.pipeline_status import get_pipeline_status
from tools.runbooks import search_runbooks

__all__ = ["get_pipeline_status", "search_runbooks"]
