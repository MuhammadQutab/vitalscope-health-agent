from datetime import datetime, timezone
from unittest.mock import patch

import pytest

from agent import config, db
from agent.tools import ALL_TOOLS
from agent.tools.calculator import CalculatorError, calculator, safe_calculate
import json

from agent.tools.datetime_tool import current_time_info, date_time
from agent.tools.health_metrics import compute_metrics, health_metrics
from agent.tools.notes import (
    delete_note_impl,
    list_notes_impl,
    save_note_impl,
    search_notes_impl,
)
from agent.tools.tavily_search import tavily_search
from agent.tools.wikipedia_tool import wikipedia_lookup


def test_tools_match_the_n8n_research_tool_server():
    # n8n: Tavily Search, Wikipedia, Calculator, Date and Time, Save/List/Search/Delete Note, Health Metrics
    assert {t.name for t in ALL_TOOLS} == {
        "tavily_search",
        "wikipedia_lookup",
        "calculator",
        "date_time",
        "save_note",
        "list_notes",
        "search_notes",
        "delete_note",
        "health_metrics",
    }


# ---------- calculator ----------
def test_calculator_basic_and_precedence():
    assert safe_calculate("2 + 3 * 4") == 14
    assert safe_calculate("(2 + 3) * 4") == 20
    assert safe_calculate("2 ^ 10") == 1024  # ^ treated as power
    assert safe_calculate("sqrt(144) + abs(-3)") == 15


def test_calculator_multi_step():
    assert safe_calculate("total = 31; today = 22; total - today") == 9
    assert safe_calculate("a = 5\nb = a * 2\nb + 1") == 11


def test_calculator_tool_output():
    assert calculator.invoke({"expression": "31 - 22"}) == "31 - 22 = 9"
    assert "division by zero" in calculator.invoke({"expression": "1/0"})


@pytest.mark.parametrize(
    "bad",
    [
        "__import__('os').system('echo hi')",
        "open('/etc/passwd')",
        "().__class__.__bases__",
        "[x for x in range(5)]",
        "'a' * 5",
        "import os",
        "lambda: 1",
        "9 ** 9999",
        "x",
        "pi = 3",
    ],
)
def test_calculator_rejects_unsafe_input(bad):
    with pytest.raises(CalculatorError):
        safe_calculate(bad)
    assert calculator.invoke({"expression": bad}).startswith("Calculator error")


# ---------- date and time ----------
def test_datetime_info_for_zone():
    fixed = datetime(2026, 12, 22, 10, 30, tzinfo=timezone.utc)
    info = current_time_info("Asia/Karachi", now=fixed)
    assert info == {
        "timezone": "Asia/Karachi",
        "date": "2026-12-22",
        "time": "15:30:00",  # UTC+5
        "weekday": "Tuesday",
        "dayOfMonth": 22,
        "daysInMonth": 31,
    }
    assert info["daysInMonth"] - info["dayOfMonth"] == 9


def test_datetime_zone_can_change_the_date():
    fixed = datetime(2026, 12, 31, 20, 0, tzinfo=timezone.utc)
    assert current_time_info("UTC", now=fixed)["date"] == "2026-12-31"
    assert current_time_info("Pacific/Auckland", now=fixed)["date"] == "2027-01-01"


def test_datetime_tool_json_output_and_bad_zone():
    assert "Invalid timezone" in date_time.invoke({"timezone": "Mars/Base"})
    data = json.loads(date_time.invoke({"timezone": "UTC"}))
    assert set(data) == {"timezone", "date", "time", "weekday", "dayOfMonth", "daysInMonth"}
    assert json.loads(date_time.invoke({}))["timezone"] == "Asia/Karachi"  # n8n default


# ---------- notes ----------
@pytest.fixture
def notes_db(tmp_path, monkeypatch):
    """Point the notes database at a fresh SQLite file for each test."""
    monkeypatch.setattr(config, "DATABASE_URL", f"sqlite:///{tmp_path / 'notes.db'}")
    return db


def test_notes_save_list_search_delete(notes_db):
    assert "no notes" in list_notes_impl()
    assert "Saved note #1" in save_note_impl("Sleep", "Adults need 7-9 hours")
    assert "Saved note #2" in save_note_impl("Supplements", "Creatine is well studied")

    listing = list_notes_impl()
    assert "2 note(s)" in listing and "Sleep" in listing
    assert listing.index("Supplements") < listing.index("Sleep")  # newest first
    assert "[2]" in list_notes_impl(limit=1) and "[1]" not in list_notes_impl(limit=1)

    assert "Creatine" in search_notes_impl("creatine")  # matches content, case-insensitive
    assert "Sleep" in search_notes_impl("SLEEP")  # matches title
    assert "No notes match" in search_notes_impl("zzz")
    assert "No notes match" in search_notes_impl("100%")  # % is not a wildcard

    assert "Deleted note #1" in delete_note_impl(1)
    assert "No note with id 1" in delete_note_impl(1)
    assert "Sleep" not in list_notes_impl()


def test_notes_ids_never_reused_and_validation(notes_db):
    save_note_impl("a", "a")
    save_note_impl("b", "b")
    delete_note_impl(2)
    assert "Saved note #3" in save_note_impl("c", "c")  # deleted ids are not reused
    assert "Error" in save_note_impl("t", "")
    assert "Error" in search_notes_impl("")


def test_notes_have_n8n_columns_and_reset(notes_db):
    save_note_impl("T", "body")
    save_note_impl("U", "body2")
    notes = db.all_notes()
    assert set(notes[0]) == {"id", "title", "content", "createdAt"}
    assert db.delete_all() == 2
    assert db.all_notes() == [] and "no notes" in list_notes_impl()
    assert db.backend_name() == "sqlite"


def test_postgres_urls_are_normalised():
    assert db.normalize_url("postgres://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert db.normalize_url("postgresql://u:p@h/db?sslmode=require") == "postgresql+psycopg://u:p@h/db?sslmode=require"
    assert db.normalize_url("sqlite:///x.db") == "sqlite:///x.db"


# ---------- health metrics ----------
def test_health_metrics_known_values():
    m = compute_metrics(70, 175, 30, "male", "moderate")
    assert m["bmi"] == 22.9 and m["bmiCategory"] == "Healthy weight"
    assert m["bmrKcal"] == 1649  # 10*70 + 6.25*175 - 5*30 + 5
    assert m["maintenanceCaloriesKcal"] == round(1648.75 * 1.55)
    assert m["waterLitresPerDay"] == 2.5
    assert m["activityLevelUsed"] == "moderate"
    assert compute_metrics(60, 165, 25, "female")["bmrKcal"] == round(600 + 1031.25 - 125 - 161)


def test_health_metrics_validation_and_tool_output():
    with pytest.raises(ValueError):
        compute_metrics(5, 175, 30, "male")
    out = json.loads(
        health_metrics.invoke(
            {"weight_kg": 60, "height_cm": 165, "age": 25, "sex": "female", "activity_level": "light"}
        )
    )
    assert set(out) == {
        "bmi", "bmiCategory", "bmrKcal", "maintenanceCaloriesKcal",
        "activityLevelUsed", "waterLitresPerDay", "note",
    }
    assert "not medical advice" in out["note"]


# ---------- tavily / wikipedia (network mocked) ----------
def test_tavily_without_key(monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    assert "TAVILY_API_KEY" in tavily_search.invoke({"query": "x"})


def test_tavily_formats_results_with_source_links(monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEY", "test")
    fake = {
        "answer": "Short summary",
        "results": [
            {"title": "Sleep study", "url": "https://example.com/a", "content": "Findings", "published_date": "2026-12-20"}
        ]
    }
    with patch("tavily.TavilyClient") as client:
        client.return_value.search.return_value = fake
        out = tavily_search.invoke({"query": "sleep", "topic": "news"})
    assert "Source: https://example.com/a" in out and "Sleep study" in out
    assert "Short answer: Short summary" in out
    kwargs = client.return_value.search.call_args.kwargs
    assert kwargs["topic"] == "news" and kwargs["max_results"] == 5 and kwargs["include_answer"] == "basic"


def test_wikipedia_formats_summary():
    responses = [
        {"query": {"search": [{"title": "Progressive overload"}]}},
        {"query": {"pages": [{"extract": "Progressive overload is a principle."}]}},
    ]
    with patch("agent.tools.wikipedia_tool._get", side_effect=responses):
        out = wikipedia_lookup.invoke({"topic": "progressive overload"})
    assert "Progressive overload is a principle." in out
    assert "Source: https://en.wikipedia.org/wiki/Progressive_overload" in out


def test_wikipedia_no_result_and_error():
    with patch("agent.tools.wikipedia_tool._get", return_value={"query": {"search": []}}):
        assert "No Wikipedia article" in wikipedia_lookup.invoke({"topic": "zzzz"})
    with patch("agent.tools.wikipedia_tool._get", side_effect=RuntimeError("boom")):
        assert "Error" in wikipedia_lookup.invoke({"topic": "x"})
