"""Ceefax wire-service sub-editor, RSS reader, and BBC article paragraph extractor.

Calls `gemini-3.5-flash-lite` with JSON Schema structured output when
`GEMINI_API_KEY` is present in the environment, and extracts full multi-paragraph
article copy directly from BBC RSS item links concurrently when running without
an API key.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import html
import json
import os
import re
from typing import Any
import unicodedata
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

from generator.tti_builder import sanitize_teletext_text, wrap_ceefax_text

GEMINI_MODEL = os.environ.get("CEEFAX_GEMINI_MODEL", "gemini-3.5-flash-lite")

CEEFAX_SYSTEM_PROMPT = (
    "You are a 1980s BBC Ceefax sub-editor in Television Centre. "
    "Write crisp, dry, factual wire-service British English. "
    "Rules: maximum 3 short paragraphs per story; each paragraph 1-2 short "
    "sentences (35-115 characters); headlines ALL CAPS <= 35 characters; "
    "zero emojis, zero Markdown, zero bullet points, zero exclamation marks; "
    "use £ for pounds and numerals for figures."
)

USER_AGENT = "Mozilla/5.0 (compatible; Ceefax100/1.1; +https://github.com/GlassOnTin/ceefax-100)"


@dataclass
class WireArticle:
    title: str
    headline_35: str
    short_index_35: str
    category: str
    paragraphs: list[str]
    url: str = ""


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
    body: dict[str, Any] = {
        "systemInstruction": {"parts": [{"text": CEEFAX_SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.3,
            "responseMimeType": "application/json",
            "responseSchema": response_schema,
        },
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
        for part in candidates[0].get("content", {}).get("parts") or []:
            if "text" in part:
                return json.loads(part["text"])
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError):
        return None
    return None


_CLEAN_NON_TELETEXT_RE = re.compile(
    r"[^\x20-\x7E\u00A3\u00BD\u00BC\u00BE\u2013\u2014\u2018\u2019\u201C\u201D]"
)


def to_ceefax_ascii(text: str) -> str:
    """Decode HTML entities, transliterate accents, and sanitize for UK G0 Teletext."""
    unescaped = html.unescape(text)
    normalized: list[str] = []
    for ch in unescaped:
        if ch in (
            "\u00a3",
            "\u00bd",
            "\u00bc",
            "\u00be",
            "\u2013",
            "\u2014",
            "\u2018",
            "\u2019",
            "\u201c",
            "\u201d",
        ):
            normalized.append(ch)
        elif ord(ch) > 0x7F:
            decomp = (
                unicodedata.normalize("NFKD", ch)
                .encode("ascii", "ignore")
                .decode("ascii")
            )
            normalized.append(decomp)
        else:
            normalized.append(ch)
    filtered = _CLEAN_NON_TELETEXT_RE.sub("", "".join(normalized))
    return sanitize_teletext_text(" ".join(filtered.split()))


def compress_headline_35(title: str, max_len: int = 35) -> str:
    """Compress a wire title into an ALL-CAPS Ceefax headline <= `max_len` chars."""
    clean = to_ceefax_ascii(title)
    for sep in (" - BBC", " | BBC"):
        if sep in clean:
            clean = clean.split(sep, 1)[0].strip()
    upper = clean.upper()
    if len(upper) <= max_len:
        return upper
    wrapped = wrap_ceefax_text(upper, width=max_len)
    return wrapped[0][:max_len] if wrapped else "LATEST UK NEWS"


def shorten_index_title(title: str, max_len: int = 35) -> str:
    clean = to_ceefax_ascii(title)
    for sep in (" - BBC", " | BBC"):
        if sep in clean:
            clean = clean.split(sep, 1)[0].strip()
    if len(clean) <= max_len:
        return clean
    wrapped = wrap_ceefax_text(clean, width=max_len)
    return wrapped[0][:max_len] if wrapped else clean[:max_len]


def split_wire_paragraphs(
    summary: str,
    extra_sentences: list[str] | None = None,
    max_paras: int = 3,
    max_para_chars: int = 148,
) -> list[str]:
    """Fit 2-4 crisp wire paragraphs within a single 40x25 Ceefax screen."""
    candidates: list[str] = []
    for raw in [summary] + (extra_sentences or []):
        clean = to_ceefax_ascii(raw)
        if not clean:
            continue
        # Trim over-long paragraphs cleanly on a sentence or word boundary
        if len(clean) > max_para_chars:
            sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", clean) if s.strip()]
            acc = ""
            for s in sents:
                if not acc:
                    acc = s
                elif len(acc) + 1 + len(s) <= max_para_chars:
                    acc = f"{acc} {s}"
                else:
                    break
            if len(acc) > max_para_chars:
                import textwrap

                wrapped = textwrap.wrap(acc, width=max_para_chars - 3, break_on_hyphens=False)
                acc = (wrapped[0].rstrip(".,;:") + ".") if wrapped else acc[:max_para_chars]
            clean = acc
        if clean and clean not in candidates:
            candidates.append(clean)
        if len(candidates) >= max_paras:
            break
    return candidates or ["Full details are being compiled by the Ceefax newsroom."]


_TEXT_BLOCK_RE = re.compile(
    r'<div[^>]*data-component="text-block"[^>]*>(.*?)</div>',
    re.DOTALL | re.IGNORECASE,
)
_P_TAG_RE = re.compile(r"<p[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
_STRIP_TAGS_RE = re.compile(r"<[^>]+>")


def fetch_bbc_article_paragraphs(url: str, timeout: float = 6.0) -> list[str]:
    """Extract clean prose paragraphs from a public BBC News / Sport article URL."""
    if not url or not url.startswith("http"):
        return []
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw_html = resp.read().decode("utf-8", errors="ignore")
        blocks = _TEXT_BLOCK_RE.findall(raw_html)
        source_chunks = blocks if blocks else [raw_html]
        paras: list[str] = []
        for chunk in source_chunks:
            for p_html in _P_TAG_RE.findall(chunk):
                plain = to_ceefax_ascii(_STRIP_TAGS_RE.sub("", p_html))
                if len(plain) < 35:
                    continue
                low = plain.lower()
                if any(
                    skip in low
                    for skip in (
                        "follow bbc",
                        "sign up for",
                        "listen to the best",
                        "bbc iplayer",
                        "bbc sounds",
                        "watch live",
                        "send your story",
                    )
                ):
                    continue
                paras.append(plain)
                if len(paras) >= 4:
                    return paras
        return paras
    except (urllib.error.URLError, TimeoutError, ValueError):
        return []


def fetch_bbc_rss_articles(
    rss_urls: list[str],
    category: str,
    limit: int = 10,
    *,
    fetch_bodies: bool = True,
    timeout: float = 8.0,
) -> list[WireArticle]:
    """Fetch RSS items and concurrently enrich them with multi-paragraph BBC article text."""
    raw_entries: list[tuple[str, str, str]] = []
    seen_titles: set[str] = set()

    for url in rss_urls:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                root = ET.fromstring(resp.read())
            for item in root.findall(".//item"):
                title = (item.findtext("title") or "").strip()
                desc = (item.findtext("description") or "").strip()
                link = (item.findtext("link") or "").strip()
                if (
                    not title
                    or not desc
                    or title.upper().startswith(("WATCH:", "LISTEN:"))
                    or title in seen_titles
                ):
                    continue
                seen_titles.add(title)
                raw_entries.append((title, desc, link))
                if len(raw_entries) >= limit:
                    break
        except (urllib.error.URLError, TimeoutError, ET.ParseError):
            continue
        if len(raw_entries) >= limit:
            break

    if not raw_entries:
        return []

    bodies: list[list[str]] = [[] for _ in raw_entries]
    if fetch_bodies:
        with ThreadPoolExecutor(max_workers=min(8, len(raw_entries))) as pool:
            futures = [
                pool.submit(fetch_bbc_article_paragraphs, link)
                for _, _, link in raw_entries
            ]
            for idx, fut in enumerate(futures):
                try:
                    bodies[idx] = fut.result()
                except Exception:
                    bodies[idx] = []

    articles: list[WireArticle] = []
    for (title, desc, link), body_paras in zip(raw_entries, bodies):
        paras = split_wire_paragraphs(
            desc,
            extra_sentences=body_paras,
            max_paras=3,
            max_para_chars=148,
        )
        articles.append(
            WireArticle(
                title=to_ceefax_ascii(title),
                headline_35=compress_headline_35(title, 35),
                short_index_35=shorten_index_title(title, 35),
                category=category,
                paragraphs=paras,
                url=link,
            )
        )
    return articles
