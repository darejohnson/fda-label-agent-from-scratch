# FDA Label Agent: From Scratch

A command-line AI agent that answers questions about US drug labels using the public [openFDA](https://open.fda.gov/apis/drug/label/) API. It is built **without an agent framework**: the tool-calling loop is written by hand against the Claude Messages API.

> **Status: work in progress.** The tools, agent loop, unit tests and a first eval are done.

## Why build it without a framework?

Frameworks such as Google ADK or LangGraph give you an agent loop, tool schemas and session history for free. This project builds each of those by hand, to show what they do underneath:

| Framework concept | Implemented here as |
|---|---|
| Tool definition | Python functions plus hand-written JSON schemas |
| Session / history | A conversation message list |
| Runner | A loop: model → tool calls → results → model, until a final answer |

## Design rules

- The agent answers **only** from label text returned by the tools, and cites the section and label `set_id`.
- It gives no personal medical advice.
- If no label is found, the agent says so instead of guessing.
- Tool errors come back as structured data that helps the agent recover. For example, an invalid section name returns the list of valid ones.
- Long sections are truncated and flagged, to control token cost.

## Run it

Requires Python 3.13+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
cp .env.example .env        # then add your ANTHROPIC_API_KEY
uv run python main.py       # chat with the agent
```

## Test and evaluate

The project checks two different things in two different ways:

| | Unit tests | Eval |
|---|---|---|
| Checks | Deterministic code: tools, `run_tool`, `Conversation` | The agent's behavior: grounded, cited, no medical advice |
| How | pytest, with the network faked | An LLM judge grades each answer against a rubric |
| Cost | Free, about 4 seconds | Real API calls |

```bash
uv run pytest                          # unit tests (no network)
uv run pytest -m integration           # one smoke test against the live openFDA API
uv run python -m tests.eval.run_eval   # run all eval cases; or pass case ids to run some
```

Eval cases live in `tests/eval/datasets/basic-dataset.json`. Results, including the judge's reasoning, are written to `artifacts/grade_results/`.

## Project layout

| File | Purpose |
|---|---|
| `tools.py` | `search_drug_label` and `get_label_section`, the agent's tools |
| `agent.py` | The system prompt, tool schemas and the hand-written agent loop |
| `conversation.py` | `Conversation`, the message history re-sent to the model on every call |
| `main.py` | Entry point |
| `tests/` | Unit tests (`test_*.py`) and the LLM-as-judge eval (`eval/`) |
