"""Notes storage: SQLite by default, Postgres when DATABASE_URL points at one.

The table is called `health_notes` (same name as the n8n Data Table) with the columns
id, title, content and created_at. SQLAlchemy Core keeps one code path for both databases,
so a free hosted Postgres (Neon, Supabase, ...) works without code changes.
"""

from datetime import datetime, timezone

from sqlalchemy import Column, Integer, MetaData, Table, Text, create_engine, delete, insert, or_, select
from sqlalchemy.engine import Engine

from agent import config

SEARCH_LIMIT = 20

_metadata = MetaData()
notes_table = Table(
    "health_notes",
    _metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("title", Text, nullable=False),
    Column("content", Text, nullable=False),
    Column("created_at", Text, nullable=False),
    sqlite_autoincrement=True,  # never reuse the id of a deleted note
)

_engines: dict[str, Engine] = {}


def normalize_url(url: str) -> str:
    """Hosts hand out postgres:// or postgresql:// URLs; SQLAlchemy needs the driver name."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix) :]
    return url


def get_engine() -> Engine:
    """One engine per database URL (cached). Creates the table on first use."""
    url = normalize_url(config.DATABASE_URL)
    engine = _engines.get(url)
    if engine is None:
        engine = create_engine(url, pool_pre_ping=True)
        _metadata.create_all(engine)
        _engines[url] = engine
    return engine


def backend_name() -> str:
    return get_engine().dialect.name  # "sqlite" or "postgresql"


def _row(r) -> dict:
    return {"id": r.id, "title": r.title, "content": r.content, "createdAt": r.created_at}


def add_note(title: str, content: str) -> dict:
    created = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with get_engine().begin() as conn:
        result = conn.execute(
            insert(notes_table).values(title=title, content=content, created_at=created)
        )
        note_id = result.inserted_primary_key[0]
    return {"id": note_id, "title": title, "content": content, "createdAt": created}


def recent_notes(limit: int = 20) -> list[dict]:
    query = select(notes_table).order_by(notes_table.c.id.desc()).limit(max(1, limit))
    with get_engine().connect() as conn:
        return [_row(r) for r in conn.execute(query)]


def all_notes() -> list[dict]:
    query = select(notes_table).order_by(notes_table.c.id.desc())
    with get_engine().connect() as conn:
        return [_row(r) for r in conn.execute(query)]


def find_notes(keyword: str) -> list[dict]:
    query = (
        select(notes_table)
        .where(
            or_(
                notes_table.c.title.icontains(keyword, autoescape=True),
                notes_table.c.content.icontains(keyword, autoescape=True),
            )
        )
        .order_by(notes_table.c.id.desc())
        .limit(SEARCH_LIMIT)
    )
    with get_engine().connect() as conn:
        return [_row(r) for r in conn.execute(query)]


def delete_note_by_id(note_id: int) -> bool:
    with get_engine().begin() as conn:
        result = conn.execute(delete(notes_table).where(notes_table.c.id == note_id))
    return result.rowcount > 0


def delete_all() -> int:
    """Used by the reset button. Returns how many notes were deleted."""
    with get_engine().begin() as conn:
        return conn.execute(delete(notes_table)).rowcount
