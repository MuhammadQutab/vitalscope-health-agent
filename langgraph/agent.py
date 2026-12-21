"""Smart Health and Fitness Research and Task Agent, built with LangGraph.

Run:  python agent.py            (interactive chat)
      python agent.py --challenge (runs the assignment challenge scenario)
"""
import sys
from datetime import datetime

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import create_react_agent

from tools import ALL_TOOLS

load_dotenv()

CHALLENGE = (
    "Search for the latest news in my field, explain the main concept using Wikipedia, "
    "calculate how many days are left until the end of this month, and save a summary to my notes."
)

SYSTEM = """You are the Smart Health and Fitness Research and Task Agent.
Give general information, not medical diagnosis.
Tools: tavily_search (latest news and facts, keep the urls), wikipedia_lookup (concepts),
calculator (all maths, including date arithmetic), date_time (current date for any timezone),
save_note / list_notes / search_notes / delete_note (notes manager), health_metrics (custom tool).
Rules:
- Never guess news, dates or numbers; call the right tool.
- Report at least 3 news items with title, one-line summary and link (search again if fewer).
- Days left in the month: call date_time, then calculator for days_in_month - day_of_month.
- Write calculations in plain text, never LaTeX or dollar signs.
- To delete a note, find its id first.
- Challenge scenario, in ONE reply: tavily_search (news) -> wikipedia_lookup (main concept)
  -> date_time + calculator (days left) -> save_note (summary with links) -> final answer with Sources.
"""


def build_agent():
    model = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0)
    return create_react_agent(
        model, ALL_TOOLS, prompt=f"{SYSTEM}\nToday is {datetime.now():%Y-%m-%d}.",
        checkpointer=MemorySaver(),
    )


def ask(agent, text: str, thread: str = "demo") -> str:
    result = agent.invoke({"messages": [HumanMessage(text)]}, {"configurable": {"thread_id": thread}})
    return result["messages"][-1].content


if __name__ == "__main__":
    agent = build_agent()
    if "--challenge" in sys.argv:
        print(ask(agent, CHALLENGE))
    else:
        print("Health & Fitness agent. Type 'exit' to quit.")
        while (q := input("\nYou: ").strip()).lower() not in {"exit", "quit"}:
            print("\nAgent:", ask(agent, q))
