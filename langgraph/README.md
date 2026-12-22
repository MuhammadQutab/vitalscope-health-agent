# VitalScope LangGraph agent (Health and Fitness)

The Python / **LangGraph** version of the Smart Research and Task Agent. It has the six required
tools, keeps one conversation per session, and is served over HTTP with **FastAPI** so the VitalScope
web UI can use it exactly like the n8n workflow. The n8n workflows in `../n8n/` are the reference
model: same tools, same system prompt rules, same Gemini model, same memory window.

## The six tools

| # | Assignment tool | Python tool(s) | n8n node(s) |
|---|-----------------|----------------|-------------|
| 1 | Tavily Search | `tavily_search` (topic news/general, 5 results, short answer, source links) | Tavily Search (HTTP) |
| 2 | Wikipedia | `wikipedia_lookup` (title, summary, URL) | Wikipedia |
| 3 | Calculator | `calculator` (multi-step, **no `eval()`**) | Calculator |
| 4 | Date and Time | `date_time` (JSON: date, time, weekday, `dayOfMonth`, `daysInMonth`; default Asia/Karachi) | Date and Time (Code) |
| 5 | Notes Manager | `save_note`, `list_notes`, `search_notes`, `delete_note` (database table `health_notes`) | Save/List/Search/Delete Note (Data Table) |
| 6 | Custom tool | `health_metrics` (BMI + category, BMR, maintenance calories, water target) | Health Metrics (Code) |

**Calculator without eval().** The expression is parsed with `ast.parse` and walked by hand. Only numbers,
`+ - * / // % **`, parentheses, a short list of maths functions (`sqrt`, `round`, `log`, ...) and the
constants `pi` and `e` are allowed. Attribute access, imports, comprehensions, strings, lambdas and huge
exponents are rejected. Multi-step input works with variables: `total = 31; today = 22; total - today`.

## How it works

```mermaid
graph TD
    S([START]) --> A[agent: Gemini with the tools bound]
    A -- tool calls? yes --> T[tools: ToolNode runs the tools]
    T --> A
    A -- no tool calls --> E([END])
```

| n8n workflow *client research agent* | This project |
|---|---|
| Chat Trigger (public webhook) | `server.py`: `POST /chat` with the same body, reply `{"output": ...}` |
| AI Agent node + system message | `agent` node + `SYSTEM_PROMPT` in `agent/graph.py` (same rules, incl. the challenge-scenario order) |
| Google Gemini Chat Model (`gemini-3.5-flash-lite`) | `ChatGoogleGenerativeAI`, same default model (`agent/llm.py`) |
| Simple Memory (window 20, session id from input) | `MemorySaver` checkpointer, `sessionId` = `thread_id`, last 20 user turns sent to the model |
| `maxIterations` 15 | `recursion_limit` 31 (2 steps per iteration + 1) |
| MCP Client -> *research tool* MCP server | The same tools run in-process (`ToolNode`) |
| Data Table `health_notes` | SQL table `health_notes`: SQLite locally, Postgres when `DATABASE_URL` is set |
| Workflow time zone Asia/Karachi | `DEFAULT_TIMEZONE`; the current date and time are injected into the system prompt every turn |

## Setup

Python 3.10+.

```bash
cd langgraph
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
```

Edit `.env`: `GOOGLE_API_KEY` ([free](https://aistudio.google.com/apikey)) and `TAVILY_API_KEY` ([free tier](https://tavily.com)).
Optional: `LLM_PROVIDER=openai` with `OPENAI_API_KEY`, `MODEL_NAME`, `DATABASE_URL`.

**Google Colab:** upload `Health_Research_Agent_LangGraph.ipynb`, add `GOOGLE_API_KEY` and `TAVILY_API_KEY` under
*Secrets*, and run the cells top to bottom (install, write files, tests, challenge scenario).

## Usage

```bash
python main.py --challenge      # the assignment's challenge scenario, one conversation
python main.py                  # interactive chat (remembers context)
python main.py --ask "What is my BMI? 70 kg, 175 cm, 30 years old, male"
uvicorn server:app --reload     # HTTP API on http://127.0.0.1:8000
```

### Challenge scenario

> "Search for the latest news in my field, explain the main concept using Wikipedia,
> calculate how many days are left until the end of this month, and save a summary to my notes."

Expected tool sequence: `tavily_search` (news) -> `wikipedia_lookup` -> `date_time` -> `calculator`
(`daysInMonth - dayOfMonth`) -> `save_note`, then a final answer with a Sources list.

## HTTP API

| Endpoint | Purpose |
|---|---|
| `POST /chat` | Body `{"action": "sendMessage", "sessionId": "abc", "chatInput": "..."}` (same as the n8n chat webhook). Reply `{"output": "..."}`. |
| `GET /health` | Status, model, whether keys are set (never the keys), database type. |
| `GET /notes` | Saved notes, newest first. |
| `POST /notes/reset` | Delete **all** notes. Needs header `X-Admin-Key: <ADMIN_KEY>`; disabled if `ADMIN_KEY` is empty. |

```bash
curl -X POST http://127.0.0.1:8000/chat -H "Content-Type: application/json" \
  -d '{"action":"sendMessage","sessionId":"demo","chatInput":"What time is it in Tokyo?"}'
```

Protections: per-IP rate limit (`RATE_LIMIT_PER_MIN`), message length cap, CORS limited to `ALLOWED_ORIGINS`,
idle conversations dropped from memory after `SESSION_TTL_SECONDS`, generic error messages (no internals).
Hosting on Vercel with a free Postgres database is described in the [main README](../README.md).

## Tests

```bash
python -m pytest -q
```

40 tests, no API keys or network needed: every tool (including code-injection attempts against the
calculator), the notes database and reset, the whole LangGraph run of the challenge scenario with a
scripted fake model, memory windowing, and the HTTP API (contract with the web app, validation, rate
limit, CORS, protected reset, error handling).

## Project structure

```
langgraph/
├── main.py            # CLI: interactive chat, --challenge, --ask
├── server.py          # FastAPI app (/chat, /health, /notes, /notes/reset)
├── agent/
│   ├── config.py      # settings from environment / .env
│   ├── llm.py         # Gemini / OpenAI factory
│   ├── graph.py       # LangGraph StateGraph, system prompt, memory window
│   ├── db.py          # notes table (SQLAlchemy: SQLite or Postgres)
│   └── tools/         # tavily_search, wikipedia_tool, calculator, datetime_tool, notes, health_metrics
├── tests/
├── requirements.txt
├── .env.example
└── Health_Research_Agent_LangGraph.ipynb
```

## Limitations

- Conversation memory is in-process: it is dropped when the server restarts (notes are in the database and survive).
- `health_metrics` gives general estimates, not medical advice.
- Free serverless hosting has cold starts, so the first request after a pause is slow, and conversation memory can reset when a fresh instance starts (notes persist in Postgres).

## Sample run


Here is the latest health and fitness news, concept breakdown, calendar calculation, and notes update:

Latest Health and Fitness News
1. These 5 Fitness Trends Shaped 2026 — and They Should Have Staying Power

Summary: A look back at how fitness trends shifted toward longevity, wellness, competitive racing, peptides, and data-driven AI insights over traditional high-intensity workouts.

Link: Athletech News

2. Holiday Fitness Trackers Might Increase Stress, Guilt Instead Of Boosting Fitness Goals

Summary: A study highlights that while fitness smartwatches encourage activity, daily metric targets can sometimes trigger user anxiety, guilt, and stress.

Link: U.S. News & World Report

3. Top Health Questions of 2026 Answered

Summary: Experts addressed common inquiries from the year, including the safety and consistent usage of creatine for muscle energy.

Link: University of Rochester Medicine

Concept Explanation: Creatine
Creatine is an organic compound that acts as a popular dietary supplement to help muscles and brain tissue rapidly regenerate adenosine triphosphate (ATP), the primary cellular energy currency. Its phosphorylated form, phosphocreatine, quickly donates phosphate groups to ADP to turn it back into ATP, aiding quick bursts of energy during exercise.

Days Left in the Month Calculation
Today is December 22, 2026. There are 31 days in December.

Calculation: 31 - 22 = 9 days left until the end of this month.

A summary of this information has been successfully saved to your notes.

Sources
Athletech News
U.S. News & World Report
University of Rochester Medicine
Wikipedia - Creatine
