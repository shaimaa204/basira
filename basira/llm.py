"""Thin wrapper around the Groq chat API, with a call counter for evaluation."""
import json
import os
import re

from groq import Groq

DEFAULT_MODEL = "openai/gpt-oss-120b"

_client = None
stats = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0}


def _get_client() -> Groq:
    global _client
    if _client is None:
        key = os.getenv("GROQ_API_KEY")
        if not key or key == "your_groq_key_here":
            raise RuntimeError(
                "GROQ_API_KEY is missing. Copy .env.example to .env and put your key there."
            )
        # The SDK retries short 429s; longer waits are handled by the eval runner
        _client = Groq(api_key=key, max_retries=2)
    return _client


def chat(system: str, user: str, temperature: float = 0.0, effort: str = "low") -> str:
    """Send one system + user message and return the reply text.

    `effort` sets how long reasoning models think before answering. Thinking tokens
    count against the daily limit, so simple steps use "low".
    """
    model = os.getenv("GROQ_MODEL", DEFAULT_MODEL)
    extra = {"reasoning_effort": effort} if model.startswith("openai/gpt-oss") else {}
    response = _get_client().chat.completions.create(
        model=model,
        temperature=temperature,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        **extra,
    )
    stats["calls"] += 1
    if response.usage:
        stats["prompt_tokens"] += response.usage.prompt_tokens or 0
        stats["completion_tokens"] += response.usage.completion_tokens or 0
    return (response.choices[0].message.content or "").strip()


def chat_json(system: str, user: str, effort: str = "low") -> dict:
    """Ask for a JSON object and parse it, tolerating code fences or extra text."""
    text = chat(system + "\nReply with ONLY a JSON object.", user, effort=effort)
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return {}
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}
