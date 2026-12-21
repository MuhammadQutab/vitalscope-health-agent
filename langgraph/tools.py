"""The six tools of the Health and Fitness research agent (LangGraph version)."""
import ast
import json
import operator
import os
import calendar
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import requests
import wikipedia
from langchain_core.tools import tool

NOTES_FILE = Path(__file__).parent / "notes.json"


# 1. Tavily Search ---------------------------------------------------------
@tool
def tavily_search(query: str, topic: str = "general") -> str:
    """Real-time web search (Tavily). Use topic='news' for latest news.
    Returns a short answer and results with title, url and content."""
    key = os.environ.get("TAVILY_API_KEY")
    if not key:
        return "TAVILY_API_KEY is not set."
    r = requests.post(
        "https://api.tavily.com/search",
        headers={"Authorization": f"Bearer {key}"},
        json={"query": query, "topic": topic, "max_results": 5, "include_answer": "basic"},
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()
    lines = [f"Answer: {data.get('answer')}"]
    for item in data.get("results", []):
        lines.append(f"- {item['title']} | {item['url']} | {item['content'][:300]}")
    return "\n".join(lines)


# 2. Wikipedia -------------------------------------------------------------
@tool
def wikipedia_lookup(topic: str) -> str:
    """Background knowledge: a short Wikipedia summary of a concept."""
    try:
        page = wikipedia.page(topic, auto_suggest=True)
        return f"{page.title} ({page.url}): {wikipedia.summary(page.title, sentences=5)}"
    except wikipedia.DisambiguationError as e:
        return f"Ambiguous topic. Options: {', '.join(e.options[:8])}"
    except wikipedia.PageError:
        return f"No Wikipedia page found for '{topic}'."


# 3. Calculator (safe, no eval) --------------------------------------------
_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
    ast.USub: operator.neg, ast.UAdd: operator.pos,
}


def _eval(node):
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 100:
            raise ValueError("exponent too large")
        return _OPS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    raise ValueError("unsupported expression")


@tool
def calculator(expression: str) -> str:
    """Multi-step arithmetic such as '(31 - 21) * 2'. Supports + - * / // % ** and brackets."""
    try:
        return str(_eval(ast.parse(expression.strip(), mode="eval")))
    except Exception as e:  # noqa: BLE001
        return f"Calculator error: {e}"


# 4. Date and Time ---------------------------------------------------------
@tool
def date_time(timezone: str = "Asia/Karachi") -> str:
    """Current date, time and weekday for any IANA timezone, plus day_of_month and days_in_month."""
    try:
        now = datetime.now(ZoneInfo(timezone))
    except ZoneInfoNotFoundError:
        return f"Unknown timezone '{timezone}'. Use an IANA name such as Europe/London."
    return json.dumps({
        "timezone": timezone,
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M:%S"),
        "weekday": now.strftime("%A"),
        "day_of_month": now.day,
        "days_in_month": calendar.monthrange(now.year, now.month)[1],
    })


# 5. Notes Manager ---------------------------------------------------------
def _load() -> list:
    return json.loads(NOTES_FILE.read_text()) if NOTES_FILE.exists() else []


def _save(notes: list) -> None:
    NOTES_FILE.write_text(json.dumps(notes, indent=2))


@tool
def save_note(title: str, content: str) -> str:
    """Save a note with a short title and content."""
    notes = _load()
    note_id = max([n["id"] for n in notes], default=0) + 1
    notes.append({"id": note_id, "title": title, "content": content,
                  "createdAt": datetime.now().isoformat(timespec="seconds")})
    _save(notes)
    return f"Saved note {note_id}."


@tool
def list_notes(limit: int = 20) -> str:
    """List the newest notes."""
    return json.dumps(sorted(_load(), key=lambda n: n["id"], reverse=True)[:limit])


@tool
def search_notes(keyword: str) -> str:
    """Search note titles and contents for a keyword (case-insensitive)."""
    k = keyword.lower()
    return json.dumps([n for n in _load() if k in n["title"].lower() or k in n["content"].lower()])


@tool
def delete_note(note_id: int) -> str:
    """Delete a note by id (find the id with list_notes or search_notes first)."""
    notes = _load()
    kept = [n for n in notes if n["id"] != note_id]
    _save(kept)
    return f"Deleted note {note_id}." if len(kept) < len(notes) else f"No note with id {note_id}."


# 6. Custom tool: Health Metrics ---------------------------------------------
@tool
def health_metrics(weight_kg: float, height_cm: float, age: int,
                   sex: str = "male", activity_level: str = "moderate") -> str:
    """BMI, BMI category, BMR (Mifflin-St Jeor), maintenance calories and daily water target.
    activity_level: sedentary, light, moderate, active or very_active."""
    if weight_kg <= 0 or height_cm <= 0 or age <= 0:
        return "weight_kg, height_cm and age must be positive numbers."
    bmi = weight_kg / (height_cm / 100) ** 2
    category = ("Underweight" if bmi < 18.5 else "Healthy weight" if bmi < 25
                else "Overweight" if bmi < 30 else "Obese")
    bmr = 10 * weight_kg + 6.25 * height_cm - 5 * age + (-161 if sex.lower() == "female" else 5)
    factors = {"sedentary": 1.2, "light": 1.375, "moderate": 1.55, "active": 1.725, "very_active": 1.9}
    level = activity_level.lower() if activity_level.lower() in factors else "moderate"
    return json.dumps({
        "bmi": round(bmi, 1), "bmi_category": category, "bmr_kcal": round(bmr),
        "maintenance_calories_kcal": round(bmr * factors[level]), "activity_level_used": level,
        "water_litres_per_day": round(weight_kg * 0.035, 1),
        "note": "General estimates, not medical advice.",
    })


ALL_TOOLS = [tavily_search, wikipedia_lookup, calculator, date_time,
             save_note, list_notes, search_notes, delete_note, health_metrics]
