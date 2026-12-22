"""Tool 1: Tavily Search - real-time web information with source links."""

import os
from typing import Literal

from langchain_core.tools import tool


@tool
def tavily_search(
    query: str,
    topic: Literal["general", "news"] = "general",
    max_results: int = 5,
) -> str:
    """Real-time web search (Tavily). Use for the latest news, studies and current facts
    about health and fitness. Use topic="news" for latest news or recent events, otherwise
    "general". Returns a short answer plus results with title, url and content. Always keep
    the url of each result so it can be cited as a source.
    """
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        return "Error: TAVILY_API_KEY is not set. Add it to your .env file."

    try:
        from tavily import TavilyClient

        client = TavilyClient(api_key=api_key)
        # Same request body as the n8n workflow: max_results 5, include_answer "basic".
        response = client.search(
            query=query,
            topic=topic,
            max_results=max(1, min(max_results, 10)),
            include_answer="basic",
        )
    except Exception as exc:  # network, quota, invalid key...
        return f"Error: Tavily search failed: {exc}"

    results = response.get("results", [])
    if not results:
        return f"No results found for '{query}'."

    lines = [f"Tavily results for '{query}' (topic={topic}):"]
    if response.get("answer"):
        lines.append(f"Short answer: {response['answer']}")
    for i, item in enumerate(results, start=1):
        title = item.get("title", "Untitled")
        url = item.get("url", "")
        snippet = (item.get("content") or "").strip().replace("\n", " ")
        if len(snippet) > 500:
            snippet = snippet[:500] + "..."
        published = item.get("published_date")
        date_part = f" (published {published})" if published else ""
        lines.append(f"{i}. {title}{date_part}\n   {snippet}\n   Source: {url}")
    return "\n".join(lines)
