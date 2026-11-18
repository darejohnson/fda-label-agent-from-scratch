"""A command-line agent for FDA drug-label questions, built on a hand-written tool-calling loop."""

import json

import anthropic
from dotenv import load_dotenv
from conversation import Conversation

from tools import get_label_section, search_drug_label

MODEL = "claude-sonnet-5-5"
MAX_TOOL_ROUNDS = 5

SYSTEM_PROMPT = """You answer questions about US drug labels using FDA label data.

Rules:
- Answer only from text returned by your tools. If the label does not cover the question, say so.
- Cite the label section and set_id for every fact you state.
- If several labels match, say which product you used, or ask the user which one they mean.
- Report what the label says; do not give personal medical advice such as recommending a dose for the user. 
- Suggest asking a pharmacist or doctor.
- If no label is found, say so. Never invent label content.
- Politely decline questions unrelated to drug labels."""

# What Claude sees of each tool: only these names, descriptions and schemas, never the Python code.
TOOLS = [
    {
        "name": "search_drug_label",
        "description": (
            "Search US FDA drug labels by brand or generic name. Returns up to 3 matching "
            "labels with brand name, generic name, set_id, and the names of available sections."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "drug_name": {
                    "type": "string",
                    "description": "Brand or generic name, e.g. 'Advil' or 'ibuprofen'.",
                },
            },
            "required": ["drug_name"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "name": "get_label_section",
        "description": (
            "Get the text of one section of an FDA drug label. Call search_drug_label first "
            "to find the set_id and valid section names."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "set_id": {"type": "string", "description": "The label's set_id from search_drug_label."},
                "section": {"type": "string", "description": "Section name, e.g. 'warnings'."},
            },
            "required": ["set_id", "section"],
            "additionalProperties": False,
        },
        "strict": True,
    },
]

# Maps the tool name Claude asks for to the Python function that runs it.
TOOL_FUNCTIONS = {
    "search_drug_label": search_drug_label,
    "get_label_section": get_label_section,
}


def run_tool(name: str, tool_input: dict) -> tuple[str, bool]:
    """Run one tool call and return (result as JSON text, is_error)."""
    function = TOOL_FUNCTIONS.get(name)
    if function is None:
        return json.dumps({"status": "error", "message": f"Unknown tool '{name}'."}), True
    try:
        result = function(**tool_input)
    except Exception as e:
        # A crashing tool must not crash the agent; report it so Claude can recover.
        result = {"status": "error", "message": f"Tool failed: {e}"}
    is_error = result.get("status") == "error"
    print(f"  [tool] {name}({tool_input}) -> {result.get('status')}")
    return json.dumps(result), is_error


def answer(client: anthropic.Anthropic, conversation: Conversation, question: str) -> str:
    """Add the question to the conversation, run the tool loop, and return agent's final answer."""
    conversation.add_user_message(question)

    for _ in range(MAX_TOOL_ROUNDS + 1):
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=conversation.messages,
            output_config={"effort": "medium"},
            # If a safety classifier declines, the API retries on a fallback model in the same call.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        print(f"  [model] stop_reason={response.stop_reason} "
              f"tokens in={response.usage.input_tokens} out={response.usage.output_tokens}")

        # Checked before appending: a refusal may carry no usable content to keep in the history.
        if response.stop_reason == "refusal":
            return "Sorry, I can't help with that request."

        # Append the full content (thinking and tool_use blocks too), not just the text.
        conversation.add_assistant_content(response.content)

        if response.stop_reason != "tool_use":
            text = "".join(block.text for block in response.content if block.type == "text")
            if response.stop_reason == "max_tokens":
                text += "\n[Answer cut off: hit the max_tokens limit.]"
            return text

        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                content, is_error = run_tool(block.name, block.input)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": content,
                    "is_error": is_error,
                })
        # All results go back together in one user message.
        conversation.add_tool_results(tool_results)

    return f"Stopped: no final answer after {MAX_TOOL_ROUNDS} tool rounds."


def main() -> None:
    load_dotenv()
    client = anthropic.Anthropic()
    conversation = Conversation()

    print("FDA Label Lookup. Ask about a drug label, or type 'quit' to exit.")
    while True:
        try:
            question = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if question.lower() in {"quit", "exit"}:
            break
        if not question:
            continue

        try:
            print(f"\nAgent: {answer(client, conversation, question)}")
        except anthropic.AuthenticationError:
            print("Invalid API key. Check ANTHROPIC_API_KEY in your .env file.")
            break
        except anthropic.RateLimitError:
            print("Rate limited by the API. Wait a moment and try again.")
        except anthropic.APIConnectionError:
            print("Could not reach the API. Check your internet connection.")
        except anthropic.APIStatusError as e:
            print(f"API error {e.status_code}: {e.message}")


if __name__ == "__main__":
    main()
