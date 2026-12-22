"""Shared test helpers: a scripted fake chat model that accepts bind_tools()."""

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage


class ScriptedModel(GenericFakeChatModel):
    """Fake chat model that replays a fixed script of AIMessages."""

    def bind_tools(self, tools, **kwargs):
        return self


def call(name, args, call_id):
    """An AIMessage that asks for one tool call."""
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": call_id}])
