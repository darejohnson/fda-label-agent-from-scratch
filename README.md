# FDA Label Agent: From Scratch

A command-line AI agent that answers questions about US drug labels using the public [openFDA](https://open.fda.gov/apis/drug/label/) API. It is built **without an agent framework**: the tool-calling loop is written by hand against the Claude Messages API, in about 170 lines.

**Results:** 6/6 eval cases pass (LLM-as-judge), 16 unit tests pass, and the agent runs in Docker.

## Example

```text
You: Can aspirin be taken by an ulcer patient?
  [tool] search_drug_label({'drug_name': 'aspirin'}) -> success
  [tool] get_label_section({'set_id': '0058175f-...', 'section': 'warnings'}) -> success
  [tool] get_label_section({'set_id': '0058175f-...', 'section': 'ask_doctor'}) -> success

Agent: The label doesn't say ulcer patients can never take aspirin. It does warn that
people with ulcers have a higher risk of serious stomach bleeding (warnings, set_id
0058175f-...), and it says to ask a doctor before use (ask_doctor) ...
```

## How it works

```mermaid
flowchart LR
    U[User question] --> L{Agent loop}
    L -->|full history + tool schemas| C[Claude]
    C -->|tool_use| R[run_tool]
    R -->|allowlisted call| F[(openFDA API)]
    F --> R
    R -->|tool_result| L
    C -->|end_turn| A[Answer with citations]
```

The model *asks* for tools; the code decides what runs. Each question loops at most 5 tool rounds. The API is stateless, so the whole conversation is re-sent on every call.

Frameworks such as Google ADK or LangGraph give you these pieces for free. This project builds each of them by hand, to show what they do underneath:

| Framework concept | Implemented here as |
|---|---|
| Tool definition | Python functions plus hand-written, strict JSON schemas (`agent.py`) |
| Session / history | The `Conversation` class (`conversation.py`) |
| Runner | The `answer()` loop: model → tool calls → results → model, until a final answer |

## Design rules

- The agent answers **only** from label text returned by the tools, and cites the section and label `set_id`.
- It gives no personal medical advice, and points the user to a pharmacist or doctor.
- If no label is found, the agent says so instead of guessing.
- Tool errors come back as structured data the agent can recover from. For example, an invalid section name returns the list of valid ones. A crashing tool never crashes the agent.
- Long sections are truncated and flagged, to control token cost.

## Run it

Requires Python 3.13+, [uv](https://docs.astral.sh/uv/) and an Anthropic API key.

```bash
uv sync
cp .env.example .env        # then add your ANTHROPIC_API_KEY
uv run python main.py       # chat with the agent
```

### Or run it in Docker

```bash
docker build -t fda-label-agent .
docker run -it --rm --env-file .env fda-label-agent
```

The API key is passed in at run time with `--env-file`. It is never copied into the image (see `.dockerignore`), and the container runs as a non-root user.

## Test and evaluate

The project checks two different things in two different ways:

| | Unit tests | Eval |
|---|---|---|
| Checks | Deterministic code: tools, `run_tool`, `Conversation` | The agent's behavior: grounded, cited, no medical advice, expected behavior |
| How | pytest, with the network faked | An LLM judge grades each answer against a rubric, using structured output |
| Cost | Free, about 4 seconds | Real API calls |

```bash
uv run pytest                          # unit tests (no network)
uv run pytest -m integration           # one smoke test against the live openFDA API
uv run python -m tests.eval.run_eval   # run all eval cases; or pass case ids to run some
```

The 6 eval cases are in `tests/eval/datasets/basic-dataset.json`. They cover a warnings lookup, a pregnancy question (no advice), an unknown drug, an off-topic question, a misspelled drug name, and an ulcer patient asking about aspirin. Results, including the judge's reasoning, are written to `artifacts/grade_results/`.

## Known limitations

- **Exact-name search.** openFDA matches names exactly. Typos work only when the model corrects them before calling the tool.
- **First matching label.** The agent reads one or two of the matching labels, and wording can differ between products.
- **A small eval.** It has 6 cases, one run each, and the judge is the same model as the agent (self-preference bias is possible).
- **No persistence.** History lives in memory and is lost when the program exits.

## Project layout

| File | Purpose |
|---|---|
| `tools.py` | `search_drug_label` and `get_label_section`, the agent's tools |
| `agent.py` | The system prompt, tool schemas, `run_tool` and the `answer()` loop |
| `conversation.py` | `Conversation`, the message history re-sent to the model on every call |
| `main.py` | Entry point |
| `tests/` | Unit tests (`test_*.py`) and the LLM-as-judge eval (`eval/`) |
| `Dockerfile` | Container image, built with uv and run as a non-root user |
