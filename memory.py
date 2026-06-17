"""
Huddle - cross-conversation memory layer.

Every analyzed conversation is saved here with an embedding of its content.
Users can then ask questions across ALL past conversations ("what did we decide
about the refund API?", "every open action for Sam") and get an answer that is
synthesized from the stored records and cites which meeting each fact came from.

This turns Huddle from a single-conversation summarizer into the team's
searchable, accountable memory. It reuses the same provider-agnostic client as
the analysis pipeline (Azure / OpenAI / Ollama).

Storage is a simple JSON file with in-process cosine ranking - plenty for demo
scale, zero heavy dependencies, deploys anywhere.
"""

import os
import json
import time
import hashlib

import numpy as np

from demo_data import SAMPLES, DEMO_RESULTS

STORE_PATH = os.getenv("MEMORY_PATH", "memory_store.json")


# --------------------------------------------------------------------------- #
# Embeddings (provider-agnostic)
# --------------------------------------------------------------------------- #
def _embed_client():
    provider = os.getenv("PROVIDER", "azure").lower()
    if provider == "openai":
        from openai import OpenAI

        return OpenAI(api_key=os.environ["OPENAI_API_KEY"]), os.getenv(
            "OPENAI_EMBED_MODEL", "text-embedding-3-small"
        )
    if provider == "azure":
        from openai import AzureOpenAI

        client = AzureOpenAI(
            api_key=os.environ["AZURE_OPENAI_API_KEY"],
            azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
            api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21"),
        )
        return client, os.environ["AZURE_OPENAI_EMBED_DEPLOYMENT"]
    if provider == "ollama":
        from openai import OpenAI

        return OpenAI(
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
            api_key="ollama",
        ), os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
    raise ValueError(f"Unknown PROVIDER '{provider}'.")


def embed(text):
    """Return an embedding vector, or None if embeddings aren't available."""
    try:
        client, model = _embed_client()
        resp = client.embeddings.create(model=model, input=text[:8000])
        return resp.data[0].embedding
    except Exception:
        return None


def _cosine(a, b):
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na == 0 or nb == 0:
        return 0.0
    return float(np.dot(a, b) / (na * nb))


# --------------------------------------------------------------------------- #
# Store
# --------------------------------------------------------------------------- #
class MemoryStore:
    def __init__(self, path=STORE_PATH):
        self.path = path
        self.items = []
        self._load()

    def _load(self):
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    self.items = json.load(f)
            except Exception:
                self.items = []

    def _save(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.items, f, ensure_ascii=False)
        except Exception:
            pass

    @staticmethod
    def _compose(analysis):
        """Build the text we embed/search over from an analysis result."""
        parts = [analysis.get("summary", "")]
        for a in analysis.get("action_items", []):
            parts.append(
                f"Action: {a.get('task','')} (owner: {a.get('owner') or 'unassigned'}, due: {a.get('due') or 'none'})"
            )
        for d in analysis.get("decisions", []):
            parts.append(f"Decision: {d.get('decision','')}")
        for q in analysis.get("open_questions", []):
            parts.append(f"Open question: {q.get('question','')}")
        for le in analysis.get("loose_ends", []):
            parts.append(f"Loose end: {le.get('item','')} ({le.get('risk','')})")
        return "\n".join(p for p in parts if p)

    @staticmethod
    def _title(analysis, conversation):
        summary = (analysis.get("summary") or "").strip()
        if summary:
            words = summary.split()
            return " ".join(words[:7]) + ("\u2026" if len(words) > 7 else "")
        first = next(
            (l.strip() for l in conversation.splitlines() if l.strip()), "Conversation"
        )
        return first[:48]

    def _exists(self, conv_hash):
        return any(it.get("hash") == conv_hash for it in self.items)

    def add(self, conversation, analysis):
        conv_hash = hashlib.sha1(" ".join(conversation.split()).encode()).hexdigest()
        if self._exists(conv_hash):
            return  # don't store the same conversation twice
        doc = self._compose(analysis)
        self.items.append(
            {
                "id": conv_hash[:10],
                "hash": conv_hash,
                "title": self._title(analysis, conversation),
                "ts": time.time(),
                "conversation": conversation,
                "analysis": analysis,
                "doc": doc,
                "embedding": embed(doc),
            }
        )
        self._save()

    def ensure_seed(self):
        """Pre-populate with the bundled samples so memory is never empty in a demo."""
        if self.items:
            return
        for key, sample in SAMPLES.items():
            self.add(sample["text"], DEMO_RESULTS[key])

    def list_summaries(self):
        out = []
        for it in sorted(self.items, key=lambda x: x["ts"], reverse=True):
            a = it["analysis"]
            out.append(
                {
                    "id": it["id"],
                    "title": it["title"],
                    "ts": it["ts"],
                    "summary": a.get("summary", ""),
                    "counts": {
                        "actions": len(a.get("action_items", [])),
                        "decisions": len(a.get("decisions", [])),
                        "open_questions": len(a.get("open_questions", [])),
                        "loose_ends": len(a.get("loose_ends", [])),
                    },
                }
            )
        return out

    def search(self, query, k=6):
        """Rank stored conversations against the query. Cosine if embeddings exist, else keyword overlap."""
        if not self.items:
            return []
        qvec = embed(query)
        scored = []
        if qvec is not None and any(it.get("embedding") for it in self.items):
            for it in self.items:
                if it.get("embedding"):
                    scored.append((_cosine(qvec, it["embedding"]), it))
        else:
            terms = [t for t in query.lower().split() if len(t) > 2]
            for it in self.items:
                doc = it["doc"].lower()
                score = sum(doc.count(t) for t in terms)
                scored.append((score, it))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [it for _, it in scored[:k]]


# --------------------------------------------------------------------------- #
# RAG query
# --------------------------------------------------------------------------- #
ANSWER_SYSTEM = """You answer questions about a team's past conversations using ONLY \
the meeting records provided. Each record is numbered. When you state a fact, cite the \
meeting it came from with its number in square brackets, e.g. [2]. If the records do \
not contain the answer, say so plainly. Be concise and concrete. When asked about \
actions or owners, list them with their owner and due date as recorded."""


def answer_query(question, store):
    store.ensure_seed()
    results = store.search(question, k=6)
    if not results:
        return {
            "answer": "No conversations are stored yet. Analyze a conversation first.",
            "sources": [],
        }

    # Build numbered context from the retrieved records.
    blocks = []
    sources = []
    for i, it in enumerate(results, 1):
        a = it["analysis"]
        lines = [f"[{i}] {it['title']}", f"Summary: {a.get('summary','')}"]
        for act in a.get("action_items", []):
            lines.append(
                f"  - action: {act.get('task','')} | owner: {act.get('owner') or 'unassigned'} | due: {act.get('due') or 'none'} | priority: {act.get('priority','')}"
            )
        for d in a.get("decisions", []):
            lines.append(f"  - decision: {d.get('decision','')}")
        for q in a.get("open_questions", []):
            lines.append(f"  - open question: {q.get('question','')}")
        for le in a.get("loose_ends", []):
            lines.append(f"  - loose end: {le.get('item','')} ({le.get('risk','')})")
        blocks.append("\n".join(lines))
        sources.append(
            {
                "n": i,
                "id": it["id"],
                "title": it["title"],
                "summary": a.get("summary", ""),
            }
        )

    context = "\n\n".join(blocks)
    user = f"Meeting records:\n\n{context}\n\nQuestion: {question}\n\nAnswer, citing meeting numbers."

    try:
        from agents import _get_client_and_model, _chat

        client, model = _get_client_and_model()
        answer = _chat(client, model, ANSWER_SYSTEM, user, force_json=False)
    except Exception as exc:
        # Graceful fallback: no LLM available -> return the matched records directly.
        answer = (
            "LLM not configured, showing the most relevant stored meetings instead. "
            "Set a provider in .env to get synthesized answers.\n\n"
            + "\n\n".join(
                b.split("\n", 1)[0] + " - " + s["summary"]
                for b, s in zip(blocks, sources)
            )
        )

    return {"answer": answer, "sources": sources}
