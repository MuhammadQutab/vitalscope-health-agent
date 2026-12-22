# VitalScope: Smart Health and Fitness Research and Task Agent

A research and task agent for the **Health and Fitness** domain. One chat message can search the latest news, explain a concept, do date maths and save a note. Built for the *Principles of AI* module, University of Salford (Level 7).

## Live demo

- **Web app:** https://vitalscope-health-agent-web.vercel.app/ (pick *LangGraph agent (Python)* or the n8n agent in the **Agent** dropdown, then try **Full challenge**)
- **LangGraph API (Vercel):** https://vitalscope-health-agent.vercel.app/ (`/health` shows its status)
- **Source:** this repository. The LangGraph agent is in `langgraph/`, the n8n reference workflows are in `n8n/`.

Both services run on free tiers, so the first reply after a quiet period can be slow.

The agent is provided in two forms that use the same six tools, the same system prompt rules and the same Gemini model, and the web UI can talk to either:

| Version | Folder | Orchestration |
|---|---|---|
| **LangGraph agent** (Python, as the brief asks) | `langgraph/` | LangGraph `StateGraph` (agent + tools loop), Gemini, FastAPI server, database notes |
| **n8n agent** (reference model, original demo backend) | `n8n/` | n8n AI Agent node + MCP server, Gemini model |
| **Web UI** | `web/` | Static site; calls whichever agent is configured in `web/app.js` |

## The six tools

| # | Tool | What it does | n8n node / LangGraph tool |
|---|---|---|---|
| 1 | **Tavily Search** | Real-time web search, returns a short answer plus titles, summaries and **source links** | HTTP Request Tool (Tavily API) / `tavily_search` |
| 2 | **Wikipedia** | Background knowledge for explaining concepts | Wikipedia tool / `wikipedia_lookup` |
| 3 | **Calculator** | Multi-step arithmetic. No unrestricted `eval()` | Calculator tool / `calculator` (AST based, only + - * / // % ** and brackets) |
| 4 | **Date and Time** | Current date, time and weekday for any IANA time zone, plus `dayOfMonth` and `daysInMonth` | Code tool (Intl.DateTimeFormat) / `date_time` (zoneinfo) |
| 5 | **Notes Manager** | Save, list, search, delete notes | n8n Data Table tools on `health_notes` / `save_note`, `list_notes`, `search_notes`, `delete_note` on a `health_notes` database table |
| 6 | **Custom tool: Health Metrics** | BMI and category, BMR (Mifflin-St Jeor), maintenance calories, daily water target | Code tool / `health_metrics` |

## The challenge scenario

> Search for the latest news in my field, explain the main concept using Wikipedia, calculate how many days are left until the end of this month, and save a summary to my notes.

The agent completes all of it in **one conversation turn**:

1. `Tavily Search` (topic `news`) returns at least 3 news items with links.
2. `Wikipedia` explains the main concept behind the top story.
3. `Date and Time` returns today's date and days in the month, then `Calculator` works out `days_in_month - day_of_month` (for example `31 - 21 = 10 days`).
4. `Save Note` stores a summary with the source links.
5. The final reply lists the answer, confirms the note and gives a **Sources** list.

Tested run (n8n version): five tool calls (Tavily, Wikipedia, Date and Time, Calculator, Save Note) in a single reply, and the note appears in the `health_notes` table (screenshot below).

## Architecture (LangGraph version)

```
Browser (web/)  --POST /chat {action, sessionId, chatInput}-->  FastAPI (langgraph/server.py)
                                                                      |
                                                       LangGraph StateGraph (langgraph/agent/graph.py)
                                                       agent node (Gemini) <--> tools node (ToolNode)
                                                                      |
                     Tavily | Wikipedia | Calculator | Date and Time | Notes x4 | Health Metrics
                                                                      |
                                                       notes: SQLite locally / free Postgres when hosted
```

- `POST /chat` accepts exactly what the n8n chat webhook accepts and returns `{"output": "..."}`, so the web UI needs only its URL changed.
- `sessionId` becomes the LangGraph `thread_id`: each browser session is one conversation with memory (last 20 user turns, like n8n's Simple Memory).
- Extra endpoints: `GET /health`, `GET /notes`, `POST /notes/reset` (protected by `ADMIN_KEY`, used by the web UI's reset button).
- The system prompt, tool names/outputs, model (`gemini-3.5-flash-lite`), time zone (Asia/Karachi) and iteration limit mirror the n8n agent. Differences: the tools run in-process (no MCP hop) and notes live in SQL instead of an n8n Data Table.

## Architecture (n8n version)

```
Browser (web/)  --POST-->  n8n Chat Trigger  -->  AI Agent (Gemini + memory)
                                                       |  MCP Client
                                                       v
                                          MCP Server Trigger ("research tool")
                      Tavily | Wikipedia | Calculator | Date and Time | Notes x4 | Health Metrics
```

- `n8n/research-tool.json` is the **server**: an MCP Server Trigger exposing the tools.
- `n8n/client-research-agent.json` is the **client**: Chat Trigger, AI Agent, Gemini chat model, window memory and an MCP Client pointing at the server.
- `web/` is a 3 page site (Three.js): `index.html` (chat), `tools.html` (tool carousel) and `lab.html` (Health Metrics calculator).

## Setup: n8n version

Needs an n8n instance (cloud or self-hosted), a [Tavily](https://tavily.com) API key and a [Google Gemini](https://aistudio.google.com) API key.

1. **Data table.** In n8n go to *Personal > Data tables > Create*, name it `health_notes`, add two string columns `title` and `content`.
2. **Server workflow.** Import `n8n/research-tool.json`.
   - Open *Tavily Search*, create a *Header Auth* credential: name `Authorization`, value `Bearer YOUR_TAVILY_KEY`.
   - Open each of the four note nodes (*Save, List, Search, Delete Note*) and select your `health_notes` table.
   - **Publish** the workflow and copy the MCP production URL from the MCP Server Trigger.
3. **Client workflow.** Import `n8n/client-research-agent.json`.
   - In *MCP Client* paste the MCP URL from step 2.
   - In *Google Gemini Chat Model* select your Gemini credential.
   - **Publish** the workflow.
4. **Web UI (optional).** In `web/app.js` set `CHAT_URL` to your chat webhook (the Chat Trigger production URL, ending in `/chat`). Deploy the `web/` folder to any static host (Netlify drop, GitHub Pages).

## Setup: LangGraph version

### Run and test locally

```bash
cd langgraph
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env         # Windows: copy .env.example .env  (add GOOGLE_API_KEY and TAVILY_API_KEY)
python -m pytest -q          # 40 offline tests, no keys needed
python main.py --challenge   # runs the challenge scenario in one conversation
python main.py               # interactive chat
uvicorn server:app --reload  # the HTTP API on http://127.0.0.1:8000
```

A ready-made Google Colab notebook, `langgraph/Health_Research_Agent_LangGraph.ipynb`, installs everything, runs the tests and the challenge scenario (add the two keys under Colab *Secrets*).

### Host the API (Vercel + a free database)

The live demo runs on Vercel's free Hobby plan (no card needed) with a free Neon Postgres database.

1. **Database.** Create a free Postgres database on [Neon](https://neon.tech) (or Supabase) and copy its connection string. If the app cannot connect, turn *Connection pooling* off in Neon's Connect window and copy the direct string.
2. **Vercel.** Sign in with GitHub, *Add New > Project*, pick this repo, set **Root Directory** to `langgraph` (the preset is detected as FastAPI), and add the environment variables below before deploying.
3. **Environment variables** (in Vercel, never in the repo): `GOOGLE_API_KEY`, `TAVILY_API_KEY`, `DATABASE_URL` (the connection string, starting with `postgresql://`), `ADMIN_KEY` (any long random secret), `LLM_PROVIDER` (`gemini`), `ALLOWED_ORIGINS` (your site, for example `https://your-site.netlify.app`, no trailing slash, or `*` while testing). Variables only apply after a redeploy.
4. **Check.** Open `https://YOUR-PROJECT.vercel.app/health`; it should show `"status":"ok"`, both keys set and `"database":"postgresql"`. If the database shows an error type, the connection string is wrong.

Notes on the free serverless setup: the first reply after a quiet period is slower (cold start), and in-process conversation memory can reset when Vercel starts a fresh instance. Saved notes live in Postgres and are not affected. The `render.yaml` file is an alternative blueprint for Render, which asks for a card.

### Use both agents in the web UI

The chat has an **Agent** selector (LangGraph agent / n8n agent). Each agent keeps its own conversation and memory. The LangGraph option stays disabled until you set its URL in `web/app.js`:

```js
var LANGGRAPH_CHAT_URL = "https://YOUR-PROJECT.vercel.app/chat";
```

Then redeploy the `web/` folder (Netlify). While the URL is empty, the page works with the n8n agent only. The **Reset saved notes** button shows only for the LangGraph agent; it asks for the `ADMIN_KEY` and deletes all notes.

## Usage examples

| Ask | Tools used |
|---|---|
| The full challenge scenario above | Tavily, Wikipedia, Date and Time, Calculator, Save Note |
| `Body metrics for 70 kg, 175 cm, age 25, male, moderate activity` | Health Metrics (BMI 22.9, BMR 1674, maintenance 2594 kcal, 2.5 L water) |
| `What time is it in Tokyo?` | Date and Time |
| `List my notes` / `Search my notes for wearable` | Notes Manager |
| `Delete note 2` | Notes Manager (finds the id, then deletes) |
| `What is (2400 - 1850) * 7 / 3?` | Calculator |

## Screenshots

| | |
|---|---|
| ![Home](docs/screenshots/01-home.png) | ![Chat console](docs/screenshots/02-chat-console.png) |
| ![Tools](docs/screenshots/03-tools.png) | ![Health Metrics lab](docs/screenshots/04-health-metrics-lab.png) |

Saved notes in the n8n data table:

![Notes table](docs/screenshots/05-notes-data-table.png)

## Safety and limits

- The calculator never calls `eval()`: the n8n node uses a maths parser and the Python version walks the AST and allows only arithmetic.
- The API limits requests per IP (`RATE_LIMIT_PER_MIN`), caps message length, only allows the origins in `ALLOWED_ORIGINS`, and protects the notes reset with `ADMIN_KEY`. Errors never reveal internals or keys.
- Health Metrics gives general estimates, not medical advice.
- Secrets are not in this repo. Add your own keys as credentials or in `.env`.
- The web UI chat calls a public endpoint (the n8n webhook or the hosted API), so anyone with the page can use your Gemini and Tavily quota. Use your own keys and keep the rate limit on.
- The n8n exports have credential ids removed; re-select credentials after importing.
- The LangGraph version is covered by 40 offline tests (tools, the full graph with a scripted model, and the HTTP API). Live model calls need your API keys.

## Repository layout

```
langgraph/   main.py (CLI), server.py (FastAPI), agent/ (graph, tools, db, config), tests/,
             requirements.txt, .env.example, Health_Research_Agent_LangGraph.ipynb (Colab)
n8n/         research-tool.json, client-research-agent.json (reference model)
web/         index.html, tools.html, lab.html, app.js, styles.css
render.yaml  optional Render blueprint (the live demo uses Vercel)
docs/        screenshots
```
