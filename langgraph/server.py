"""FastAPI server: hosts the LangGraph agent so the web app can call it over HTTP.

It is a drop-in replacement for the n8n chat webhook the VitalScope web app already uses:

    POST /chat   {"action": "sendMessage", "sessionId": "...", "chatInput": "..."}
              -> {"output": "the agent's reply"}

Other endpoints:
    GET  /health        status (never reveals secrets)
    GET  /notes         saved notes, newest first
    POST /notes/reset   delete ALL notes (needs the X-Admin-Key header = ADMIN_KEY)

Run locally:   uvicorn server:app --reload
"""

import logging
import os
import secrets
import threading
import time
import uuid
from collections import defaultdict, deque

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.errors import GraphRecursionError
from pydantic import BaseModel, ConfigDict

from agent import config, db

log = logging.getLogger("vitalscope")


class ChatRequest(BaseModel):
    """Same body the n8n chat webhook receives. Unknown fields are ignored."""

    model_config = ConfigDict(extra="ignore")

    chatInput: str
    sessionId: str | None = None
    action: str | None = None  # "sendMessage" from the web app; not used


class RateLimiter:
    """Sliding window: at most `limit` requests per `window` seconds per key."""

    def __init__(self, limit: int, window: float = 60.0):
        self.limit, self.window = limit, window
        self._hits: dict[str, deque] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        if self.limit <= 0:
            return True
        now = time.monotonic()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] > self.window:
                hits.popleft()
            if len(hits) >= self.limit:
                return False
            hits.append(now)
            if len(self._hits) > 10_000:  # forget keys that went quiet
                for k in [k for k, v in self._hits.items() if not v or now - v[-1] > self.window]:
                    del self._hits[k]
            return True


class Sessions:
    """Forgets idle conversations so the in-memory checkpointer cannot grow forever."""

    def __init__(self, ttl: float, max_sessions: int):
        self.ttl, self.max_sessions = ttl, max_sessions
        self._seen: dict[str, float] = {}
        self._lock = threading.Lock()

    def touch_and_prune(self, thread_id: str, checkpointer) -> None:
        now = time.monotonic()
        with self._lock:
            self._seen[thread_id] = now
            stale = [t for t, ts in self._seen.items() if now - ts > self.ttl]
            overflow = len(self._seen) - len(stale) - self.max_sessions
            if overflow > 0:
                oldest = sorted((ts, t) for t, ts in self._seen.items() if t not in stale)
                stale += [t for _, t in oldest[:overflow] if t != thread_id]
            for t in stale:
                del self._seen[t]
        for t in stale:
            try:
                checkpointer.delete_thread(t)
            except Exception:  # pragma: no cover - best effort cleanup
                log.warning("could not drop idle session %s", t)


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _final_text(result: dict) -> str:
    for msg in reversed(result["messages"]):
        if isinstance(msg, AIMessage) and not msg.tool_calls:
            text = str(msg.text).strip()
            if text:
                return text
    return "The agent returned an empty reply."


def create_app(
    graph=None,
    allowed_origins: list[str] | None = None,
    rate_limit: int | None = None,
    admin_key: str | None = None,
) -> FastAPI:
    """Build the app. Pass `graph` to inject a prepared agent (the tests do this)."""
    app = FastAPI(title="VitalScope LangGraph agent", version="1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins if allowed_origins is not None else config.ALLOWED_ORIGINS,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-Admin-Key"],
    )

    limiter = RateLimiter(config.RATE_LIMIT_PER_MIN if rate_limit is None else rate_limit)
    sessions = Sessions(config.SESSION_TTL_SECONDS, config.MAX_SESSIONS)
    secret = config.ADMIN_KEY if admin_key is None else admin_key
    state = {"graph": graph}
    build_lock = threading.Lock()

    def get_graph():
        """Build the agent on first use, so the server can start (and /health answer)
        even before the API keys are configured."""
        with build_lock:
            if state["graph"] is None:
                from agent.graph import build_graph

                state["graph"] = build_graph()
            return state["graph"]

    @app.get("/")
    def root():
        return {
            "service": "VitalScope LangGraph agent",
            "endpoints": ["POST /chat", "GET /notes", "POST /notes/reset", "GET /health"],
        }

    def _db_status() -> str:
        # Never let a database problem crash /health; report the error type only (no secrets).
        try:
            return db.backend_name()
        except Exception as exc:  # noqa: BLE001
            return f"error: {type(exc).__name__}"

    @app.get("/health")
    def health():
        return {
            "status": "ok",
            "llm_provider": config.LLM_PROVIDER,
            "model": config.MODEL_NAME or config.DEFAULT_MODELS.get(config.LLM_PROVIDER, ""),
            "llm_key_set": bool(
                os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY")
            ),
            "tavily_key_set": bool(os.getenv("TAVILY_API_KEY")),
            "database": _db_status(),
            "reset_enabled": bool(secret),
        }

    # A plain `def` runs in FastAPI's thread pool, so a slow agent run never blocks other requests.
    @app.post("/chat")
    def chat(body: ChatRequest, request: Request):
        text = body.chatInput.strip()
        if not text:
            raise HTTPException(422, "chatInput must not be empty.")
        if len(text) > config.MAX_INPUT_CHARS:
            raise HTTPException(422, f"chatInput is too long (max {config.MAX_INPUT_CHARS} characters).")
        if not limiter.allow(_client_ip(request)):
            raise HTTPException(429, "Too many requests. Please wait a minute and try again.")

        session_id = (body.sessionId or "").strip()[:100] or f"anon-{uuid.uuid4().hex}"

        try:
            agent = get_graph()
        except Exception:
            log.exception("could not build the agent")
            raise HTTPException(503, "The agent is not configured on the server (check the API keys).")

        sessions.touch_and_prune(session_id, agent.checkpointer)
        run_config = {"configurable": {"thread_id": session_id}, "recursion_limit": config.RECURSION_LIMIT}
        try:
            result = agent.invoke({"messages": [HumanMessage(content=text)]}, run_config)
        except GraphRecursionError:
            return {"output": "I could not finish that within my step limit. Please try a simpler or more specific request."}
        except Exception:
            log.exception("agent run failed")
            raise HTTPException(502, "The agent failed to answer. Please try again.")
        return {"output": _final_text(result)}

    @app.get("/notes")
    def list_notes():
        notes = db.all_notes()
        return {"count": len(notes), "notes": notes}

    @app.post("/notes/reset")
    def reset_notes(x_admin_key: str | None = Header(default=None)):
        if not secret:
            raise HTTPException(403, "Reset is disabled: set ADMIN_KEY on the server.")
        if not x_admin_key or not secrets.compare_digest(x_admin_key.encode(), secret.encode()):
            raise HTTPException(403, "Wrong admin key.")
        return {"deleted": db.delete_all()}

    return app


app = create_app()
