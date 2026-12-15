"""Ceefax wire-service sub-editor, RSS reader, and BBC article paragraph extractor.

Supports xAI Grok (`XAI_API_KEY` / `GROK_API_KEY`, default `grok-4-1-fast-non-reasoning`)
and Google Gemini (`GEMINI_API_KEY`, default `gemini-3.5-flash-lite`) with strict JSON
Schema structured outputs, falling back to direct concurrent BBC article extraction
and deterministic generators when no API key is configured.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import html
from html.parser import HTMLParser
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
GROK_MODEL = os.environ.get("CEEFAX_GROK_MODEL", "").strip()
_GROK_DEFAULT_MODELS = ("grok-4-1-fast-non-reasoning", "grok-4-1-fast", "grok-3-mini")
XAI_CHAT_URL = "https://api.x.ai/v1/chat/completions"

# A story page packs whole paragraphs into rows 4..21 (17 x 39 cells), so the
# sub-editor is asked for enough copy to fill it rather than 3 short paragraphs.
CEEFAX_SYSTEM_PROMPT = (
    "You are a 1980s BBC Ceefax sub-editor in Television Centre. "
    "Write crisp, dry, factual wire-service British English. "
    "Rules: a story fills one 40x25 screen, so write as many short paragraphs "
    "as will fit (roughly 5-7, each 1-3 sentences and 35-200 characters); "
    "headlines are ALL CAPS up to 110 characters, while all body paragraphs and "
    "horoscope predictions MUST be normal mixed sentence case (never ALL CAPS); "
    "zero emojis, zero Markdown, zero bullet points, zero exclamation marks; "
    "use £ for pounds and numerals for figures."
)

USER_AGENT = "Mozilla/5.0 (compatible; Ceefax100/1.1; +https://github.com/GlassOnTin/ceefax-100)"

# Longest story headline that still fits the 3 rows allowed above body copy
# (3 rows x 39 characters).
STORY_HEADLINE_MAX = 117


@dataclass
class WireArticle:
    title: str
    headline_35: str
    short_index_35: str
    category: str
    paragraphs: list[str]
    url: str = ""
    headline: str = ""  # untruncated ALL CAPS headline for story pages

    def story_headline(self) -> str:
        """Full story headline, falling back to the 35-char index lead line."""
        return self.headline or self.headline_35


def _get_grok_key() -> str:
    return (
        os.environ.get("XAI_API_KEY", "").strip()
        or os.environ.get("GROK_API_KEY", "").strip()
    )


def has_gemini_key() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY", "").strip())


def has_grok_key() -> bool:
    return bool(_get_grok_key())


def has_llm_key() -> bool:
    return has_grok_key() or has_gemini_key()


def _to_openai_json_schema(node: Any) -> Any:
    """Convert Gemini-style uppercase JSON schema nodes into OpenAI/xAI Draft-07 schema."""
    if not isinstance(node, dict):
        return node
    out: dict[str, Any] = {}
    for k, v in node.items():
        if k == "type" and isinstance(v, str):
            out[k] = v.lower()
        elif k == "properties" and isinstance(v, dict):
            out[k] = {pk: _to_openai_json_schema(pv) for pk, pv in v.items()}
        elif k == "items":
            out[k] = _to_openai_json_schema(v)
        else:
            out[k] = v
    if out.get("type") == "object":
        out.setdefault("additionalProperties", False)
    return out


def call_grok_json(
    prompt: str,
    response_schema: dict[str, Any],
    *,
    timeout_sec: float = 20.0,
) -> dict[str, Any] | None:
    """Request structured JSON from xAI Grok; returns None if unconfigured or on HTTP error."""
    api_key = _get_grok_key()
    if not api_key:
        return None

    models = (GROK_MODEL,) if GROK_MODEL else _GROK_DEFAULT_MODELS
    oa_schema = _to_openai_json_schema(response_schema)

    for model_id in models:
        body = {
            "model": model_id,
            "temperature": 0.3,
            "messages": [
                {"role": "system", "content": CEEFAX_SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "ceefax_output",
                    "strict": True,
                    "schema": oa_schema,
                },
            },
        }
        req = urllib.request.Request(
            XAI_CHAT_URL,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
                "User-Agent": USER_AGENT,
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            choices = payload.get("choices") or []
            if choices:
                content = (choices[0].get("message") or {}).get("content", "")
                if content:
                    return json.loads(content)
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                return None
            continue
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, TypeError):
            continue
    return None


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


def call_llm_json(
    prompt: str,
    response_schema: dict[str, Any],
    *,
    use_search_grounding: bool = False,
    timeout_sec: float = 20.0,
) -> dict[str, Any] | None:
    """Call the configured structured-output LLM provider (xAI Grok or Google Gemini)."""
    pref = os.environ.get("CEEFAX_LLM_PROVIDER", "auto").strip().lower()
    if pref == "gemini":
        return call_gemini_json(
            prompt,
            response_schema,
            use_search_grounding=use_search_grounding,
            timeout_sec=timeout_sec,
        )
    if pref == "grok":
        return call_grok_json(prompt, response_schema, timeout_sec=timeout_sec)

    # Auto: try Grok first when XAI/GROK key is configured, else Gemini (with backup fallback)
    if has_grok_key():
        res = call_grok_json(prompt, response_schema, timeout_sec=timeout_sec)
        if res is not None:
            return res
    if has_gemini_key():
        return call_gemini_json(
            prompt,
            response_schema,
            use_search_grounding=use_search_grounding,
            timeout_sec=timeout_sec,
        )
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


def full_headline(title: str, max_len: int = STORY_HEADLINE_MAX) -> str:
    """Return the untruncated ALL CAPS headline a story page wraps at 39 columns."""
    clean = to_ceefax_ascii(title)
    for sep in (" - BBC", " | BBC"):
        if sep in clean:
            clean = clean.split(sep, 1)[0].strip()
    upper = clean.upper()
    if len(upper) <= max_len:
        return upper or "LATEST UK NEWS"
    # Keep as many whole words as the 39-column x 3-row budget allows
    kept: list[str] = []
    length = 0
    for word in upper.split():
        if kept and length + 1 + len(word) > max_len:
            break
        length += len(word) + (1 if kept else 0)
        kept.append(word)
    return " ".join(kept) or "LATEST UK NEWS"


def shorten_index_title(title: str, max_len: int = 35) -> str:
    clean = to_ceefax_ascii(title)
    for sep in (" - BBC", " | BBC"):
        if sep in clean:
            clean = clean.split(sep, 1)[0].strip()
    if len(clean) <= max_len:
        return clean
    wrapped = wrap_ceefax_text(clean, width=max_len)
    return wrapped[0][:max_len] if wrapped else clean[:max_len]


def _normalise_for_match(text: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", text.lower()).split())


def _near_duplicate(new: str, existing: str) -> str:
    """Compare `new` with an accepted paragraph: 'replace', 'skip' or ''."""
    a, b = _normalise_for_match(new), _normalise_for_match(existing)
    if not a or not b:
        return ""
    if a in b:
        return "skip"  # new paragraph is contained in the fuller one already kept
    if b in a:
        return "replace"  # new paragraph is the fuller version of the kept one
    wa, wb = set(a.split()), set(b.split())
    # Similar beyond coincidence: most of the smaller paragraph's vocabulary is
    # shared (short paragraphs are too easily confused, so a minimum size applies)
    if min(len(wa), len(wb)) >= 8 and len(wa & wb) / min(len(wa), len(wb)) >= 0.8:
        return "skip"
    return ""


def split_wire_paragraphs(
    summary: str,
    extra_sentences: list[str] | None = None,
    max_paras: int = 12,
) -> list[str]:
    """Collect the wire copy for one story: the RSS summary, then article paragraphs.

    Paragraphs are returned in reading order without the old 3-paragraph /
    148-character cap; `news.build_story_rows` decides what fits on screen.
    Near-duplicate paragraphs (the BBC often repeats the RSS summary as the
    article's opening paragraph) are dropped in favour of the fuller text.
    """
    candidates: list[str] = []
    for raw in [summary] + (extra_sentences or []):
        clean = to_ceefax_ascii(raw)
        if not clean:
            continue
        replaced_at = -1
        duplicate = False
        for idx, kept in enumerate(candidates):
            verdict = _near_duplicate(clean, kept)
            if verdict == "replace":
                replaced_at = idx
                break
            if verdict == "skip":
                duplicate = True
                break
        if replaced_at >= 0:
            candidates[replaced_at] = clean
        elif not duplicate and clean not in candidates:
            candidates.append(clean)
        if len(candidates) >= max_paras:
            break
    return candidates or ["Full details are being compiled by the Ceefax newsroom."]


# Elements whose <p> children are navigation, captions or chrome, never body copy.
_NON_BODY_ANCESTORS = frozenset(
    {"figcaption", "figure", "header", "footer", "nav", "aside", "button", "table"}
)
_VOID_ELEMENTS = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
     "param", "source", "track", "wbr"}
)
# Body-block markers on BBC article pages: current `data-testid="rich-text"`
# and the legacy `data-component="text-block"` wrapper.
_BODY_MARKERS = ("rich-text", "text-block")
_EXTERNAL_LINK_RE = re.compile(r",\s*external\b")
_BOILERPLATE = (
    "follow bbc",
    "sign up for",
    "listen to the best",
    "bbc iplayer",
    "bbc sounds",
    "watch live",
    "send your story",
)


class _BbcParagraphParser(HTMLParser):
    """Record every `<p>` with its ancestor attributes and whether it is in `<article>`.

    The BBC renames its hashed CSS classes regularly, so body copy is identified
    by stable data attributes and by position inside `<article>`, while captions
    (`<figcaption>`) and page chrome are excluded structurally.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._stack: list[tuple[str, str]] = []
        self._article_depth = 0
        self._capture: list[str] | None = None
        self._capture_marked = False
        self._capture_in_article = False
        self._capture_skip = False
        self.paragraphs: list[tuple[bool, bool, bool, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_text = " ".join(
            f"{key}={value}" for key, value in attrs if key and value is not None
        )
        if tag == "br":
            if self._capture is not None:
                self._capture.append(" ")
            return
        if tag in _VOID_ELEMENTS:
            return
        self._stack.append((tag, attr_text))
        if tag == "p" and self._capture is None:
            self._capture = []
            self._capture_marked = any(m in a for _, a in self._stack for m in _BODY_MARKERS)
            self._capture_in_article = self._article_depth > 0
            self._capture_skip = any(name in _NON_BODY_ANCESTORS for name, _ in self._stack)
        elif tag == "article":
            self._article_depth += 1

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "br" and self._capture is not None:
            self._capture.append(" ")

    def handle_endtag(self, tag: str) -> None:
        while self._stack:
            name, _ = self._stack.pop()
            if name == "p" and self._capture is not None:
                # BBC appends a visually-hidden ", external" to off-site links
                text = " ".join(_EXTERNAL_LINK_RE.sub("", "".join(self._capture)).split())
                if text:
                    self.paragraphs.append(
                        (
                            self._capture_marked,
                            self._capture_in_article,
                            self._capture_skip,
                            text,
                        )
                    )
                self._capture = None
            if name == tag:
                if name == "article" and self._article_depth:
                    self._article_depth -= 1
                break

    def handle_data(self, data: str) -> None:
        if self._capture is not None:
            self._capture.append(data)


def extract_bbc_paragraphs(raw_html: str, *, min_chars: int = 35, limit: int = 12) -> list[str]:
    """Pull clean prose paragraphs out of a BBC News / Sport article page."""
    parser = _BbcParagraphParser()
    try:
        parser.feed(raw_html)
        parser.close()
    except (ValueError, AssertionError):  # malformed markup must not break a fetch
        return []
    marked = [text for is_marked, _, skip, text in parser.paragraphs if is_marked and not skip]
    pool = marked or [text for _, in_article, skip, text in parser.paragraphs if in_article and not skip]
    paras: list[str] = []
    for text in pool:
        plain = to_ceefax_ascii(text)
        if len(plain) < min_chars:
            continue
        low = plain.lower()
        if any(skip in low for skip in _BOILERPLATE):
            continue
        paras.append(plain)
        if len(paras) >= limit:
            break
    return paras


def fetch_bbc_article_paragraphs(url: str, timeout: float = 6.0) -> list[str]:
    """Extract clean prose paragraphs from a public BBC News / Sport article URL."""
    if not url or not url.startswith("http"):
        return []
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw_html = resp.read().decode("utf-8", errors="ignore")
    except (urllib.error.URLError, TimeoutError, ValueError):
        return []
    return extract_bbc_paragraphs(raw_html)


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
        articles.append(
            WireArticle(
                title=to_ceefax_ascii(title),
                headline_35=compress_headline_35(title, 35),
                short_index_35=shorten_index_title(title, 35),
                category=category,
                paragraphs=split_wire_paragraphs(desc, extra_sentences=body_paras),
                url=link,
                headline=full_headline(title),
            )
        )
    return articles
