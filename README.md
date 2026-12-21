# VitalScope: Smart Health and Fitness Research and Task Agent

A research and task agent for the **Health and Fitness** domain. One chat message can search the latest news, explain a concept, do date maths and save a note. Built for the *Principles of AI* module, University of Salford (Level 7).

The agent is provided in two forms that use the same six tools:

| Version | Folder | Orchestration |
|---|---|---|
| **n8n agent** (live demo, used by the web UI) | `n8n/` + `web/` | n8n AI Agent node + MCP server, Gemini model |
| **LangGraph agent** (Python, as the brief asks) | `langgraph/` | LangGraph ReAct graph, Gemini model |

## The six tools

| # | Tool | What it does | n8n node / LangGraph tool |
|---|---|---|---|
| 1 | **Tavily Search** | Real-time web search, returns a short answer plus titles, summaries and **source links** | HTTP Request Tool (Tavily API) / `tavily_search` |
| 2 | **Wikipedia** | Background knowledge for explaining concepts | Wikipedia tool / `wikipedia_lookup` |
| 3 | **Calculator** | Multi-step arithmetic. No unrestricted `eval()` | Calculator tool / `calculator` (AST based, only + - * / // % ** and brackets) |
| 4 | **Date and Time** | Current date, time and weekday for any IANA time zone, plus day of month and days in month | Code tool (Intl.DateTimeFormat) / `date_time` (zoneinfo) |
| 5 | **Notes Manager** | Save, list, search, delete notes | n8n Data Table tools on `health_notes` / JSON file `notes.json` |
| 6 | **Custom tool: Health Metrics** | BMI and category, BMR (Mifflin-St Jeor), maintenance calories, daily water target | Code tool / `health_metrics` |

## The challenge scenario

> Search for the latest news in my field, explain the main concept using Wikipedia, calculate how many days are left until the end of this month, and save a summary to my notes.

The agent completes all of it in **one conversation turn**:

1. `Tavily Search` (topic `news`) returns at least 3 news items with links.
2. `Wikipedia` explains the main concept behind the top story.
3. `Date and Time` returns today's date and days in the month, then `Calculator` works out `days_in_month - day_of_month` (for example `31 - 21 = 10 days`).
4. `Save Note` stores a summary with the source links.
5. The final reply lists the answer, confirms the note and gives a **Sources** list.

Tested run: five tool calls (Tavily, Wikipedia, Date and Time, Calculator, Save Note) in a single reply, and the note appears in the `health_notes` table (screenshot below).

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

```bash
cd langgraph
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # add GOOGLE_API_KEY and TAVILY_API_KEY
python agent.py --challenge # runs the challenge scenario
python agent.py             # interactive chat
```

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
- Health Metrics gives general estimates, not medical advice.
- Secrets are not in this repo. Add your own keys as credentials or in `.env`.
- The web UI chat calls a public n8n webhook. Use your own instance, and keep the URL private if you do not want others using your quota.
- The n8n exports have credential ids removed; re-select credentials after importing. The LangGraph version was tested offline for all tools; the model calls need your API keys.

## Repository layout

```
n8n/         research-tool.json, client-research-agent.json
langgraph/   agent.py, tools.py, requirements.txt, .env.example
web/         index.html, tools.html, lab.html, app.js, styles.css
docs/        screenshots
```
