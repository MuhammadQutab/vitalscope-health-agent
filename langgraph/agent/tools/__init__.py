"""The agent's tools: the same 9 tools as the n8n 'research tool' MCP server
(Tavily, Wikipedia, Calculator, Date and Time, 4 notes tools, Health Metrics)."""

from agent.tools.calculator import calculator
from agent.tools.datetime_tool import date_time
from agent.tools.health_metrics import health_metrics
from agent.tools.notes import NOTES_TOOLS, delete_note, list_notes, save_note, search_notes
from agent.tools.tavily_search import tavily_search
from agent.tools.wikipedia_tool import wikipedia_lookup

ALL_TOOLS = [
    tavily_search,
    wikipedia_lookup,
    calculator,
    date_time,
    *NOTES_TOOLS,  # save_note, list_notes, search_notes, delete_note
    health_metrics,
]

__all__ = [
    "ALL_TOOLS",
    "tavily_search",
    "wikipedia_lookup",
    "calculator",
    "date_time",
    "save_note",
    "list_notes",
    "search_notes",
    "delete_note",
    "health_metrics",
]
