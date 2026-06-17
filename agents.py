"""
LLM integration and the Huddle two-agent pipeline.

One provider-agnostic client supports three backends, selected by the PROVIDER
env var, so the same code runs against Azure OpenAI (default, since this is a
Microsoft hackathon), the public OpenAI API, or a local Ollama instance.

    PROVIDER=azure   -> Azure OpenAI       (AZURE_OPENAI_* env vars)
    PROVIDER=openai  -> OpenAI public API  (OPENAI_API_KEY, OPENAI_MODEL)
    PROVIDER=ollama  -> local Ollama       (OLLAMA_MODEL, runs on your RTX 4060)
"""

import os
import json
import re

from prompts import (
    ANALYST_SYSTEM,
    ANALYST_USER_TEMPLATE,
    EDITOR_SYSTEM,
    EDITOR_USER_TEMPLATE,
)


# --------------------------------------------------------------------------- #
# Provider factory
# --------------------------------------------------------------------------- #
def _get_client_and_model():
    """Return (client, model_name) for the configured provider.

    Uses the `openai` SDK throughout: OpenAI, Azure OpenAI, and Ollama all speak
    the same chat-completions interface, so the rest of the pipeline never has to
    care which backend is live.
    """
    provider = os.getenv("PROVIDER", "azure").lower()

    if provider == "azure":
        from openai import AzureOpenAI

        client = AzureOpenAI(
            api_key=os.environ["AZURE_OPENAI_API_KEY"],
            azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"],
            api_version=os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21"),
        )
        # For Azure, the "model" is the deployment name you created in the portal.
        model = os.environ["AZURE_OPENAI_DEPLOYMENT"]
        return client, model

    if provider == "openai":
        from openai import OpenAI

        client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
        model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        return client, model

    if provider == "ollama":
        from openai import OpenAI

        # Ollama exposes an OpenAI-compatible endpoint; the api_key is ignored.
        client = OpenAI(
            base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
            api_key="ollama",
        )
        model = os.getenv("OLLAMA_MODEL", "llama3.1")
        return client, model

    raise ValueError(f"Unknown PROVIDER '{provider}'. Use azure, openai, or ollama.")


# --------------------------------------------------------------------------- #
# Robust JSON parsing
# --------------------------------------------------------------------------- #
def _parse_json(raw: str) -> dict:
    """Parse model output into a dict, tolerating stray prose or code fences."""
    raw = raw.strip()
    # Strip ```json ... ``` fences if the model added them anyway.
    raw = re.sub(r"^```(?:json)?", "", raw).strip()
    raw = re.sub(r"```$", "", raw).strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Last resort: grab the outermost {...} block.
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


def _chat(client, model, system: str, user: str, force_json: bool) -> str:
    """Single chat-completion call. Requests JSON mode where the backend supports it."""
    kwargs = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.2,
    }
    if force_json:
        # JSON mode is supported by Azure/OpenAI; Ollama supports format=json via
        # a slightly different path, so we degrade gracefully if it's rejected.
        kwargs["response_format"] = {"type": "json_object"}
    try:
        resp = client.chat.completions.create(**kwargs)
    except Exception:
        kwargs.pop("response_format", None)
        resp = client.chat.completions.create(**kwargs)
    return resp.choices[0].message.content


# --------------------------------------------------------------------------- #
# The two-agent pipeline
# --------------------------------------------------------------------------- #
def analyze_conversation(conversation: str) -> dict:
    """Run Analyst -> Editor and return the combined, frontend-ready result."""
    client, model = _get_client_and_model()

    # Agent 1: Analyst -> structured, grounded breakdown.
    analyst_raw = _chat(
        client,
        model,
        ANALYST_SYSTEM,
        ANALYST_USER_TEMPLATE.format(conversation=conversation),
        force_json=True,
    )
    analysis = _parse_json(analyst_raw)

    # Normalize: guarantee every expected key exists so the UI never breaks.
    analysis.setdefault("summary", "")
    for key in ("action_items", "decisions", "open_questions", "loose_ends"):
        analysis.setdefault(key, [])

    # Agent 2: Editor -> follow-up message + gap flags.
    editor_raw = _chat(
        client,
        model,
        EDITOR_SYSTEM,
        EDITOR_USER_TEMPLATE.format(
            conversation=conversation,
            analysis_json=json.dumps(analysis, ensure_ascii=False),
        ),
        force_json=True,
    )
    editor = _parse_json(editor_raw)

    analysis["follow_up_message"] = editor.get("follow_up_message", "")
    analysis["gaps_flagged"] = editor.get("gaps_flagged", [])
    analysis["provider"] = os.getenv("PROVIDER", "azure").lower()
    return analysis
