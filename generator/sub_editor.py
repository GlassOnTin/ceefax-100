"""Ceefax wire-service sub-editor (Gemini API + deterministic fallback).

Calls `gemini-3.5-flash-lite` with JSON Schema structured output when
`GEMINI_API_KEY` is present in the environment, and falls back cleanly to
deterministic BBC Ceefax 38-column wire compression when running without a key
or with `--offline` / `--no-llm`.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from typing import Any

from generator.tti_builder import sanitize_teletext_text, wrap_ceefax_text

GEMINI_MODEL = os.environ.get("CEEFAX_GEMINI_MODEL", "gemini-3.5-flash-lite")

CEEFAX_SYSTEM_PROMPT = (
    "You are a 1980s BBC Ceefax sub-editor in Television Centre. "
    "Write crisp, dry, factual wire-service British English. "
    "Rules: maximum 3 short paragraphs per story; each paragraph 1-2 short "
    "sentences (35-110 characters); headlines ALL CAPS <= 35 characters; "
    "zero emojis, zero Markdown, zero bullet points, zero exclamation marks; "
    "use £ for pounds and numerals for figures."
)


def has_gemini_key() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY", "").strip())


def call_gemini_json(
    prompt: str,
    response_schema: dict[str, Any],
    *,
    use_search_grounding: bool = False,
    timeout_sec: float = 20.0,
) -> dict[str, Any] | None:
    """Request structured JSON from Gemini; returns None if unconfigured or on HTTP error."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{GEMINI_MODEL}:generateContent?key={api_key}"
    )
    generation_config: dict[str, Any] = {
        "temperature": 0.3,
        "responseMimeType": "application/json",
        "responseSchema": response_schema,
    }
    body: dict[str, Any] = {
        "systemInstruction": {"parts": [{"text": CEEFAX_SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": generation_config,
    }
    if use_search_grounding:
        body["tools"] = [{"google_search": {}}]

    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        candidates = payload.get("candidates") or []
        if not candidates:
            return None
        parts = candidates[0].get("content", {}).get("parts") or []
        for part in parts:
            if "text" in part:
                return json.loads(part["text"])
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError):
        return None
    return None


_CLEAN_NON_TELETEXT_RE = re.compile(r"[^\x20-\x7E\u00A3\u00BD\u00BC\u00BE\u2013\u2014\u2018\u2019\u201C\u201D]")


def to_ceefax_ascii(text: str) -> str:
    """Strip unsupported Unicode glyphs cleanly before `sanitize_teletext_text`."""
    # Normalize common European accented characters to plain ASCII equivalents
    import unicodedata

    normalized: list[str] = []
    for ch in text:
        if ch in ("\u00a3", "\u00bd", "\u00bc", "\u00be", "\u2013", "\u2014", "\u2018", "\u2019", "\u201c", "\u201d"):
            normalized.append(ch)
        elif ord(ch) > 0x7F:
            decomp = unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode("ascii")
            normalized.append(decomp)
        else:
            normalized.append(ch)
    filtered = _CLEAN_NON_TELETEXT_RE.sub("", "".join(normalized))
    return sanitize_teletext_text(" ".join(filtered.split()))


def compress_headline_35(title: str, max_len: int = 35) -> str:
    """Compress a wire title into an ALL-CAPS Ceefax headline <= `max_len` chars."""
    clean = to_ceefax_ascii(title)
    # Trim trailing attribution like " - BBC News"
    for sep in (" - BBC", " | BBC"):
        if sep in clean:
            clean = clean.split(sep, 1)[0].strip()
    upper = clean.upper()
    if len(upper) <= max_len:
        return upper
    wrapped = wrap_ceefax_text(upper, width=max_len)
    return wrapped[0][:max_len] if wrapped else "LATEST UK NEWS"


def split_wire_paragraphs(summary: str, extra_sentences: list[str] | None = None) -> list[str]:
    """Build 2-3 concise Ceefax paragraphs from an RSS description."""
    clean = to_ceefax_ascii(summary)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean) if s.strip()]
    if extra_sentences:
        for extra in extra_sentences:
            ec = to_ceefax_ascii(extra)
            if ec and ec not in sentences:
                sentences.append(ec)
    if not sentences:
        return ["Full details are being compiled by the Ceefax newsroom."]
    return sentences[:3]
