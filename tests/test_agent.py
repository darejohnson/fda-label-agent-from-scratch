"""Unit tests for the deterministic parts of the agent: run_tool and Conversation.

No test here calls the model. LLM behavior is checked by the eval in tests/eval/, not by unit tests.
"""

import json

import agent
from conversation import Conversation


def test_run_tool_rejects_unknown_tool():
    content, is_error = agent.run_tool("delete_database", {})

    assert is_error is True
    assert "Unknown tool" in json.loads(content)["message"]


def test_run_tool_turns_a_crash_into_an_error_result(monkeypatch):
    def broken_tool(**kwargs):
        raise ValueError("boom")

    monkeypatch.setitem(agent.TOOL_FUNCTIONS, "search_drug_label", broken_tool)

    content, is_error = agent.run_tool("search_drug_label", {"drug_name": "aspirin"})

    assert is_error is True
    assert "boom" in json.loads(content)["message"]


def test_run_tool_passes_inputs_as_keyword_arguments(monkeypatch):
    def fake_tool(drug_name):
        return {"status": "success", "got": drug_name}

    monkeypatch.setitem(agent.TOOL_FUNCTIONS, "search_drug_label", fake_tool)

    content, is_error = agent.run_tool("search_drug_label", {"drug_name": "aspirin"})

    assert is_error is False
    assert json.loads(content)["got"] == "aspirin"


def test_conversation_keeps_messages_in_order():
    conversation = Conversation()

    conversation.add_user_message("hi")
    conversation.add_assistant_content(["block"])
    conversation.add_tool_results([{"type": "tool_result"}, {"type": "tool_result"}])

    assert len(conversation) == 3
    assert [m["role"] for m in conversation.messages] == ["user", "assistant", "user"]


def test_conversation_sends_all_tool_results_as_one_message():
    conversation = Conversation()
    results = [{"type": "tool_result", "tool_use_id": "a"}, {"type": "tool_result", "tool_use_id": "b"}]

    conversation.add_tool_results(results)

    assert conversation.messages == [{"role": "user", "content": results}]
