"""
Huddle - Flask backend.

Routes:
    GET  /            -> the single-page app
    GET  /api/samples -> bundled sample conversations for the "Load sample" picker
    POST /api/analyze -> run the two-agent pipeline on submitted text
    GET  /health      -> liveness check

DEMO_MODE=1 returns precomputed analyses for the bundled samples without calling
an LLM, so a live demo is bulletproof. Any non-sample input still hits the real
pipeline.
"""

import os

from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv

from demo_data import SAMPLES, DEMO_RESULTS
from memory import MemoryStore, answer_query

load_dotenv()

app = Flask(__name__)

DEMO_MODE = os.getenv("DEMO_MODE", "0") == "1"
store = MemoryStore()


def _match_demo_sample(text: str):
    """If the submitted text matches a bundled sample, return its key."""
    normalized = " ".join(text.split())
    for key, sample in SAMPLES.items():
        if " ".join(sample["text"].split()) == normalized:
            return key
    return None


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/health")
def health():
    return jsonify({"status": "ok", "demo_mode": DEMO_MODE})


@app.route("/api/samples")
def samples():
    return jsonify(
        {key: {"label": s["label"], "text": s["text"]} for key, s in SAMPLES.items()}
    )


@app.route("/api/analyze", methods=["POST"])
def analyze():
    data = request.get_json(silent=True) or {}
    conversation = (data.get("conversation") or "").strip()

    if len(conversation) < 30:
        return (
            jsonify({"error": "Paste a bit more conversation - at least a few lines."}),
            400,
        )

    # In demo mode, serve precomputed results for the bundled samples instantly.
    if DEMO_MODE:
        key = _match_demo_sample(conversation)
        if key:
            result = DEMO_RESULTS[key]
            store.add(conversation, result)
            return jsonify(result)

    try:
        from agents import analyze_conversation

        result = analyze_conversation(conversation)
        store.add(conversation, result)  # remember it for cross-conversation search
        return jsonify(result)
    except KeyError as exc:
        # Missing env var -> tell the user exactly what to configure.
        return (
            jsonify(
                {
                    "error": f"Provider not configured: missing {exc}. "
                    "Set it in your .env file (see .env.example)."
                }
            ),
            500,
        )
    except Exception as exc:  # noqa: BLE001 - surface a clean message to the UI
        return jsonify({"error": f"Analysis failed: {exc}"}), 500


@app.route("/api/memory/list")
def memory_list():
    store.ensure_seed()
    return jsonify({"conversations": store.list_summaries()})


@app.route("/api/memory/query", methods=["POST"])
def memory_query():
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    if len(question) < 3:
        return jsonify({"error": "Ask a fuller question."}), 400
    try:
        return jsonify(answer_query(question, store))
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": f"Memory query failed: {exc}"}), 500


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=True)
