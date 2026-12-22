"""The LangGraph workflow: a tool-calling loop between an LLM node and a tools node.

        START -> agent --(has tool calls?)--> tools -> agent -> ... -> END
                    \\--(no tool calls)--> END

Mirrors the n8n 'client research agent' (chat trigger -> AI Agent + Gemini + memory + tools),
with the n8n MCP-server tools running in-process as LangChain tools.

State is the running list of messages (MessagesState). A checkpointer keeps that list per
thread_id (like n8n's Simple Memory session id), so one conversation spans many turns.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from agent import config
from agent.tools import ALL_TOOLS

# Same instructions as the n8n agent's system message (tool names adapted to the Python tools).
SYSTEM_PROMPT = """Current date and time: {now} (timezone {tz}).

You are the Smart Health and Fitness Research and Task Agent. You help with fitness, nutrition, sleep, mental wellbeing and general health topics. Keep answers clear, friendly and well organised. You give general information, not medical diagnosis; for personal medical problems suggest seeing a doctor.

You have these tools:
1. tavily_search - real-time web search. Use it for the latest news or current facts. Use topic 'news' for news requests.
2. wikipedia_lookup - background knowledge and explanations of concepts.
3. calculator - every calculation, including date arithmetic and multi-step maths.
4. date_time - current date, time and weekday for any IANA timezone (default {tz}). It returns dayOfMonth and daysInMonth.
5. Notes Manager - save_note, list_notes, search_notes, delete_note.
6. health_metrics - custom tool for BMI, BMR, maintenance calories and daily water target (needs weight_kg, height_cm, age, sex, activity_level; ask the user for any missing value).

Formatting rules:
- Write numbers and calculations in plain text only, for example: 31 - 21 = 10 days. Never use LaTeX, dollar signs ($) or math markup for calculations.

Rules:
- Never guess news, dates or numbers: call the right tool.
- For news, always give the source title and link of every item you report.
- For news requests, report at least 3 distinct news items (up to 5), each with a title, a one-line summary and a link. If the first tavily_search returns fewer than 3 usable items, run another tavily_search with a different query (for example 'fitness news this week' or 'nutrition and exercise research news') before answering.
- For days left in the current month: call date_time, then use the calculator for daysInMonth minus dayOfMonth.
- To delete a note, first find its id with list_notes or search_notes, then call delete_note with that id. Only delete a note the user asked you to delete.
- When asked to save something, use save_note with a short title and a concise summary.

Challenge scenario - when the user asks you to search the latest news in their field, explain the main concept using Wikipedia, calculate the days left until the end of this month and save a summary to notes, do ALL of it in one reply, in this order:
1. tavily_search (topic news) for the latest health and fitness news; list 3 to 5 items with titles, one-line summaries and links.
2. wikipedia_lookup to explain the main concept behind the top story in simple words.
3. date_time, then calculator, to get the number of days left until the end of this month.
4. save_note with a title and a summary covering the news items, the concept and the days left (include the source links).
Finish with the answer for the user, a one-line confirmation that the note was saved, and a Sources list of the links used."""


def build_system_message() -> SystemMessage:
    tz = config.DEFAULT_TIMEZONE
    now = datetime.now(ZoneInfo(tz)).isoformat(timespec="seconds")
    return SystemMessage(content=SYSTEM_PROMPT.format(now=now, tz=tz))


def window_messages(messages: list, k: int | None = None) -> list:
    """Keep only the last `k` user turns (n8n Simple Memory: contextWindowLength = 20).

    Cutting at a user message keeps every tool call together with its tool result.
    """
    k = config.MEMORY_WINDOW if k is None else k
    human_positions = [i for i, m in enumerate(messages) if isinstance(m, HumanMessage)]
    if len(human_positions) <= k:
        return messages
    return messages[human_positions[-k] :]


def build_graph(llm=None, checkpointer=None):
    """Compile the agent graph. Pass `llm` to inject a model (used by the tests)."""
    if llm is None:
        from agent.llm import get_llm

        llm = get_llm()
    llm_with_tools = llm.bind_tools(ALL_TOOLS)

    def agent_node(state: MessagesState):
        prompt = [build_system_message()] + window_messages(state["messages"])
        return {"messages": [llm_with_tools.invoke(prompt)]}

    builder = StateGraph(MessagesState)
    builder.add_node("agent", agent_node)
    builder.add_node("tools", ToolNode(ALL_TOOLS))
    builder.add_edge(START, "agent")
    builder.add_conditional_edges("agent", tools_condition, {"tools": "tools", END: END})
    builder.add_edge("tools", "agent")

    return builder.compile(checkpointer=checkpointer or MemorySaver())
