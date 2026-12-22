"""Central configuration, read from environment variables (.env supported).

Defaults mirror the n8n workflows 'research tool' and 'client research agent'.
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_DIR = Path(__file__).resolve().parent.parent

# Domain of the agent (same as the n8n agent).
FIELD = "Health and Fitness"

# LLM settings: "gemini" (default) or "openai".
# The n8n agent uses Google Gemini "gemini-3.5-flash-lite".
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini").lower()
MODEL_NAME = os.getenv("MODEL_NAME", "")  # empty -> provider default below
DEFAULT_MODELS = {"gemini": "gemini-3.5-flash-lite", "openai": "gpt-4o-mini"}

# Default time zone (n8n workflow timezone and the agent's default).
DEFAULT_TIMEZONE = os.getenv("DEFAULT_TIMEZONE", "Asia/Karachi")

# Notes database. SQLite file by default; set DATABASE_URL to a Postgres URL in production
# (Neon, Supabase, Render Postgres...). The n8n version keeps notes in a Data Table.
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{PROJECT_DIR / 'notes.db'}")

# n8n: Simple Memory contextWindowLength = 20 (last 20 user turns are sent to the model).
MEMORY_WINDOW = int(os.getenv("MEMORY_WINDOW", "20"))

# n8n: agent maxIterations = 15. One iteration = agent node + tools node, so LangGraph's
# step limit is 2 * 15 + 1 = 31.
MAX_ITERATIONS = int(os.getenv("MAX_ITERATIONS", "15"))
RECURSION_LIMIT = 2 * MAX_ITERATIONS + 1

# ---- Web server (server.py) ----
# Comma-separated list of sites allowed to call the API from a browser, e.g.
# "https://your-site.netlify.app". "*" allows any site (fine for local testing).
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()]
# Secret for POST /notes/reset (the web app's reset button asks for it). Empty = reset disabled.
ADMIN_KEY = os.getenv("ADMIN_KEY", "")
# Requests per IP per minute to /chat (protects your Gemini and Tavily quota).
RATE_LIMIT_PER_MIN = int(os.getenv("RATE_LIMIT_PER_MIN", "15"))
# Idle conversations are dropped from memory after this long, and at most this many are kept.
SESSION_TTL_SECONDS = int(os.getenv("SESSION_TTL_SECONDS", str(2 * 60 * 60)))
MAX_SESSIONS = int(os.getenv("MAX_SESSIONS", "500"))
MAX_INPUT_CHARS = int(os.getenv("MAX_INPUT_CHARS", "4000"))
