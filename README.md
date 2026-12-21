# Kairos95

**The Art of Knowing What Isn't Said.**

Kairos95 is a story-driven terminal game built with [Textual](https://textual.textualize.io/).
You are a handler running **Kairos**, an undercover support agent. Kairos chats with
simulated suspects; you read the room, steer the conversation, build a psychological
dossier, and file each contact as `suspected`, `clean`, or `unsure`.

By default it runs locally against [Ollama](https://ollama.com/) using `llama3.2`.
You can also point it at a local `llama-server` (llama.cpp) or any OpenAI-compatible
cloud endpoint such as OpenAI, OpenRouter, Groq, or Together.

![Kairos95 demo](kairos/kairos95.png)

> **Note:** The LLM response and the time taken depend on your hardware and the LLM
> model selected.

## Features

- **Autopilot or manual chat.** Let Kairos run the conversation, or type the exact
  messages yourself.
- **Live profiling.** Each turn is analyzed for risk, trust, contradictions, evasions,
  and quoted evidence. Stop the model at any time to inspect the dossier.
- **Label policy with hysteresis.** Labels change only after enough turns, confidence,
  and hard evidence, with a full label history.
- **Persistent case file.** Contacts, conversations, dossiers, evidence, memories, and
  labels live in SQLite and survive restarts. Returning contacts are recognized and
  remembered across conversations.
- **Calibration scoring.** After you file a dossier, the game records whether your
  label matched the case's hidden ground truth.
- **Dossier export.** Write every dossier to Markdown and JSON from the CLI or the
  Archive screen.

## Requirements

- Python 3.11+
- [`uv`](https://docs.astral.sh/uv/)
- One LLM backend:
  - [`Ollama`](https://ollama.com/) with `llama3.2` (default), or
  - [`llama-server`](https://github.com/ggml-org/llama.cpp) and a GGUF model, or
  - an API key for an OpenAI-compatible cloud endpoint

## Quick start

```bash
# Install the default local model, then start Ollama (if not already running)
ollama pull llama3.2
ollama serve

uv sync
cp .env.example .env          # optional

# In another terminal
uv run kairos
```

The default profile is `ollama` (llama3.2 on `http://127.0.0.1:11434/v1`). Ollama
exposes an OpenAI-compatible endpoint, so no extra gateway is needed.

To use cloud models, add an API key and select a cloud profile:

```bash
export OPENAI_API_KEY=sk-...
uv run kairos --profile openai_cloud
```

Any OpenAI-compatible provider works by adding a profile to `config.toml`:

```toml
[llm.profiles.openrouter]
provider = "openai"
base_url = "https://openrouter.ai/api/v1"
api_key_env = "OPENROUTER_API_KEY"
dialogue_model = "openai/gpt-4o-mini"
```

Then run `uv run kairos --profile openrouter` with `OPENROUTER_API_KEY` set.

### Running with llama.cpp

```bash
scripts/run_llama.sh cpu_small   # starts llama-server on :8080
uv run kairos --profile cpu_small
```

`scripts/run_llama.sh` resolves models from `DIALOGUE_MODEL` / `ANALYST_MODEL`, then
`./models/`, then the Hugging Face cache at `$HF_HOME/hub` (default
`~/.cache/huggingface/hub`).

To see which GGUF would be used without starting a server:

```bash
DRY_RUN=1 scripts/run_llama.sh cpu_small
```

If `llama-server` is not on `PATH`, point the launcher at it:

```bash
LLAMA_SERVER=/path/to/llama.cpp/build/bin/llama-server scripts/run_llama.sh cpu_small
```

For best results use a chat/instruct GGUF (Qwen2.5-1.5B-Instruct, Llama-3.2-3B-Instruct,
etc.). Code-specialized models will run, but they stay in character less reliably.

For a stronger split-model setup:

```bash
scripts/run_llama.sh gpu_quality   # dialogue on :8080, analyst on :8081
uv run kairos --profile gpu_quality
```

Check connectivity at any time:

```bash
uv run kairos --check
```

## Controls

### Boot / Inbox

| Key | Action |
|---|---|
| `Enter` | Begin / open selected contact |
| `a` | Open the archive |
| `r` | Refresh the inbox |
| `q` | Quit |

### Conversation

| Key | Action |
|---|---|
| `F1` | Pause / resume autopilot |
| `F2` | Toggle autopilot / manual |
| `F3` | Analyze the conversation now |
| `F4` | File a label |
| `F5` | Ask the Director for a suggested tactic |
| `Esc` | Back to the inbox (conversation is saved) |
| `Enter` | Send a manual message, or nudge autopilot with an intent |

In autopilot, `Enter` sends an *intent* (for example `ask about the invoice`), not exact
words. In manual mode, Kairos sends the text you typed verbatim.

### Archive / Resolution

| Key | Action |
|---|---|
| Up / Down | Browse dossiers |
| `e` | Export the highlighted dossier to `exports/` |
| `Enter` / `Esc` | Return to the inbox (resolution screen) |

## Configuration

Configuration is layered: CLI flags > environment / `.env` > `config.toml` > built-in
defaults.

```bash
uv run kairos --profile openai_cloud
uv run kairos --db ./case.db
uv run kairos --config ./config.toml
uv run kairos --new-game          # back up the old DB, then start fresh
uv run kairos --export ./exports  # write Markdown + JSON dossiers and exit
```

Environment variables:

```dotenv
KAIROS_LLM__ACTIVE=ollama
KAIROS_DB_PATH=kairos.db
KAIROS_LOG_LEVEL=INFO
OPENAI_API_KEY=sk-...        # only for cloud profiles
```

Model profiles live in `config.toml`:

- `ollama` (default): `llama3.2` on local Ollama at `:11434`.
- `openai_cloud`: example cloud profile using `OPENAI_API_KEY`.
- `cpu_small`: llama.cpp profile, one Qwen2.5-1.5B model for both roles.
- `cpu_tiny`: llama.cpp profile, one Qwen2.5-0.5B model for very weak machines.
- `gpu_quality`: llama.cpp profile, 7B dialogue and 14B analyst on separate endpoints.

Each profile supports `provider` (`ollama`, `llamacpp`, or `openai`), `base_url`,
optional `analyst_base_url`, `api_key` / `api_key_env`, and per-role models and limits.
Provider `openai` covers OpenAI and any OpenAI-compatible cloud endpoint.

You can also switch at runtime in code:

```python
engine.set_model_profile("openai_cloud")
```

## Export format

Each dossier is written twice:

```text
exports/moth-07.md
exports/moth-07.json
```

The export includes contact metadata, the dossier summary and trait estimates, red
flags, exculpatory evidence, hypotheses, open questions, evidence quotes, memories,
and label history. Hidden ground truth is only included after you file a final label.

## Data and logs

- SQLite database: `kairos.db` by default (`--db` to change).
- Log file: `<db-name>.log`, e.g. `kairos.log`.
- `--new-game` copies the existing database to `kairos.db.bak.<timestamp>` before
  starting over. Nothing is deleted on exit.

## Development

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy kairos
```

Tests use a scripted fake LLM (`tests/conftest.py`), so they do not need a running
model. The TUI tests drive the app headlessly via `App.run_test`.

Project layout:

```text
kairos/
  config.py          typed config and model profiles
  db/                SQLAlchemy models, engine, repositories
  llm/               OpenAI-compatible client (Ollama/llama.cpp/cloud), schemas, prompts, registry
  core/              engine, director, profiler, labels, memory, scenarios, export
  tui/               Textual app, screens, widgets, theme
  data/scenarios/    seeded Wave 1 cases
scripts/run_llama.sh profile-based llama-server launcher
tests/               unit and headless TUI tests
```

## Design notes

- The player is the handler; Kairos is the agent; the "suspects" are fictional AI
  personas, not other people.
- All crimes and organizations are invented and non-actionable. This is a character
  drama about reading people, not a surveillance manual.
- The profiler is deliberately framed as hypotheses with confidence and quoted
  evidence, not verdicts.

See [`plan.md`](plan.md) for the full design document and roadmap.
