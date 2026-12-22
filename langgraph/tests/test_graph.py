"""Runs the real graph end to end with a scripted fake model (no API keys needed).

The fake model replays the challenge scenario: news search -> Wikipedia -> date ->
calculator -> save note -> final answer. Real tools run, except the two network
tools, which are patched.
"""

from unittest.mock import patch

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from agent import config
from helpers import ScriptedModel, call
from agent.tools.notes import list_notes_impl
from agent.graph import SYSTEM_PROMPT, build_graph, build_system_message, window_messages


def test_challenge_scenario_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_URL", f"sqlite:///{tmp_path / 'notes.db'}")

    script = iter(
        [
            call("tavily_search", {"query": "latest fitness news", "topic": "news"}, "1"),
            call("wikipedia_lookup", {"topic": "Physical fitness"}, "2"),
            call("date_time", {"timezone": "UTC"}, "3"),
            call("calculator", {"expression": "31 - 22"}, "4"),
            call("save_note", {"title": "Summary", "content": "Fitness news + concept"}, "5"),
            AIMessage(content="Done: searched, explained, calculated, and saved your summary."),
        ]
    )
    graph = build_graph(llm=ScriptedModel(messages=script))
    cfg = {"configurable": {"thread_id": "t1"}, "recursion_limit": 25}

    with patch("agent.tools.tavily_search.os.getenv", return_value=None), patch(
        "agent.tools.wikipedia_tool._get",
        side_effect=[
            {"query": {"search": [{"title": "Physical fitness"}]}},
            {"query": {"pages": [{"extract": "Physical fitness is a state of health."}]}},
        ],
    ):
        result = graph.invoke({"messages": [HumanMessage(content="run the challenge")]}, cfg)

    messages = result["messages"]
    tool_names = [m.name for m in messages if isinstance(m, ToolMessage)]
    assert tool_names == ["tavily_search", "wikipedia_lookup", "date_time", "calculator", "save_note"]
    assert messages[-1].content.startswith("Done")

    outputs = {m.name: m.content for m in messages if isinstance(m, ToolMessage)}
    assert "TAVILY_API_KEY" in outputs["tavily_search"]  # graceful failure, loop continued
    assert "Physical fitness is a state of health." in outputs["wikipedia_lookup"]
    assert outputs["calculator"] == "31 - 22 = 9"
    assert "Saved note #1" in outputs["save_note"]
    assert "Summary" in list_notes_impl()  # the note really landed in the database


def test_conversation_memory_across_turns():
    script = iter([AIMessage(content="first"), AIMessage(content="second")])
    graph = build_graph(llm=ScriptedModel(messages=script))
    cfg = {"configurable": {"thread_id": "memory"}}

    graph.invoke({"messages": [HumanMessage(content="hello")]}, cfg)
    state = graph.invoke({"messages": [HumanMessage(content="again")]}, cfg)

    assert [type(m).__name__ for m in state["messages"]] == [
        "HumanMessage",
        "AIMessage",
        "HumanMessage",
        "AIMessage",
    ]


def test_system_prompt_matches_n8n_agent_rules():
    msg = build_system_message()
    assert isinstance(msg, SystemMessage)
    text = msg.content
    assert text.startswith("Current date and time: 20") and "Asia/Karachi" in text
    for rule in [
        "Smart Health and Fitness Research and Task Agent",
        "Never use LaTeX",
        "at least 3 distinct news items",
        "daysInMonth minus dayOfMonth",
        "Only delete a note the user asked you to delete",
        "Challenge scenario",
        "Sources list",
    ]:
        assert rule in SYSTEM_PROMPT


def test_memory_window_keeps_last_k_user_turns_and_tool_pairs():
    msgs = []
    for i in range(25):
        msgs += [
            HumanMessage(content=f"q{i}"),
            call("calculator", {"expression": "1+1"}, f"c{i}"),
            ToolMessage(content="2", tool_call_id=f"c{i}", name="calculator"),
            AIMessage(content=f"a{i}"),
        ]
    kept = window_messages(msgs, 20)
    assert [m.content for m in kept if isinstance(m, HumanMessage)][0] == "q5"
    assert len([m for m in kept if isinstance(m, HumanMessage)]) == 20
    assert isinstance(kept[0], HumanMessage)  # never starts mid tool-call
    assert window_messages(msgs[:8], 20) == msgs[:8]  # short chats untouched
