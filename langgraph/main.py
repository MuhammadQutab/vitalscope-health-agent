"""Command-line chat for the Smart Research and Task Agent.

Usage:
    python main.py              # interactive chat (one conversation, remembers context)
    python main.py --challenge  # run the assignment's challenge scenario
    python main.py --ask "..."  # send a single message and exit
"""

import argparse
import sys
import uuid

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agent import config
from agent.graph import build_graph

CHALLENGE = (
    f"Search for the latest news in my field ({config.FIELD}), explain the main concept "
    "using Wikipedia, calculate how many days are left until the end of this month, "
    "and save a summary to my notes."
)  # the assignment's challenge scenario


def _short(text: str, limit: int = 300) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[:limit] + "..."


def run_turn(graph, user_text: str, thread_id: str) -> str:
    """Send one user message, print each tool call as it happens, return the final answer."""
    run_config = {
        "configurable": {"thread_id": thread_id},
        "recursion_limit": config.RECURSION_LIMIT,
    }
    seen = len(graph.get_state(run_config).values.get("messages", []))
    final = ""

    for state in graph.stream(
        {"messages": [HumanMessage(content=user_text)]}, run_config, stream_mode="values"
    ):
        messages = state["messages"]
        for msg in messages[seen:]:
            if isinstance(msg, AIMessage) and msg.tool_calls:
                for call in msg.tool_calls:
                    print(f"  [tool call] {call['name']}({_short(call['args'], 160)})")
            elif isinstance(msg, ToolMessage):
                print(f"  [tool result] {msg.name}: {_short(msg.content, 200)}")
            elif isinstance(msg, AIMessage):
                final = str(msg.text)
        seen = len(messages)
    return final


def main() -> int:
    parser = argparse.ArgumentParser(description="Smart Research and Task Agent (LangGraph)")
    parser.add_argument("--challenge", action="store_true", help="run the challenge scenario")
    parser.add_argument("--ask", metavar="TEXT", help="send one message and exit")
    args = parser.parse_args()

    try:
        graph = build_graph()
    except Exception as exc:
        print(f"Could not start the agent: {exc}\nCheck your .env file (see .env.example).")
        return 1

    thread_id = str(uuid.uuid4())  # one thread = one conversation

    if args.challenge or args.ask:
        text = CHALLENGE if args.challenge else args.ask
        print(f"You: {text}\n")
        print(f"\nAgent: {run_turn(graph, text, thread_id)}")
        return 0

    print(f"Smart Research and Task Agent ({config.FIELD}). Type 'exit' to quit.\n")
    while True:
        try:
            user_text = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if user_text.lower() in {"exit", "quit"}:
            break
        if not user_text:
            continue
        try:
            print(f"\nAgent: {run_turn(graph, user_text, thread_id)}\n")
        except Exception as exc:  # keep the chat alive on API errors
            print(f"\nError: {exc}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
