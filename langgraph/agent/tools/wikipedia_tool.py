"""Tool 2: Wikipedia - background knowledge (uses the public MediaWiki API)."""

import requests
from langchain_core.tools import tool

API_URL = "https://en.wikipedia.org/w/api.php"
HEADERS = {"User-Agent": "HealthResearchAgent/1.0 (student LangGraph project)"}


def _get(params: dict) -> dict:
    params = {**params, "format": "json", "formatversion": "2"}
    resp = requests.get(API_URL, params=params, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    return resp.json()


@tool
def wikipedia_lookup(topic: str, sentences: int = 8) -> str:
    """Look up background knowledge on a topic from Wikipedia.

    Returns the article title, a plain-text summary, and the article URL. Use it to
    explain the main concept behind a subject (e.g. "Progressive overload").
    """
    try:
        search = _get(
            {"action": "query", "list": "search", "srsearch": topic, "srlimit": 1}
        )
        hits = search.get("query", {}).get("search", [])
        if not hits:
            return f"No Wikipedia article found for '{topic}'."
        title = hits[0]["title"]

        extract = _get(
            {
                "action": "query",
                "prop": "extracts",
                "exintro": 1,
                "explaintext": 1,
                "exsentences": max(1, min(sentences, 20)),
                "titles": title,
                "redirects": 1,
            }
        )
        pages = extract.get("query", {}).get("pages", [])
        summary = (pages[0].get("extract") if pages else "") or "No summary available."
    except Exception as exc:
        return f"Error: Wikipedia lookup failed: {exc}"

    url = "https://en.wikipedia.org/wiki/" + title.replace(" ", "_")
    return f"Wikipedia: {title}\n{summary.strip()}\nSource: {url}"
