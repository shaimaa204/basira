"""Thin wrapper around the Groq chat API."""
import os

from groq import Groq

DEFAULT_MODEL = "llama-3.3-70b-versatile"

_client = None


def _get_client() -> Groq:
    global _client
    if _client is None:
        key = os.getenv("GROQ_API_KEY")
        if not key or key == "your_groq_key_here":
            raise RuntimeError(
                "GROQ_API_KEY is missing. Copy .env.example to .env and put your key there."
            )
        _client = Groq(api_key=key)
    return _client


def chat(system: str, user: str, temperature: float = 0.0) -> str:
    """Send one system + user message and return the reply text."""
    response = _get_client().chat.completions.create(
        model=os.getenv("GROQ_MODEL", DEFAULT_MODEL),
        temperature=temperature,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    return response.choices[0].message.content.strip()
