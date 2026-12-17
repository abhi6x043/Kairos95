# Kairos95 — Implementation Plan

> **"The Art of Knowing What Isn't Said."**
>
> A story-driven terminal game where you run **Kairos**, an undercover agent
> posing as a customer-support representative. Suspects reach out over a fake
> "lucky draw / KYC re-verification" support line. Kairos chats casually,
> psychologically profiles them, and builds a persistent dossier that labels
> each contact **suspected / clean / unsure** — then recognizes them in future
> conversations.

---

## 1. Vision & Design Pillars

**Premise.** An anonymous police unit ("Directorate") scrapes suspicious
profiles, sends them a lure ("You've won a lucky draw — contact support", "Your
KYC needs re-verification") and routes replies to an agency support desk. The
handler (the player) runs Project Kairos: an AI agent that handles the chats,
profiles the targets, and files dossiers. The player is the **handler**, not the
typist — Kairos does the talking, the player observes, directs, and decides when
a label is ready.

**Pillars**

1. **Natural conversation over interrogation.** Kairos must never sound like a
   cop. Short, human, support-desk cadence. Small talk first, probing later.
2. **Show, don't tell.** Profiling is surfaced as evidence, contradictions, and
   behavioral cues — never as a blunt "this person is guilty."
3. **Persistent memory.** Every contact, fact, and conversation survives restarts
   in SQLite. Recognition on re-contact must feel real.
4. **Story first.** Cases are authored/simulated arcs with hooks, trust curves,
   reveals, and endings — not an endless chatbot.
5. **Fictional & safe.** All personas, crimes, and organizations are fabricated
   game content. No real targeting, no actionable wrongdoing.

**Player fantasy.** "I am a handler reading a brilliant agent's read of the
room — and I can steer the conversation without ever breaking cover."

---

## 2. Core Gameplay Loop

```
  ┌── Director ──────────────────────────────────────────────┐
  │  pick incoming contact / advance case timeline           │
  └───────────────┬──────────────────────────────────────────┘
                  ▼
  ┌── Inbox ─────────────────────────────────────────────────┐
  │  contacts with label badge, risk, hook, last contact      │
  └───────────────┬──────────────────────────────────────────┘
                  ▼  open conversation
  ┌── Conversation loop (autopilot or manual) ───────────────┐
  │  1. Director chooses tactic for this turn                │
  │  2. Kairos (LLM) writes a casual reply  ──► stream to UI │
  │  3. Suspect (LLM persona) replies       ──► stream to UI │
  │  4. Profiler (LLM + rules) analyzes the reply            │
  │  5. Update trust, story beat, dossier, risk, evidence    │
  │  6. Player may: Nudge • Pause • Analyze • Set Label      │
  └───────────────┬──────────────────────────────────────────┘
                  ▼
  ┌── Resolution ────────────────────────────────────────────┐
  │  label confirmed → file dossier → next case / follow-up  │
  │  unsure → schedule re-contact for a later "wave"         │
  └──────────────────────────────────────────────────────────┘
```

**Who is who (single-player fiction)**

| Actor | What it is | Driven by |
|---|---|---|
| **Player** | A handler at the Directorate running Project Kairos | You |
| **Kairos** | The undercover "support agent" | LLM (autopilot) or you (manual) |
| **Contacts / suspects** | Simulated personas who replied to the lure | LLM persona engine |
| **Profiler** | Silent analyst that reads every reply and updates the dossier | LLM + rules |

There is **no real second human** in the chat: suspects are AI personas. The
player never plays a suspect — the player runs the desk. (A real multiplayer
"human suspect" server is a possible future extension.)

**Two play modes**

- **Autopilot (default):** Kairos converses on its own. You watch the chat and
  the live dossier, steer with short *directives* (intent, not exact words),
  pause, and confirm labels.
- **Manual:** you type Kairos's exact messages; the LLM plays the suspect and the
  profiler still runs in the sidebar. Put on the headset and be the agent.

Both modes share the same engine, DB, profiler, and story progression. You can
press `tab` to switch modes mid-conversation.

### 2.1 What you actually do after launch — Autopilot

1. **Boot.** Run `uv run kairos`. The boot screen shows the KAIROS95 logo, the
   llama-server link status, the **active model profile** (e.g. `cpu_small`),
   and the current day/wave. Press **Enter**.
2. **Briefing.** A short Directorate transmission explains today's lure
   ("lucky draw" / "KYC" wave), the quota, and any story beat. Press **Enter**.
3. **Inbox.** You get a table of inbound "support requests" (the simulated
   suspects). Each row shows codename, display name, the lure, and a label badge
   (`unsure` for new contacts). On first launch, Wave 1 is seeded automatically
   with a handful of contacts, so the inbox is never empty. Pick one with arrows
   + **Enter**.
4. **Chat (autopilot).** Kairos sends a natural support greeting on its own; the
   suspect answers after a typing delay. The profiler silently analyzes every
   suspect reply and the right-hand dossier updates (risk, trust, evidence,
   traits, summary, current beat).
5. **Your job is the read + the steering.** You do **not** type agent dialogue.
   You:
   - read the dossier and decide what to learn next;
   - press **`n`** (or use the bottom *directive bar*) to type an intent, e.g.
     `stay casual, ask if the reward email looked legit`. The director turns it
     into a tactic; Kairos writes the actual human-sounding line;
   - press **Space** to pause/resume, **`a`** to force an analysis now,
     **`l`** to set/override the label when confident, **`tab`** to take over
     manually, **`esc`** to leave (conversation is saved and resumes later).
6. **Resolution.** When the label is settled (the system suggests one once its
   thresholds are met; you confirm or override), the dossier is filed and you get
   a case outcome, calibration feedback, and the next story beat.
7. **Next contact / day.** Return to the inbox, finish the day's queue, get a
   day summary/interlude, and advance to the next wave. Contacts can recur in
   later waves — Kairos recognizes them from the DB and continues naturally.
8. **Quit anytime** with **`q`**. Everything (contacts, dossiers, labels,
   memories, story state) is in SQLite and resumes on next launch.

### 2.2 What you actually do after launch — Manual

Steps 1–3 are identical (boot → briefing → inbox).

4. **Chat (manual).** Kairos posts an opener (auto-generated; you can edit it
   before sending). Control passes to you: the bottom input bar now sends the
   **exact message Kairos will say**. Type, **Enter**.
5. **React.** The suspect replies after a typing delay; the profiler updates the
   dossier sidebar after each turn (or on **`a`**).
6. **Your tools.** **`h`** asks the director for a hint (suggested objective and
   tactic — never exact text, so you stay in control), **`l`** set label,
   **`tab`** hand back to autopilot, **`esc`** leave. A **cover-risk** meter
   warns if a message sounds like an interrogation or risks blowing Kairos's
   cover; keep it low or the suspect clams up and the story penalizes you.
7. **Resolution / loop.** Same as autopilot: confirm the label, file the dossier,
   return to the inbox, finish the day, advance the wave.

**Common rules**

- Suspects are simulated personas; you are never the suspect.
- The profiler is advisory. Its risk/confidence and label suggestion are
  evidence, not verdicts; you make the final call.
- Nothing is lost on quit; the game is resumable by design.

---

## 3. Tech Stack

| Concern | Choice | Rationale |
|---|---|---|
| Language | **Python 3.11+** (env has 3.13) | Best TUI + LLM + async ecosystem; `uv` available |
| Package/venv | **uv** | Installed, fast, lockfile |
| TUI | **Textual** + Rich | Async, widgets, streaming updates, CSS-like themes, command palette |
| Persistence | **SQLite** (WAL) via **SQLAlchemy 2.0** | Single-file, transactional, typed ORM, easy migrations |
| LLM transport | **openai SDK** pointed at `llama-server` (OpenAI-compatible) | Streaming + `response_format` JSON schema with minimal code |
| Structured output | **Pydantic v2** schemas → `json_schema` response format; GBNF grammar fallback | Reliable profiling/director outputs |
| Config | **pydantic-settings** + TOML + `.env` | Typed config, per-model endpoints |
| CLI | **Typer** | Clean entrypoint, flags for DB/model/port |
| Retries | **tenacity** | Handle flaky local inference |
| Tests | **pytest**, pytest-asyncio, respx | Mock HTTP/LLM, async coverage |
| Quality | **ruff** (lint/format), **mypy** | Fast, standard |

> `llama-server` is **not installed** in the current environment; the plan
> includes a setup step. Python's built-in `sqlite3` is available; the CLI binary
> is not required.

**Model profiles — small by default, switchable.** The same build must run on a
low-CPU laptop and on a GPU box, so models are selected through named **profiles**
in config. The default is the small, CPU-friendly profile; both the dialogue role
(Kairos/suspects) and the analyst role (profiler/summarizer) are configurable, and
on small systems they share one model/server.

| Profile | Target hardware | Models | Ctx | Notes |
|---|---|---|---|---|
| `cpu_small` **(default)** | low CPU, ~4–8 GB RAM | Qwen2.5-1.5B-Instruct or Llama-3.2-3B-Instruct, GGUF `Q4_K_M` | 4096 | One server, one model for both roles |
| `cpu_tiny` | very low CPU | Qwen2.5-0.5B or Llama-3.2-1B | 2048 | Fallback; weaker profiling |
| `gpu_quality` | GPU / strong CPU | Qwen2.5-7B/14B dialogue + 14B analyst | 8192–16384 | Best conversations & analysis |

- Config selects the profile via `llm.active` (default `cpu_small`).
- **Manual switch in code:** `engine.set_model_profile("gpu_quality")` (or
  `LLMRegistry.get("gpu_quality")`) rebuilds the async clients mid-run; tests and
  a future settings screen use the same API.
- Small profiles intentionally point both roles at one endpoint/model; separate
  analyst endpoints are opt-in, not required.

---

## 4. System Architecture

```
            ┌──────────────────────────────────────────────┐
            │                   TUI (Textual)              │
            │  Boot · Inbox · Chat · Dossier · Archive     │
            └───────────────┬──────────────────────────────┘
                            │ commands / events
            ┌───────────────▼──────────────────────────────┐
            │                 Core Engine                  │
            │  Scenario/Director · ConversationEngine      │
            │  Profiler · LabelPolicy · MemoryAssembler    │
            └───────┬───────────────────────┬──────────────┘
                    │                       │
        ┌───────────▼─────────┐   ┌─────────▼─────────────┐
        │   LLM Gateway       │   │   Persistence Layer    │
        │  (async, streaming) │   │  Repositories + SQLite │
        │  dialogue/analyst   │   │  SQLAlchemy + Pydantic │
        └───────────┬─────────┘   └────────────────────────┘
                    │ HTTP (OpenAI-compatible)
        ┌───────────▼──────────────────────────────────────┐
        │  llama-server (model profile)                    │
        │  cpu_small: :8080 one model for both roles       │
        │  gpu_quality: :8080 dialogue + :8081 analyst     │
        └──────────────────────────────────────────────────┘
```

**Separation rules**

- TUI never talks to the LLM directly; it calls the engine and subscribes to
  events (stream deltas, dossier updates, errors).
- Profiler and summarizer run as **separate calls** from dialogue so the agent's
  voice and the analysis are independent (and can use different models).
- All state changes go through repositories inside transactions; the engine
  emits immutable snapshots to the UI.

---

## 5. Data Model (SQLite)

Enable `PRAGMA journal_mode=WAL` and `foreign_keys=ON`. Use `user_version` for
lightweight migrations (no Alembic initially).

```sql
-- Stable identity across conversations
CREATE TABLE contacts (
  id INTEGER PRIMARY KEY,
  codename TEXT NOT NULL UNIQUE,          -- internal handle, e.g. "MOTH-07"
  display_name TEXT NOT NULL,             -- name they gave support
  channel TEXT NOT NULL,                  -- 'sms' | 'chat' | 'email'
  channel_handle TEXT NOT NULL,           -- phone/handle used for recognition
  alias_json TEXT DEFAULT '[]',           -- other handles seen
  label TEXT NOT NULL DEFAULT 'unsure',   -- suspected | clean | unsure
  risk_score REAL NOT NULL DEFAULT 0.5,   -- 0..1
  confidence REAL NOT NULL DEFAULT 0.0,   -- 0..1
  trust REAL NOT NULL DEFAULT 0.1,        -- suspect's trust in the agency
  cases_opened INTEGER NOT NULL DEFAULT 0,
  first_seen_at TEXT NOT NULL,
  last_contact_at TEXT,
  ground_truth TEXT,                      -- hidden, for scoring only
  UNIQUE(channel, channel_handle)
);

-- A single chat session with a contact
CREATE TABLE conversations (
  id INTEGER PRIMARY KEY,
  contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  scenario_id INTEGER REFERENCES scenarios(id),
  status TEXT NOT NULL DEFAULT 'open',    -- open | paused | closed
  mode TEXT NOT NULL DEFAULT 'autopilot', -- autopilot | manual
  story_beat TEXT,                        -- current beat id
  turn_count INTEGER NOT NULL DEFAULT 0,
  started_at TEXT NOT NULL,
  ended_at TEXT
);

CREATE TABLE messages (
  id INTEGER PRIMARY KEY,
  conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
  role TEXT NOT NULL,                     -- kairos | suspect | system | director
  content TEXT NOT NULL,
  created_at TEXT NOT NULL,
  token_count INTEGER,
  meta_json TEXT DEFAULT '{}'             -- tactic, stream flags, errors
);

-- Living dossier (one per contact, versioned)
CREATE TABLE dossiers (
  id INTEGER PRIMARY KEY,
  contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  version INTEGER NOT NULL DEFAULT 1,
  summary TEXT NOT NULL DEFAULT '',
  traits_json TEXT DEFAULT '{}',          -- inferred personality/behavior
  hypotheses_json TEXT DEFAULT '[]',      -- motive/crime hypotheses
  red_flags_json TEXT DEFAULT '[]',
  exculpatory_json TEXT DEFAULT '[]',
  open_questions_json TEXT DEFAULT '[]',
  updated_at TEXT NOT NULL
);

CREATE TABLE evidence (
  id INTEGER PRIMARY KEY,
  contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  conversation_id INTEGER REFERENCES conversations(id) ON DELETE SET NULL,
  message_id INTEGER REFERENCES messages(id) ON DELETE SET NULL,
  category TEXT NOT NULL,                 -- evasion, contradiction, secrecy...
  direction TEXT NOT NULL,                -- incriminating | exculpatory | ambiguous
  strength REAL NOT NULL DEFAULT 0.5,     -- 0..1
  description TEXT NOT NULL,
  quote TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE label_history (
  id INTEGER PRIMARY KEY,
  contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  old_label TEXT,
  new_label TEXT NOT NULL,
  reason TEXT NOT NULL,
  confidence REAL,
  source TEXT NOT NULL,                   -- agent | player | system
  created_at TEXT NOT NULL
);

-- Rolling memory so re-contact can recall the past without full transcripts
CREATE TABLE memories (
  id INTEGER PRIMARY KEY,
  contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
  conversation_id INTEGER REFERENCES conversations(id) ON DELETE SET NULL,
  kind TEXT NOT NULL,                     -- fact | summary | promise | lie
  content TEXT NOT NULL,
  salience REAL NOT NULL DEFAULT 0.5,     -- priority for context inclusion
  created_at TEXT NOT NULL
);

-- Authored or generated case arcs
CREATE TABLE scenarios (
  id INTEGER PRIMARY KEY,
  key TEXT NOT NULL UNIQUE,
  title TEXT NOT NULL,
  premise TEXT NOT NULL,
  persona_json TEXT NOT NULL,             -- full suspect persona + ground truth
  beats_json TEXT NOT NULL,               -- ordered story beats + conditions
  state_json TEXT DEFAULT '{}',           -- runtime flags
  created_at TEXT NOT NULL
);

-- Single-row global game state (day, wave, meta-progress)
CREATE TABLE game_state (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  day INTEGER NOT NULL DEFAULT 1,
  wave INTEGER NOT NULL DEFAULT 1,
  reputation REAL NOT NULL DEFAULT 0.5,
  flags_json TEXT DEFAULT '{}',
  updated_at TEXT NOT NULL
);
```

**Recognition.** On an inbound message, match `(channel, channel_handle)` (and
`alias_json`) to a contact. If found, load dossier + top-salience memories +
last session summary so Kairos can naturally reference the past.

---

## 6. LLM Integration

**Transport.** `AsyncOpenAI(base_url=profile.base_url, api_key="local")`. The
client is built from the active **model profile** (see §3); both roles default to
one small CPU model, with a larger profile available by config or code.

```toml
[llm]
active = "cpu_small"                 # default: low-CPU friendly

[llm.profiles.cpu_small]             # default profile
base_url            = "http://127.0.0.1:8080/v1"
dialogue_model      = "qwen2.5-1.5b-instruct"
analyst_model       = "qwen2.5-1.5b-instruct"   # same model on small systems
ctx_tokens          = 4096
dialogue_temperature = 0.85
analyst_temperature  = 0.2
dialogue_max_tokens  = 160
analyst_max_tokens   = 500
timeout_s           = 90

[llm.profiles.gpu_quality]           # opt-in via active or code
base_url            = "http://127.0.0.1:8081/v1"
dialogue_model      = "qwen2.5-7b-instruct"
analyst_model       = "qwen2.5-14b-instruct"
ctx_tokens          = 8192
dialogue_temperature = 0.8
analyst_temperature  = 0.2
dialogue_max_tokens  = 220
analyst_max_tokens   = 700
timeout_s           = 120

[context]
recent_messages = 16                 # prompt budget derives from profile ctx_tokens
```

**Switching profiles**

```python
# config.py
class LLMProfile(BaseModel):
    base_url: str
    dialogue_model: str
    analyst_model: str
    ctx_tokens: int
    dialogue_temperature: float
    analyst_temperature: float
    dialogue_max_tokens: int
    analyst_max_tokens: int
    timeout_s: int


class LLMConfig(BaseModel):
    active: str = "cpu_small"
    profiles: dict[str, LLMProfile]


def get_profile(cfg: LLMConfig, name: str | None = None) -> LLMProfile:
    return cfg.profiles[name or cfg.active]


# engine / CLI
engine.set_model_profile("gpu_quality")  # rebuilds clients at runtime
# uv run kairos --profile gpu_quality       # per-run override
# KAIROS_LLM__ACTIVE=gpu_quality uv run kairos
```

**Structured outputs.** All non-dialogue calls use Pydantic models passed as
JSON schema (`response_format={"type":"json_schema", ...}`). If the server
doesn't honor it, retry with a GBNF grammar, then fall back to "JSON only"
prompting + parse/repair with `json_repair`-style handling.

Core schemas:

```python
class Signal(BaseModel):
    category: Literal[
        "evasion",
        "contradiction",
        "urgency",
        "secrecy",
        "financial",
        "travel",
        "identity",
        "emotional",
        "other",
    ]
    direction: Literal["incriminating", "exculpatory", "ambiguous"]
    strength: float = Field(ge=0, le=1)
    description: str
    quote: str | None = None


class Analysis(BaseModel):
    risk_delta: float = Field(ge=-0.5, le=0.5)
    confidence: float = Field(ge=0, le=1)
    trust_delta: float = Field(ge=-0.5, le=0.5)
    signals: list[Signal] = []
    contradictions: list[str] = []
    hypotheses: list[str] = []
    summary_update: str  # <= 60 words
    label_recommendation: Literal["suspected", "clean", "unsure"]
    label_reason: str
    recommended_tactic: str


class Directive(BaseModel):
    tactic: Literal[
        "rapport",
        "clarify",
        "probe_financial",
        "probe_travel",
        "probe_identity",
        "offer_help",
        "sympathize",
        "challenge_gently",
        "wrap_up",
        "casual",
    ]
    objective: str
    tone: Literal["casual", "warm", "professional", "curious", "reassuring"]
    avoid: list[str] = []
```

**Token budget.** Prompt budget = `profile.ctx_tokens` − `*_max_tokens` reserve
(small profile → ~3.5k prompt tokens). Simple estimator (chars/4 or `tiktoken`
when available). Assemble context in priority order: system persona → dossier
summary → salience-ranked memories → conversation summary (if long) → last N
messages → current directive. Trim from the middle; never drop the system prompt
or the latest turn. Summarize older turns when exceeding the budget.

**Resilience.** Timeouts + tenacity retries; if the analyst fails, keep chatting
and mark the dossier "analysis pending" (retry on next turn / background
worker). Surface errors as non-fatal TUI toasts.

---

## 7. Prompting & Agent Behavior

Prompts live as versioned markdown files under `kairos/llm/prompts/`.

1. **`kairos.md` — the agent persona.**
   - Role: friendly support rep for a fictional rewards/KYC desk.
   - Voice: short messages (1–3 sentences), casual, mirror the suspect's register,
     occasional emoji only if the suspect uses them, no jargon, no interrogation
     cadence.
   - Hard rules: never reveal being an agent/police; never threaten; never ask
     for real sensitive data; stay in cover; if asked directly, deflect
     plausibly ("ha, I just work the desk 😅").
   - Receives: dossier digest, memories, current directive, recent turns.
   - Tactic-conditioned: the directive shapes intent; the model writes the actual
     human-sounding line.

2. **`suspect.md` — the persona simulator.**
   - Receives persona (cover story, secret, motive, tells, triggers), trust
     level, story beat, and Kairos's message.
   - Rules: stay consistent; reveal clues gradually per beat; lie/evade when
     suspicious; trust gates what they disclose; never confess outright; vary
     message length and pacing; react realistically to pressure vs warmth.

3. **`director.md` — strategy.**
   - Inputs: dossier, beat goals, trust, last exchange.
   - Outputs a `Directive` (structured). Prevents the agent from looping or
     stacking probes; keeps the conversation goal-directed while natural.

4. **`profiler.md` — analyst.**
   - Inputs: new suspect message(s), recent context, existing dossier, known
     facts/contradictions.
   - Outputs `Analysis`. Must cite quotes, distinguish incriminating vs
     exculpatory, and avoid certainty beyond evidence.

5. **`summarizer.md` — memory compression.**
   - Produces ≤80-word rolling summaries and extracts durable `memories`
     (facts, promises, lies, open questions).

6. **`scenario.md` — case generator.**
   - Generates a persona + beats + opening hook as structured JSON, validated
     against a Pydantic schema, stored in `scenarios`.

**Anti-"obvious cop" tactics (encoded in Kairos prompt + director):**
rapport before probing, one question at a time, echo/mirror, offer help, use the
lure as cover, never rapid-fire questions, vary sentence length, admit small
"desk" imperfections, let silence/latency feel human.

---

## 8. Psychological Profiling & Label Policy

**Signals tracked:** evasiveness, contradictions, inconsistent timelines,
over-explanation, urgency/panic, secrecy/need-to-know, unusual financial or
travel detail, identity hedging, emotional volatility, rapport shifts.

**Score updates.** Each analyzed turn applies a bounded `risk_delta` and
`trust_delta`; evidence items are stored with strength. Composite risk is the
rolling score clamped to `[0,1]`.

**Label state machine** (with hysteresis to prevent flapping):

```
               risk >= 0.70  and conf >= 0.60  and #hard_flags >= 2
   unsure ───────────────────────────────────────────────────────► suspected
     ▲  │                                                             │
     │  │  risk <= 0.30 and conf >= 0.60 and turns >= 6              │
     │  └──────────────────────────────────────────────► clean      │
     │                                                               │
     └────────── new contradicting evidence (risk crosses 0.55) ◄────┘

   suspected ──► clean only via player override or strong exculpatory
                 evidence (conf >= 0.75) + explicit confirmation
```

- Minimum turns before an automatic final label (default 6).
- `unsure` is the safe default and the driver of follow-up conversations.
- Every transition writes to `label_history` with a human-readable reason.
- Player overrides are allowed and logged (`source='player'`); they feed the
  end-of-case accuracy stat, not the hidden ground truth directly.

**Fear of false positives.** The profiler prompt is calibrated toward
"hypothesis," requires quoted evidence, and the UI presents confidence, not
verdicts. The game scores *calibration*, not just correctness.

---

## 9. Memory & Cross-Conversation Recognition

- **Short-term:** last N messages within token budget.
- **Medium-term:** rolling conversation summary, regenerated every ~10 turns or
  on close.
- **Long-term:** `memories` rows (facts, promises, lies, open questions) with
  salience; injected top-k by salience/recency into prompts.
- **Dossier:** structured, always injected as a compact digest.
- **On re-contact:** load dossier + top memories + last summary; Kairos opens
  with a natural callback (e.g., clean contact: "Hey! Did the reward link work
  out okay?"). Behavior adapts to label:
  - `clean` → light casual chat, watch for new signals.
  - `unsure` → gentle continued probing, aim to resolve.
  - `suspected` → low-risk rapport, gather final corroboration, avoid alerting;
    escalate per story.
- **Optional stretch:** embeddings via llama.cpp embedding model + `sqlite-vec`
  for semantic fact recall. Deferred until the core works.

---

## 10. Story & Case System

**Structure.** Acts of several cases; each case = one suspect persona + 4–7
beats:

```
hook → rapport → first tell → pressure/trust test → reveal/climax → resolution
```

Each beat defines: goal, min turns, gating condition (trust/evidence), and
allowed tactics. The director advances beats; the profiler's `trust_delta` and
evidence gate progression.

**Case authoring.** `kairos/data/scenarios/*.json` (hand-authored) plus optional
procedural generation via `scenario.md`. A scenario includes persona, secret,
crime (fictional), tells, triggers, trust curve, beats, and hidden ground truth
for scoring.

**Meta-progression.** Day/wave counter, inbound queue, reputation/accuracy,
interludes (briefings, a looming "Oracle" antagonist), and endings. Repeat
contacts recur across waves to demonstrate memory.

**Safety framing.** All crimes/organizations are invented, non-actionable, and
clearly fictional. No real surveillance instructions or real-world targeting.

---

## 11. TUI Design (Textual)

**Screens**

1. **Boot/Briefing** — ASCII "KAIROS95" logo, typewriter case intro, "Press
   Enter to begin."
2. **Inbox** — `DataTable`: codename, display name, hook, label badge
   (red/amber/green), risk, trust, last contact. Filters + sort. Recent activity
   ticker.
3. **Conversation** — split layout:
   - Main: streaming chat log (role-colored, timestamps, typing indicator).
   - Sidebar **Dossier**: label badge, risk meter, trust meter, **cover-risk**
     meter, current beat, traits, red flags, exculpatory notes, evidence list,
     summary, open questions.
   - Bottom bar: **directive palette** in autopilot (type an intent such as
     "stay casual, ask about the payment"; Kairos writes the line) / **message
     input** in manual (type Kairos's exact words). Hotkeys: `space`
     pause/resume, `a` analyze now, `n` nudge, `h` director hint (manual),
     `l` set label, `tab` toggle autopilot/manual, `esc` back.
   - Status bar: active model profile (e.g. `cpu_small`), link status, day/wave.
4. **Archive/Dossier** — browse all contacts, histories, label timeline, export
   dossier to markdown/JSON.
5. **Resolution/Day Summary** — case outcome, calibration feedback, story beat.

**Look & feel.** Terminal-noir: dark background, amber/green accents, label
badges (`● suspected`, `● clean`, `● unsure`), monospaced, subtle borders, CRT
vibe via theme CSS. Respect no-color fallbacks.

**Concurrency.** Textual workers + async engine; stream deltas via messages/events
so the UI stays responsive. Suspect replies get a human-like typing delay.

---

## 12. Project Structure

```
Kairos95/
├── plan.md
├── pyproject.toml
├── uv.lock
├── .env.example
├── config.toml
├── README.md
├── scripts/
│   ├── run_llama.sh          # launch dialogue + analyst servers
│   └── seed_db.py
├── kairos/
│   ├── __main__.py           # Typer entrypoint
│   ├── config.py
│   ├── logging.py
│   ├── db/
│   │   ├── engine.py         # engine/session, PRAGMAs, user_version migrations
│   │   ├── models.py         # SQLAlchemy models
│   │   └── repositories.py   # contacts, conversations, messages, dossiers...
│   ├── llm/
│   │   ├── client.py         # AsyncOpenAI wrapper, streaming, retries, JSON
│   │   ├── registry.py       # model profiles: get/switch (cpu_small default)
│   │   ├── schemas.py        # Pydantic: Analysis, Directive, Persona, Beat...
│   │   ├── token_budget.py
│   │   └── prompts/
│   │       ├── kairos.md
│   │       ├── suspect.md
│   │       ├── director.md
│   │       ├── profiler.md
│   │       ├── summarizer.md
│   │       └── scenario.md
│   ├── core/
│   │   ├── engine.py         # ConversationEngine: turn loop, events
│   │   ├── director.py       # tactic selection + beat progression
│   │   ├── profiler.py       # analysis pipeline, evidence, risk
│   │   ├── labels.py         # state machine + thresholds + history
│   │   ├── memory.py         # context assembly, summaries, salience
│   │   ├── scenarios.py      # load/generate cases, ground truth
│   │   └── events.py         # stream/dossier/error event dataclasses
│   ├── tui/
│   │   ├── app.py            # Textual App, routing, global bindings
│   │   ├── screens/{boot,inbox,chat,archive,resolution}.py
│   │   ├── widgets/{chat_log,dossier,risk_meter,badges,input_bar}.py
│   │   └── theme.tcss
│   └── data/scenarios/*.json
└── tests/
    ├── conftest.py           # temp DB, fake LLM fixtures
    ├── test_labels.py
    ├── test_memory.py
    ├── test_profiler.py
    ├── test_repositories.py
    ├── test_director.py
    ├── test_engine.py        # scripted fake LLM turn loop
    └── test_token_budget.py
```

---

## 13. Implementation Phases

### Phase 0 — Scaffolding & Environment
- [ ] `uv init`, add deps (textual, rich, openai, httpx, sqlalchemy, pydantic,
      pydantic-settings, typer, tenacity, json-repair; dev: pytest,
      pytest-asyncio, respx, ruff, mypy).
- [ ] `config.py` (TOML + env), `.env.example`, logging.
- [ ] Model profiles in config (`cpu_small` default, `cpu_tiny`, `gpu_quality`)
      and a `--profile` CLI override.
- [ ] Verify/install `llama-server`; `scripts/run_llama.sh`; health check.
- **Done when:** `kairos --help` runs; health check reaches a stub server;
  `kairos --profile cpu_small` reports the resolved model profile.

### Phase 1 — Persistence & Domain
- [ ] SQLAlchemy models + `engine.py` (WAL, FKs, `user_version` migrations).
- [ ] Repositories with transactional methods and snapshot DTOs.
- [ ] Seed one deterministic scenario.
- **Done when:** CRUD round-trips pass tests; DB persists across restarts.

### Phase 2 — LLM Gateway & Prompts
- [ ] Async client with streaming, structured JSON, retries, timeouts.
- [ ] `LLMRegistry` for model profiles + runtime `set_model_profile()` switching.
- [ ] Pydantic schemas (Analysis, Directive, Persona, Beat, Summary).
- [ ] All prompt templates + few-shot examples.
- [ ] Token budget + context assembly (derived from profile `ctx_tokens`).
- **Done when:** against a live small `llama-server`, a sample turn produces
  valid `Analysis` and `Directive`; switching profiles rebuilds clients; budget
  trimming unit-tested.

### Phase 3 — Core Engine
- [ ] ConversationEngine turn loop (autopilot + manual), event emission.
- [ ] Director (tactic + beat progression).
- [ ] Profiler pipeline → evidence, risk, dossier patch, label recommendation.
- [ ] LabelPolicy state machine + history.
- [ ] Memory assembly + summarization; recognition on re-contact.
- **Done when:** scripted fake-LLM tests run multi-turn cases and produce
  deterministic labels; re-contact recalls prior facts.

### Phase 4 — TUI
- [ ] Textual app shell + theme + routing.
- [ ] Boot, Inbox, Chat (streaming + dossier sidebar), Archive, Resolution.
- [ ] Directive palette, pause/analyze/label hotkeys, mode toggle.
- [ ] Non-blocking workers; error toasts; loading/typing states.
- **Done when:** a full case is playable end-to-end with a live model.

### Phase 5 — Game & Story Integration
- [ ] Wave/day progression, inbound queue, reputation/calibration scoring.
- [ ] Follow-up scheduling for `unsure`; clean casual re-contact; suspected
      escalation.
- [ ] 3–5 authored scenarios + optional procedural generation.
- **Done when:** a multi-case session with a recurring contact is playable and
  memory visibly persists.

### Phase 6 — Polish & Hardening
- [ ] Failure handling: analyst down, malformed JSON, model timeouts.
- [ ] Token/context safety, long-conversation summarization.
- [ ] Export dossier (markdown/JSON); help/onboarding; README.
- [ ] Lint (`ruff`) + typecheck (`mypy`) clean; test suite green.

---

## 14. Testing & Quality

- **Unit:** label state machine (thresholds, hysteresis, overrides), token budget
  trimming, memory salience/selection, repository CRUD, JSON parsing/repair,
  model-profile resolution and runtime switching (`cpu_small` default).
- **Engine:** scripted fake LLM (fixture queue of dialogue/analysis outputs) to
  test the turn loop, beat progression, and re-contact recognition
  deterministically.
- **Profiler:** golden transcripts → expected evidence/labels (with tolerance).
- **Live smoke (opt-in):** run against a small local model, assert schema-valid
  outputs and no crash; not in CI by default.
- **Quality gates:** `ruff check`, `ruff format --check`, `mypy`, `pytest`.
- **Manual playtest checklist:** natural tone, cover never blown, dossier
  accuracy, re-contact memory, no context blowups, graceful offline behavior.

---

## 15. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| Agent sounds like a cop | Persona prompt + director tactic mix + short-message constraint + playtest rubric |
| Profiler false positives | Quoted evidence, confidence, hysteresis, "hypothesis" framing, calibration scoring |
| LLM ignores JSON schema | Schema response_format → GBNF fallback → parse/repair; validate with Pydantic |
| Context growth / OOM | Token budget from profile `ctx_tokens`, rolling summaries, salience memories |
| Local inference latency | Small `cpu_small` default, streaming, typing indicators, async workers, pause/queue |
| Suspects break character / contradict | Ground-truth persona + beats + summary injected; consistency checks in profiler |
| Story feels repetitive | Authored beats + varied tactics + procedural personas |
| Non-determinism in tests | Fake LLM fixtures; live tests gated behind a flag |
| Content/safety | Explicitly fictional, non-actionable crimes; guardrails in prompts |

---

## 16. Stretch Goals
- Semantic memory (llama.cpp embeddings + `sqlite-vec`) for long-term recall.
- Voice/audio layer; packaging as a standalone binary.
- Case editor + shareable scenario packs.
- "Oracle" meta-plot with betrayals and handler choices that change endings.
- Diff view of dossier evolution across conversations.
- At-rest DB encryption for the fiction's "classified files" flavor.

---

## 17. How to Run (target)

```bash
# 1) deps
uv sync

# 2) start models (profile-driven; default is small/CPU-friendly)
scripts/run_llama.sh cpu_small     # one small model on :8080 for both roles
# scripts/run_llama.sh gpu_quality # :8080 dialogue, :8081 analyst

# 3) configure (optional; config.toml already ships cpu_small as default)
cp .env.example .env

# 4) play
uv run kairos                      # resumes existing DB, uses llm.active
uv run kairos --profile gpu_quality # switch model profile for this run
uv run kairos --new-game           # fresh case file (backs up old DB)
uv run kairos --db ./case.db --config ./config.toml
```

At runtime the active profile is shown in the status bar. In code,
`engine.set_model_profile("gpu_quality")` (or `LLMRegistry.get(...)`) swaps the
dialogue/analyst clients without restarting the game.

---

## 18. Decisions & Open Questions

**Decided for the first build**

- Default play mode: **autopilot** (manual available anytime via `tab`).
- Default model profile: **`cpu_small`** (low-CPU friendly); `gpu_quality` is
  opt-in via config, `--profile`, or `engine.set_model_profile()`.
- On small systems the dialogue and analyst roles share one model/endpoint;
  split endpoints are opt-in, not required.

**Still open (decide during Phase 0)**

1. Exact small model: Qwen2.5-1.5B vs Llama-3.2-3B — benchmark both on the
   target CPU for latency and JSON reliability.
2. Scope of meta-plot: standalone cases first, then the "Oracle" arc.
3. DB encryption now or stretch?
4. Directive bar: free-form intent only, or free-form + curated tactic menu.
