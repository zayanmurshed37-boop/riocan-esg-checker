"""Embeddings through OpenRouter (same team key as the chat model).

Turns text into vectors so we can compare meaning (cosine similarity), not just shared words.
"""
import math

import requests

from config import EMBED_MODEL, HAS_API_KEY, OPENROUTER_API_KEY

EMBED_URL = "https://openrouter.ai/api/v1/embeddings"


def embed(texts, batch=64):
    """Return one vector (list of floats) per text. Raises if no key or the API fails."""
    if not HAS_API_KEY:
        raise RuntimeError("No OPENROUTER_API_KEY: embeddings unavailable.")
    vectors = []
    for i in range(0, len(texts), batch):
        chunk = [t[:8000] or " " for t in texts[i:i + batch]]
        from analyzer import post_openrouter  # same retry / stop rules as the chat calls
        resp = post_openrouter(EMBED_URL, {"model": EMBED_MODEL, "input": chunk})
        if resp.status_code != 200:
            raise RuntimeError(f"Embedding error {resp.status_code}: {resp.text[:200]}")
        data = sorted(resp.json()["data"], key=lambda d: d["index"])
        vectors.extend(d["embedding"] for d in data)
    return vectors


def cosine(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0
