# Huddle

**Turn any messy team conversation into clear, accountable action — with nothing falling through the cracks.**

Submitted to **Microsoft Build AI** · Theme: *AI at Work: Productivity & Teamwork Reimagined*

---

## The problem

Decisions get made in meetings, Slack threads, and email chains — and then they leak.
A task gets mentioned but never gets an owner. A question gets raised and quietly dropped.
A deadline is implied but never written down. By the time anyone notices, the work has stalled.
The signal is *in* the conversation; it just never makes it out in a form a team can act on.

## What Huddle does

Paste a transcript, thread, or chain. A small agent pipeline reads it and returns:

- **TL;DR** — a 2–3 sentence summary of what happened and what came out of it
- **Action items** — each with owner, due date, and priority (and a clear flag when an owner or date is *missing*)
- **Decisions** — what the group actually settled on
- **Open questions** — things raised but never resolved
- **Loose ends** — the headline feature: everything at risk of falling through the cracks (unowned tasks, undated commitments, dropped threads), each with the reason it's a risk
- **A ready-to-send follow-up message** — a recap the team can post immediately
- **Gap flags** — the top blockers a lead should resolve before the work can move

Every extracted item is **grounded**: click it and Huddle highlights the exact line in the
original conversation it came from. No "trust me, the AI said so" — you see the receipt.

## Team memory (cross-conversation)

Single meetings are useful; a team's *history* is where things really get lost. Every
conversation you analyze is remembered, embedded, and made searchable. Switch to the
**Team memory** tab and ask questions across everything:

- *"What did we decide about the refund API?"*
- *"Every open action for Sam."*
- *"What's at risk before the v2 launch?"*

Huddle retrieves the most relevant past conversations (semantic search over their
embeddings) and synthesizes an answer that **cites which meeting each fact came from**.
This is retrieval-augmented generation over your own accountable records — institutional
memory that doesn't evaporate when someone leaves the team.

## Why it fits the theme

The brief asks for tools that *"eliminate repetitive work"*, deliver *"AI-powered conversation
summaries"*, and *"make sure no idea gets lost and no task falls through the cracks."*
Huddle's entire design is built around that last line: the **Loose ends** view and grounded
sources exist specifically so nothing quietly disappears after a conversation ends.

---

## Architecture

```
            ┌─────────────────────────────────────────────┐
   raw      │  Agent 1 — Analyst                            │
 conversa-  │  extracts grounded structure (JSON):          │
  tion ───▶ │  summary · actions · decisions · questions ·  │ ──┐
            │  loose ends, each with a verbatim source quote │   │
            └─────────────────────────────────────────────┘   │
                                                                ▼
            ┌─────────────────────────────────────────────┐
            │  Agent 2 — Editor                             │
            │  drafts the follow-up message + flags the top │ ──▶  structured result
            │  gaps a lead must resolve                      │       (rendered + grounded
            └─────────────────────────────────────────────┘        in the web UI)
```

- **Backend:** Flask (`app.py`), two-agent pipeline (`agents.py`, `prompts.py`)
- **Memory:** `memory.py` — provider-agnostic embeddings + a persistent JSON vector store with cosine ranking and a RAG query that cites its sources
- **Frontend:** vanilla HTML/CSS/JS, two-pane workspace with click-to-ground source highlighting, plus a Team memory view
- **LLM:** one OpenAI-compatible client that runs against **Azure OpenAI**, **OpenAI**, or **Ollama** — switch with a single env var
- **Demo mode:** precomputed results for the bundled samples so a live demo never fails

---

## Run it

```bash
pip install -r requirements.txt
cp .env.example .env          # then edit .env
python app.py                 # open http://localhost:5000
```

### Choosing a provider (edit `.env`)

| Provider | Set `PROVIDER=` | Needs |
|----------|-----------------|-------|
| Azure OpenAI *(recommended for this hackathon)* | `azure` | endpoint, key, deployment name |
| OpenAI | `openai` | `OPENAI_API_KEY`, `OPENAI_MODEL` |
| Ollama (local, RTX 4060) | `ollama` | a pulled model, e.g. `ollama pull llama3.1` |

> Out of the box `.env.example` ships with `DEMO_MODE=1`, so you can run and demo the three
> bundled samples immediately with no key. Set `DEMO_MODE=0` once your provider is configured
> to analyze your own conversations.

---

## Demo script (60 seconds)

1. Open the app — three sample buttons up top (standup, client call, Slack thread).
2. Click **Daily standup** → **Analyze**.
3. Point at the **Loose ends** tab: the merchant-ops notice has a drafter but no recipient, and rate-limiting got parked with no owner — both flagged with *why*.
4. Click any action item → the source line lights up in the transcript on the left. "Every item traces back to the conversation."
5. Open the **Follow-up** tab → **Copy**. "That's a recap ready to paste into Slack."

---

## Project layout

```
huddle/
├── app.py            # Flask routes, demo mode, error handling
├── agents.py         # provider factory + two-agent pipeline
├── prompts.py        # Analyst & Editor system prompts and JSON schema
├── memory.py         # cross-conversation memory: embeddings, store, RAG query
├── demo_data.py      # bundled samples + precomputed analyses
├── requirements.txt
├── .env.example
├── templates/index.html
└── static/styles.css, app.js
```

## AI tools used

- **LLM (reasoning core):** Azure OpenAI / OpenAI `gpt-4o-mini`-class models, or local models via Ollama — powering both the Analyst and Editor agents through one OpenAI-compatible interface.
- **Agent design:** a lightweight, purpose-built two-agent pipeline (Analyst → Editor) with strict JSON-schema prompting and JSON mode for reliable structured output.
- **Built with:** Claude (Anthropic) as an AI pair-programmer during development.

## Team

| Name | Role |
|------|------|
| Nitin Choudhari | Solo build — architecture, backend, agent design, frontend, prompts |

*(Update this table if you add teammates — the hackathon allows up to 3.)*

## Honest limitations

- The grounding match is a line-level substring/fragment match on the model's source quote — robust for typical transcripts, not a token-exact span aligner.
- Quality of extraction tracks the chosen model; `gpt-4o-mini` / Azure equivalents are a good speed–quality balance, local Ollama models are a step below but fully private.
- Built as a hackathon prototype: no auth, no persistence, single-conversation at a time.
