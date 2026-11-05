# FDA Label Agent: From Scratch

A command-line AI agent that answers questions about US drug labels using the public [openFDA](https://open.fda.gov/apis/drug/label/) API. It is built **without an agent framework**: the tool-calling loop is written by hand against the Claude Messages API.

> **Status: work in progress.** The tools are done; the agent loop, tests and evals are next.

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
uv run python tools.py      # runs the tool checks against the live openFDA API
```

## Project layout

| File | Purpose |
|---|---|
| `tools.py` | `search_drug_label` and `get_label_section`, the agent's tools |
| `main.py` | Entry point (the agent loop is coming next) |
