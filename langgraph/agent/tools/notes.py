"""Tool 5: Notes Manager - four tools like the n8n workflow:
Save Note, List Notes, Search Notes, Delete Note.

Notes live in a database (see agent/db.py): SQLite locally, free hosted Postgres in production.
Each note has: id, title, content, createdAt.
"""

from langchain_core.tools import tool

from agent import db


def _format(note: dict) -> str:
    return f"[{note['id']}] {note['title']} ({note['createdAt']})\n    {note['content']}"


# ---- plain-Python implementations (also used directly by the tests) ----
def save_note_impl(title: str, content: str) -> str:
    if not content or not content.strip():
        return "Error: 'content' is required to save a note."
    note = db.add_note((title or content[:40]).strip(), content.strip())
    return f"Saved note #{note['id']}: {note['title']}"


def list_notes_impl(limit: int = 20) -> str:
    notes = db.recent_notes(limit)
    if not notes:
        return "You have no notes yet."
    return f"{len(notes)} note(s), newest first:\n" + "\n".join(_format(n) for n in notes)


def search_notes_impl(keyword: str) -> str:
    if not keyword or not keyword.strip():
        return "Error: 'keyword' is required to search notes."
    found = db.find_notes(keyword.strip())
    if not found:
        return f"No notes match '{keyword}'."
    return f"{len(found)} match(es) for '{keyword}':\n" + "\n".join(_format(n) for n in found)


def delete_note_impl(note_id: int) -> str:
    if db.delete_note_by_id(note_id):
        return f"Deleted note #{note_id}."
    return f"No note with id {note_id}."


# ---- LangChain tools ----
@tool
def save_note(title: str, content: str) -> str:
    """Save a new note. `title` is a short title; `content` is the full text of the note or summary."""
    return save_note_impl(title, content)


@tool
def list_notes(limit: int = 20) -> str:
    """List the newest saved notes (default 20). Shows each note's id, title, date and content."""
    return list_notes_impl(limit)


@tool
def search_notes(keyword: str) -> str:
    """Search saved notes for a word or phrase in the title or content."""
    return search_notes_impl(keyword)


@tool
def delete_note(note_id: int) -> str:
    """Delete one note by its id number, taken from list_notes or search_notes."""
    return delete_note_impl(note_id)


NOTES_TOOLS = [save_note, list_notes, search_notes, delete_note]
