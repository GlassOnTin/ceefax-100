"""BBC News, World, Politics, Sci-Tech, Regional UK, and Newsflash P150 builder."""

from __future__ import annotations

import re
from typing import Any, Sequence

from generator.sub_editor import (
    WireArticle,
    call_gemini_json,
    compress_headline_35,
    fetch_bbc_rss_articles,
    full_headline,
    shorten_index_title,
    to_ceefax_ascii,
)
from generator.tti_builder import (
    COLS,
    Ctrl,
    FastextLinks,
    PageSpec,
    SubpageSpec,
    build_tti,
    esc,
    format_banner_row,
    format_coloured_text_row,
    format_fastext_ol24,
    format_header_ol0,
    pad_ol_payload,
    wrap_ceefax_text,
)

BBC_UK_RSS = "https://feeds.bbci.co.uk/news/uk/rss.xml"
BBC_TOP_RSS = "https://feeds.bbci.co.uk/news/rss.xml"
BBC_WORLD_RSS = "https://feeds.bbci.co.uk/news/world/rss.xml"
BBC_POLITICS_RSS = "https://feeds.bbci.co.uk/news/politics/rss.xml"
BBC_TECH_RSS = "https://feeds.bbci.co.uk/news/technology/rss.xml"
BBC_SCI_RSS = "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml"

BBC_REGIONS_RSS: list[tuple[str, str]] = [
    ("SCOTLAND", "https://feeds.bbci.co.uk/news/scotland/rss.xml"),
    ("WALES", "https://feeds.bbci.co.uk/news/wales/rss.xml"),
    ("N. IRELAND", "https://feeds.bbci.co.uk/news/northern_ireland/rss.xml"),
    ("ENGLAND", "https://feeds.bbci.co.uk/news/england/rss.xml"),
]

FALLBACK_STORIES: list[WireArticle] = [
    WireArticle(
        title="Winter gales sweep northern Britain",
        headline_35="WINTER GALES SWEEP NORTHERN BRITAIN",
        short_index_35="Winter gales sweep northern Britain",
        category="HOME NEWS",
        paragraphs=[
            "Forecasters have issued yellow wind warnings across northern Scotland and exposed coastal routes.",
            "Ferry operators said several Hebridean crossings face delays until swells ease tomorrow morning.",
            "Network Rail speed restrictions remain in place on Highland lines overnight.",
        ],
    ),
    WireArticle(
        title="Rail timetable adds extra weekday services",
        headline_35="RAIL TIMETABLE ADDS EXTRA SERVICES",
        short_index_35="Rail timetable adds extra services",
        category="TRANSPORT",
        paragraphs=[
            "Intercity operators will introduce twelve additional weekday services under the winter timetable.",
            "Passenger groups welcomed extra seating capacity on East Coast and CrossCountry corridors.",
            "Ministers said punctuality targets will be reviewed again in the spring.",
        ],
    ),
    WireArticle(
        title="Commons debates regional grid upgrade plan",
        headline_35="COMMONS DEBATES REGIONAL GRID PLAN",
        short_index_35="Commons debates regional grid plan",
        category="POLITICS",
        paragraphs=[
            "MPs are examining proposals to fast-track high-voltage grid upgrades linking offshore wind farms.",
            "Supporters say modernised transmission lines will cut constraint payments across Britain.",
            "Rural councils urged ministers to place new cables underground in scenic valleys.",
        ],
    ),
    WireArticle(
        title="Bank holds steady on UK credit outlook",
        headline_35="BANK HOLDS STEADY ON CREDIT OUTLOOK",
        short_index_35="Bank holds steady on credit outlook",
        category="ECONOMY",
        paragraphs=[
            "High-street lenders reported steady mortgage approvals ahead of the final Monetary Policy meeting.",
            "Analysts expect policymakers to weigh services inflation against softer manufacturing output.",
            "Sterling traded little changed against the dollar and euro in London.",
        ],
    ),
    WireArticle(
        title="NHS mobile clinics expand town screening",
        headline_35="NHS MOBILE CLINICS EXPAND SCREENING",
        short_index_35="NHS mobile clinics expand screening",
        category="HEALTH",
        paragraphs=[
            "Mobile diagnostic vans will visit forty additional market towns across England and Wales this winter.",
            "Health officials said earlier community checks have shortened hospital outpatient waits.",
            "Appointments will be offered directly through local GP practices.",
        ],
    ),
    WireArticle(
        title="North Sea port secures wind turbine work",
        headline_35="NORTH SEA PORT SECURES TURBINE WORK",
        short_index_35="North Sea port secures turbine work",
        category="INDUSTRY",
        paragraphs=[
            "Engineering yards on the Humber and Cromarty Firth have won contracts to assemble turbine towers.",
            "Project managers estimate up to 450 skilled fabrication roles over three years.",
            "First quayside deliveries are scheduled for next autumn.",
        ],
    ),
    WireArticle(
        title="Universities launch open chip lab scheme",
        headline_35="UNIVERSITIES LAUNCH CHIP LAB SCHEME",
        short_index_35="Universities launch chip lab scheme",
        category="SCI-TECH",
        paragraphs=[
            "Six British universities will share cleanroom equipment under a semiconductor training partnership.",
            "Undergraduate engineers will design and test open-source RISC and 8-bit educational cores.",
            "Industry sponsors pledged bursaries for laboratory placements.",
        ],
    ),
    WireArticle(
        title="European ministers meet on customs rules",
        headline_35="EUROPEAN MINISTERS MEET ON TRADE",
        short_index_35="European ministers meet on trade",
        category="WORLD",
        paragraphs=[
            "Trade representatives gathered in Brussels to review customs simplification for perishable goods.",
            "Exporters said streamlined veterinary checks would reduce port turnaround times.",
            "Further technical talks are scheduled next month.",
        ],
    ),
    WireArticle(
        title="Rare winter geese arrive on Solway Firth",
        headline_35="RARE WINTER GEESE ARRIVE ON SOLWAY",
        short_index_35="Rare winter geese arrive on Solway",
        category="HOME NEWS",
        paragraphs=[
            "Wardens on the Solway Firth have recorded more than 38,000 barnacle geese after Arctic tailwinds.",
            "Reserve hides opened early as birdwatchers travelled across Dumfries and Cumbria.",
            "Counts remain in line with the five-year winter average.",
        ],
    ),
    WireArticle(
        title="Coastal flood defences completed in Kent",
        headline_35="COASTAL DEFENCES COMPLETED IN KENT",
        short_index_35="Coastal defences completed in Kent",
        category="HOME NEWS",
        paragraphs=[
            "Engineers have finished reinforcing four miles of shingle sea wall along the Kent coastline.",
            "Environment Agency teams placed granite rock armour ahead of the January spring tides.",
            "Around 1,800 coastal homes gain improved storm-surge protection.",
        ],
    ),
    WireArticle(
        title="Scottish sleeper carriages finish refit",
        headline_35="SLEEPER CARRIAGES FINISH REFIT",
        short_index_35="Sleeper carriages finish refit",
        category="TRANSPORT",
        paragraphs=[
            "Overnight rail carriages linking London Euston with Inverness and Fort William completed winter checks.",
            "Depot engineers upgraded wheel-slide protection and cabin heating controls.",
            "Bookings for late-December Highland services are near capacity.",
        ],
    ),
]


def _news_masthead(kind: str = "HOME") -> dict[int, str]:
    # Authentic BBC [B][B][C] 3-box mosaic logo + section banner
    if kind == "SCI-TECH":
        return {
            1: (
                f"{esc(Ctrl.MOSAIC_WHITE)}j#3kj#3kj#3k"
                f"{esc(Ctrl.MOSAIC_BLUE)}{esc(Ctrl.NEW_BACKGROUND)}{esc(Ctrl.MOSAIC_YELLOW)}"
                " |,h<$|h<$|0|h<$|,      "
            ),
            2: (
                f"{esc(Ctrl.MOSAIC_WHITE)}j $kj $kj 'k"
                f"{esc(Ctrl.MOSAIC_BLUE)}{esc(Ctrl.NEW_BACKGROUND)}{esc(Ctrl.MOSAIC_YELLOW)}"
                " s\x7fju0\x7fjw1\x7f)\x7fju0\x7fs      "
            ),
            3: (
                f'{esc(Ctrl.MOSAIC_WHITE)}"###"###"###'
                f"{esc(Ctrl.MOSAIC_BLUE)}///,,-,.,-,.,/,-,.,,//////"
            ),
        }
    return {
        1: (
            f"{esc(Ctrl.MOSAIC_WHITE)}j#3kj#3kj#3k"
            f"{esc(Ctrl.MOSAIC_BLUE)}{esc(Ctrl.NEW_BACKGROUND)}{esc(Ctrl.MOSAIC_YELLOW)}"
            "    h4h4|,|h<<|h<$      "
        ),
        2: (
            f"{esc(Ctrl.MOSAIC_WHITE)}j $kj $kj 'k"
            f"{esc(Ctrl.MOSAIC_BLUE)}{esc(Ctrl.NEW_BACKGROUND)}{esc(Ctrl.MOSAIC_YELLOW)}"
            "    j7k5\x7fp\x7fj55\x7fjw1      "
        ),
        3: (
            f'{esc(Ctrl.MOSAIC_WHITE)}"###"###"###'
            f"{esc(Ctrl.MOSAIC_BLUE)}//////-.-.,,,-..,-,.//////"
        ),
    }


def _pad_articles(items: list[WireArticle], target_len: int, category: str) -> list[WireArticle]:
    out = list(items[:target_len])
    i = 0
    while len(out) < target_len:
        fb = FALLBACK_STORIES[i % len(FALLBACK_STORIES)]
        out.append(
            WireArticle(
                title=fb.title,
                headline_35=fb.headline_35,
                short_index_35=fb.short_index_35,
                category=category,
                paragraphs=list(fb.paragraphs),
            )
        )
        i += 1
    return out


def apply_lead_story_rewrites(
    stories: list[WireArticle],
    rewrites: dict[str, Any] | None,
    *,
    count: int = 6,
) -> list[WireArticle]:
    """Replace the first `count` stories with sub-edited copy from a structured reply.

    Every paragraph of the rewrite is kept: the story layout, not the sub-editor,
    decides how much fits on screen. Stories with no usable paragraphs are left as
    fetched.
    """
    out = list(stories)
    if not (rewrites and isinstance(rewrites.get("stories"), list)):
        return out
    for idx, item in enumerate(rewrites["stories"][:count]):
        if idx >= len(out) or not isinstance(item, dict):
            continue
        paras = [
            to_ceefax_ascii(str(p)) for p in item.get("paragraphs", []) if str(p).strip()
        ]
        if not paras:
            continue
        out[idx] = WireArticle(
            title=out[idx].title,
            headline_35=compress_headline_35(item.get("headline_35", out[idx].headline_35), 35),
            headline=full_headline(
                item.get("headline") or item.get("headline_35") or out[idx].story_headline()
            ),
            short_index_35=shorten_index_title(
                item.get("short_index_35", out[idx].short_index_35), 35
            ),
            category=out[idx].category,
            paragraphs=paras,
            url=out[idx].url,
        )
    return out


def fetch_news_bundle(
    *,
    offline: bool = False,
    use_llm: bool = True,
) -> dict[str, list[WireArticle]]:
    """Fetch UK/Top (11), World (3), Politics (2), Sci-Tech (4), and 4 UK Regions."""
    if offline:
        return {
            "uk": _pad_articles([], 11, "HOME NEWS"),
            "world": _pad_articles(FALLBACK_STORIES[7:9], 3, "WORLD NEWS"),
            "politics": _pad_articles(FALLBACK_STORIES[2:4], 2, "POLITICS"),
            "scitech": _pad_articles(FALLBACK_STORIES[5:8], 4, "SCI-TECH"),
            "regions": _pad_articles(FALLBACK_STORIES[:4], 4, "REGIONAL"),
        }

    uk = _pad_articles(
        fetch_bbc_rss_articles([BBC_UK_RSS, BBC_TOP_RSS], "HOME NEWS", limit=11),
        11,
        "HOME NEWS",
    )
    world = _pad_articles(
        fetch_bbc_rss_articles([BBC_WORLD_RSS], "WORLD NEWS", limit=3),
        3,
        "WORLD NEWS",
    )
    politics = _pad_articles(
        fetch_bbc_rss_articles([BBC_POLITICS_RSS], "POLITICS", limit=2),
        2,
        "POLITICS",
    )
    scitech = _pad_articles(
        fetch_bbc_rss_articles([BBC_TECH_RSS, BBC_SCI_RSS], "SCI-TECH", limit=4),
        4,
        "SCI-TECH",
    )

    regions: list[WireArticle] = []
    for reg_name, reg_url in BBC_REGIONS_RSS:
        reg_items = fetch_bbc_rss_articles([reg_url], reg_name, limit=3, fetch_bodies=False)
        if reg_items:
            # Combine top 3 regional headlines into a regional digest subpage
            combined_paras = [
                f"{it.short_index_35}: {it.paragraphs[0]}" for it in reg_items[:3]
            ]
            regions.append(
                WireArticle(
                    title=reg_items[0].title,
                    headline_35=reg_items[0].headline_35,
                    short_index_35=reg_items[0].short_index_35,
                    category=reg_name,
                    paragraphs=combined_paras,
                )
            )
        else:
            fb = FALLBACK_STORIES[len(regions) % len(FALLBACK_STORIES)]
            regions.append(
                WireArticle(
                    title=fb.title,
                    headline_35=fb.headline_35,
                    short_index_35=fb.short_index_35,
                    category=reg_name,
                    paragraphs=list(fb.paragraphs),
                )
            )

    if use_llm:
        schema = {
            "type": "OBJECT",
            "properties": {
                "stories": {
                    "type": "ARRAY",
                    "items": {
                        "type": "OBJECT",
                        "properties": {
                            "headline": {"type": "STRING"},
                            "headline_35": {"type": "STRING"},
                            "short_index_35": {"type": "STRING"},
                            "paragraphs": {"type": "ARRAY", "items": {"type": "STRING"}},
                        },
                        "required": ["headline", "headline_35", "short_index_35", "paragraphs"],
                    },
                }
            },
            "required": ["stories"],
        }
        prompt = (
            "Sub-edit these 6 lead UK BBC stories for one Ceefax screen each. For "
            "every story give an ALL-CAPS headline of at most 110 characters that "
            "states the full story, a 35-character index line, and 5-7 short "
            "paragraphs (35-200 characters each) that summarise the whole story:\n"
            + "\n".join(
                f"{i + 1}. {s.title} -- {' '.join(s.paragraphs)}"
                for i, s in enumerate(uk[:6])
            )
        )
        uk = apply_lead_story_rewrites(uk, call_gemini_json(prompt, schema))

    return {
        "uk": uk,
        "world": world,
        "politics": politics,
        "scitech": scitech,
        "regions": regions,
    }


def _leading_sentences(para: str, rows_left: int) -> list[str]:
    """Wrap the leading whole sentences of `para` that fit in `rows_left` rows."""
    if rows_left < 1:
        return []
    fitted: list[str] = []
    for sentence in (s for s in re.split(r"(?<=[.!?])\s+", para.strip()) if s):
        if len(wrap_ceefax_text(" ".join(fitted + [sentence]), width=COLS - 1)) > rows_left:
            break
        fitted.append(sentence)
    return wrap_ceefax_text(" ".join(fitted), width=COLS - 1) if fitted else []


STORY_FIRST_ROW = 4  # first row under the BBC blocks masthead
STORY_LAST_ROW = 21  # rows 22-23 carry the footer banners, row 24 Fastext


def _pack_story_rows_slice(
    headline: str,
    paragraphs: Sequence[str],
    *,
    first_row: int = STORY_FIRST_ROW,
    last_row: int = STORY_LAST_ROW,
    max_headline_rows: int = 3,
) -> tuple[dict[int, str], list[str]]:
    """Pack `headline` and leading `paragraphs` onto one screen; return (rows, unprinted_paragraphs)."""
    rows: dict[int, str] = {}
    r = first_row
    for line in wrap_ceefax_text(headline, width=COLS - 1)[:max_headline_rows]:
        rows[r] = format_coloured_text_row(Ctrl.ALPHA_YELLOW, line)
        r += 1

    colour = Ctrl.ALPHA_WHITE
    cut_tried = False
    remaining: list[str] = []
    for idx, para in enumerate(paragraphs):
        lines = wrap_ceefax_text(para, width=COLS - 1)
        if not lines:
            continue
        gap = 0 if colour is Ctrl.ALPHA_WHITE else 1  # blank row after the lead
        if r + gap + len(lines) - 1 > last_row:
            if not cut_tried:
                # The first paragraph that will not fit is cut after its leading
                # whole sentences, which ends the story in reading order.
                cut_tried = True
                rows_left = last_row - r - gap + 1
                tail = _leading_sentences(para, rows_left)
                if tail:
                    if gap:
                        rows[r] = " " * COLS
                        r += 1
                    for line in tail:
                        rows[r] = format_coloured_text_row(colour, line)
                        r += 1
                    # Compute remaining sentences from the partially printed paragraph
                    sents = [s for s in re.split(r"(?<=[.!?])\s+", para.strip()) if s]
                    fitted_sents: list[str] = []
                    for sent in sents:
                        if len(wrap_ceefax_text(" ".join(fitted_sents + [sent]), width=COLS - 1)) > rows_left:
                            break
                        fitted_sents.append(sent)
                    leftover_text = " ".join(sents[len(fitted_sents):]).strip()
                    if leftover_text:
                        remaining.append(leftover_text)
                    remaining.extend(p for p in paragraphs[idx + 1 :] if p.strip())
                    break
            remaining.append(para)
            continue
        if gap:
            rows[r] = " " * COLS
            r += 1
        for line in lines:
            rows[r] = format_coloured_text_row(colour, line)
            r += 1
        colour = Ctrl.ALPHA_CYAN
        if r > last_row:
            remaining.extend(p for p in paragraphs[idx + 1 :] if p.strip())
            break
    return rows, remaining


def build_story_rows(
    headline: str,
    paragraphs: Sequence[str],
    *,
    first_row: int = STORY_FIRST_ROW,
    last_row: int = STORY_LAST_ROW,
    max_headline_rows: int = 3,
) -> dict[int, str]:
    """Lay out a story page with a single-height Yellow headline (max 3 rows of
    39 columns) and whole paragraphs packed in reading order down to `last_row`.

    Double height stays on the index pages; this is the story-page layout used
    by NMS Ceefax (makenews `newsformat.php`). The first paragraph prints White,
    the rest Cyan, with one blank row between paragraphs. The first paragraph
    that will not fit whole is cut at a sentence boundary; when not even its
    first sentence fits, later paragraphs that fit whole fill the rows that
    remain.
    """
    rows, _ = _pack_story_rows_slice(
        headline,
        paragraphs,
        first_row=first_row,
        last_row=last_row,
        max_headline_rows=max_headline_rows,
    )
    return rows


def build_paginated_story_rows(
    headline: str,
    paragraphs: Sequence[str],
    *,
    max_subpages: int = 3,
) -> list[dict[int, str]]:
    """Lay out a long story across 1..`max_subpages` screens without cutting early."""
    pages_rows: list[dict[int, str]] = []
    first_rows, rem = _pack_story_rows_slice(headline, paragraphs)
    pages_rows.append(first_rows)
    short_hl = compress_headline_35(headline, 31)
    while rem and len(pages_rows) < max_subpages:
        cont_hl = f"CONT: {short_hl}"
        cont_rows, next_rem = _pack_story_rows_slice(
            cont_hl,
            rem,
            max_headline_rows=1,
        )
        if not cont_rows or len(cont_rows) <= 1:
            break
        pages_rows.append(cont_rows)
        if len(next_rem) >= len(rem) and next_rem == rem:
            break
        rem = next_rem
    return pages_rows


def build_multi_story_page(
    page_dec: int,
    story: WireArticle,
    next_dec: int,
    *,
    mast_kind: str = "HOME",
    max_subpages: int = 3,
    extra_fallback_paras: Sequence[str] = (),
) -> str:
    """Build a multi-subpage In-Depth story page (`1/N..N/N`)."""
    p_hex = int(str(page_dec), 16)
    next_hex = int(str(next_dec), 16)
    mast = _news_masthead(mast_kind)
    paras = list(story.paragraphs)
    # Guarantee a rich multi-subpage reading experience if offline/short feed has < 2 screens
    page_slices = build_paginated_story_rows(
        story.story_headline(), paras, max_subpages=max_subpages
    )
    if len(page_slices) < 2 and extra_fallback_paras:
        paras = paras + list(extra_fallback_paras)
        page_slices = build_paginated_story_rows(
            story.story_headline(), paras, max_subpages=max_subpages
        )

    total = len(page_slices)
    subs: list[SubpageSpec] = []
    for s_idx, body_rows in enumerate(page_slices, start=1):
        rows: dict[int, str] = {
            0: format_header_ol0(p_hex),
            **mast,
            **body_rows,
            22: format_banner_row(
                Ctrl.ALPHA_BLUE,
                Ctrl.ALPHA_YELLOW,
                f"{story.category[:14]:<14s} ({s_idx}/{total}) NEXT {next_dec}",
            ),
            23: format_banner_row(
                Ctrl.ALPHA_BLUE,
                Ctrl.ALPHA_WHITE,
                "IN DEPTH 141/142  HEADLINES 101  100",
            ),
            24: format_fastext_ol24("Next", "Headlines", "Summary", "Main Index"),
        }
        subs.append(
            SubpageSpec(
                rows=rows,
                fastext=FastextLinks(next_hex, 0x101, 0x103, 0x100, 0x8FF, 0x100),
                cycle_seconds=18,
            )
        )
    return build_tti(
        PageSpec(
            page_number=p_hex,
            description=f"{story.category} In Depth - {page_dec}",
            source_path=f"P{page_dec}.tti",
            subpages=subs,
        )
    )


def build_story_page(
    page_dec: int,
    story: WireArticle,
    next_dec: int,
    *,
    mast_kind: str = "HOME",
) -> str:
    p_hex = int(str(page_dec), 16)
    next_hex = int(str(next_dec), 16)
    mast = _news_masthead(mast_kind)

    rows: dict[int, str] = {
        0: format_header_ol0(p_hex),
        **mast,
        **build_story_rows(story.story_headline(), story.paragraphs),
    }

    rows[22] = format_banner_row(
        Ctrl.ALPHA_BLUE,
        Ctrl.ALPHA_YELLOW,
        f"{story.category[:18]:<18s} NEXT STORY {next_dec}",
    )
    rows[23] = format_banner_row(
        Ctrl.ALPHA_BLUE,
        Ctrl.ALPHA_WHITE,
        "HEADLINES 101  INDEX 102  MAIN 100",
    )
    rows[24] = format_fastext_ol24("Next", "Headlines", "Summary", "Main Index")

    return build_tti(
        PageSpec(
            page_number=p_hex,
            description=f"{story.category} - {page_dec}",
            source_path=f"P{page_dec}.tti",
            subpages=[
                SubpageSpec(
                    rows=rows,
                    fastext=FastextLinks(next_hex, 0x101, 0x103, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )


def build_news_pages(bundle: dict[str, list[WireArticle]]) -> dict[str, str]:
    """Generate P101..P119, P150 (Newsflash), P154 (Sci-Tech), and P160 (Regions)."""
    uk = bundle["uk"]
    world = bundle["world"]
    politics = bundle["politics"]
    scitech = bundle["scitech"]
    regions = bundle["regions"]

    mast = _news_masthead("HOME")
    divider = f"{esc(Ctrl.MOSAIC_BLUE)}{esc(Ctrl.SEPARATED_MOSAICS)}" + ("," * 38)
    out: dict[str, str] = {}

    # --- P101 Main Headlines ---
    lead = uk[0]
    p101_rows: dict[int, str] = {
        0: format_header_ol0(0x101),
        **mast,
        4: pad_ol_payload(
            f"{esc(Ctrl.DOUBLE_HEIGHT)}{lead.headline_35:<35s}{esc(Ctrl.ALPHA_YELLOW)}104"
        ),
        5: " " * 40,
        6: divider,
    }
    row_c = 7
    for idx, st in enumerate(uk[1:11], start=105):
        if row_c >= 20:
            break
        col = Ctrl.ALPHA_WHITE if idx < 110 else Ctrl.ALPHA_CYAN
        p101_rows[row_c] = pad_ol_payload(
            f"{esc(col)}{st.short_index_35:<35s}{esc(Ctrl.ALPHA_YELLOW)}{idx:3d}"
        )
        row_c += 1
        if idx in (107, 110) and row_c < 20:
            p101_rows[row_c] = " " * 40
            row_c += 1

    p101_rows[20] = pad_ol_payload(
        f"{esc(Ctrl.ALPHA_YELLOW)}{'WORLD NEWS':<14s}{esc(Ctrl.ALPHA_WHITE)}115"
        f"{esc(Ctrl.ALPHA_YELLOW)}{'POLITICS':<16s}{esc(Ctrl.ALPHA_WHITE)}118"
    )
    p101_rows[21] = pad_ol_payload(
        f"{esc(Ctrl.ALPHA_YELLOW)}{'SCI-TECH':<14s}{esc(Ctrl.ALPHA_WHITE)}154"
        f"{esc(Ctrl.ALPHA_YELLOW)}{'UK REGIONS':<16s}{esc(Ctrl.ALPHA_WHITE)}160"
    )
    p101_rows[22] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "DEPTH 141  WORLD 142  FLASH 150  103"
    )
    p101_rows[23] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "From the BBC News wire  Main Menu 100"
    )
    p101_rows[24] = format_fastext_ol24("Top News", "Index 102", "Summary", "Main Index")

    out["P101.tti"] = build_tti(
        PageSpec(
            page_number=0x101,
            description="News Headlines",
            source_path="P101.tti",
            subpages=[
                SubpageSpec(
                    rows=p101_rows,
                    fastext=FastextLinks(0x104, 0x102, 0x103, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )

    # --- P102 UK/World News Index (2-subpage carousel like NMS newsindex2) ---
    all_indexed: list[tuple[WireArticle, int]] = (
        [(s, 104 + i) for i, s in enumerate(uk[:11])]
        + [(s, 115 + i) for i, s in enumerate(world[:3])]
        + [(s, 118 + i) for i, s in enumerate(politics[:2])]
    )
    p102_subs: list[SubpageSpec] = []
    for sub_i in range(2):
        chunk = all_indexed[sub_i * 8 : (sub_i + 1) * 8]
        r_map: dict[int, str] = {
            0: format_header_ol0(0x102),
            **mast,
            4: format_coloured_text_row(
                Ctrl.ALPHA_YELLOW, f"UK & WORLD NEWS INDEX              {sub_i + 1}/2"
            ),
            5: divider,
        }
        rr = 6
        for item_i, (st, p_num) in enumerate(chunk):
            if rr >= 21:
                break
            col = Ctrl.ALPHA_CYAN if item_i == 0 else Ctrl.ALPHA_WHITE
            wrapped = wrap_ceefax_text(st.title, width=34)[:2]
            for li, line_txt in enumerate(wrapped):
                if rr >= 21:
                    break
                if li == len(wrapped) - 1:
                    r_map[rr] = pad_ol_payload(
                        f"{esc(col)}{line_txt:<35s}{esc(Ctrl.ALPHA_YELLOW)}{p_num:3d}"
                    )
                else:
                    r_map[rr] = format_coloured_text_row(col, line_txt)
                rr += 1
            if rr < 21 and item_i in (1, 4):
                r_map[rr] = " " * 40
                rr += 1

        r_map[22] = format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "SUMMARY 103   FLASH 150   REGIONS 160"
        )
        r_map[23] = format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "SCI-TECH 154  FINANCE 200  SPORT 300"
        )
        r_map[24] = format_fastext_ol24("Summary", "1st Story", "Regions", "Main Index")
        p102_subs.append(
            SubpageSpec(
                rows=r_map,
                fastext=FastextLinks(0x103, 0x104, 0x160, 0x100, 0x8FF, 0x100),
                cycle_seconds=15,
            )
        )
    out["P102.tti"] = build_tti(
        PageSpec(
            page_number=0x102,
            description="UK and World News Index",
            source_path="P102.tti",
            subpages=p102_subs,
        )
    )

    # --- P103 News Summary Digest ---
    p103_rows: dict[int, str] = {
        0: format_header_ol0(0x103),
        **mast,
        4: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "NEWS IN BRIEF   FIVE-MINUTE SUMMARY"),
        5: divider,
    }
    rr = 6
    for idx, st in enumerate(uk[:5]):
        if rr >= 21:
            break
        first_sent = wrap_ceefax_text(st.paragraphs[0], width=38)[:2]
        col = Ctrl.ALPHA_WHITE if idx % 2 == 0 else Ctrl.ALPHA_CYAN
        for wline in first_sent:
            if rr >= 21:
                break
            p103_rows[rr] = format_coloured_text_row(col, wline)
            rr += 1
        if rr < 21:
            p103_rows[rr] = " " * 40
            rr += 1
    p103_rows[22] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "FULL STORIES ON PAGES 104 TO 119"
    )
    p103_rows[23] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "HEADLINES 101   INDEX 102   MAIN 100"
    )
    p103_rows[24] = format_fastext_ol24("1st Page", "Headlines", "World", "Main Index")
    out["P103.tti"] = build_tti(
        PageSpec(
            page_number=0x103,
            description="News Summary Digest",
            source_path="P103.tti",
            subpages=[
                SubpageSpec(
                    rows=p103_rows,
                    fastext=FastextLinks(0x104, 0x101, 0x115, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )

    # --- P104..P114 UK/Home Stories (11 pages) ---
    for i, st in enumerate(uk[:11]):
        p_dec = 104 + i
        nxt = 104 + ((i + 1) % 11)
        out[f"P{p_dec}.tti"] = build_story_page(p_dec, st, nxt)

    # --- P115..P117 World Stories (3 pages) ---
    for i, st in enumerate(world[:3]):
        p_dec = 115 + i
        nxt = 115 + ((i + 1) % 3)
        out[f"P{p_dec}.tti"] = build_story_page(p_dec, st, nxt)

    # --- P118..P119 Politics Stories (2 pages) ---
    for i, st in enumerate(politics[:2]):
        p_dec = 118 + i
        nxt = 118 + ((i + 1) % 2)
        out[f"P{p_dec}.tti"] = build_story_page(p_dec, st, nxt)

    # --- P141 Home News In Depth & P142 World News In Depth (multi-subpage reports) ---
    uk_depth = max(uk, key=lambda s: sum(len(p) for p in s.paragraphs))
    uk_depth_extra = [
        f"RELATED WIRE ({st.category}): {st.title}. {st.paragraphs[0]}"
        for st in uk[1:4]
        if st is not uk_depth and st.paragraphs
    ]
    out["P141.tti"] = build_multi_story_page(
        141,
        WireArticle(
            title=uk_depth.title,
            headline_35=uk_depth.headline_35,
            headline=uk_depth.headline,
            short_index_35=uk_depth.short_index_35,
            category="HOME IN DEPTH",
            paragraphs=uk_depth.paragraphs,
        ),
        142,
        mast_kind="HOME",
        max_subpages=3,
        extra_fallback_paras=uk_depth_extra,
    )

    world_pool = [s for s in world if s.title != uk_depth.title] or list(world)
    wrld_depth = max(world_pool, key=lambda s: sum(len(p) for p in s.paragraphs))
    wrld_depth_extra = [
        f"FOREIGN DESK: {st.title}. {st.paragraphs[0]}"
        for st in (world_pool + list(politics))
        if st is not wrld_depth and st.title != uk_depth.title and st.paragraphs
    ][:3]
    out["P142.tti"] = build_multi_story_page(
        142,
        WireArticle(
            title=wrld_depth.title,
            headline_35=wrld_depth.headline_35,
            headline=wrld_depth.headline,
            short_index_35=wrld_depth.short_index_35,
            category="WORLD DEPTH",
            paragraphs=wrld_depth.paragraphs,
        ),
        104,
        mast_kind="WORLD",
        max_subpages=3,
        extra_fallback_paras=wrld_depth_extra,
    )

    # --- P150 Boxed Newsflash (PS,8010 C5 Newsflash + START_BOX 0x0B / END_BOX 0x0A) ---
    flash_lines = wrap_ceefax_text(f"{lead.headline_35}: {lead.paragraphs[0]}", width=32)[:3]
    p150_rows: dict[int, str] = {0: format_header_ol0(0x150)}
    p150_rows[18] = pad_ol_payload(
        f"  {esc(Ctrl.START_BOX)}{esc(Ctrl.START_BOX)}{esc(Ctrl.ALPHA_RED)}"
        f"{esc(Ctrl.NEW_BACKGROUND)}{esc(Ctrl.ALPHA_WHITE)} BBC CEEFAX NEWSFLASH 150      "
        f"{esc(Ctrl.BLACK_BACKGROUND)}{esc(Ctrl.END_BOX)}"
    )
    for idx in range(3):
        txt = (flash_lines[idx] if idx < len(flash_lines) else "").ljust(32)
        p150_rows[19 + idx] = pad_ol_payload(
            f"  {esc(Ctrl.START_BOX)}{esc(Ctrl.START_BOX)}{esc(Ctrl.ALPHA_YELLOW)}{txt}"
            f"{esc(Ctrl.END_BOX)}"
        )
    p150_rows[24] = format_fastext_ol24("Top News", "Headlines", "Summary", "Main Index")
    out["P150.tti"] = build_tti(
        PageSpec(
            page_number=0x150,
            description="In-Vision Boxed Newsflash",
            source_path="P150.tti",
            subpages=[
                SubpageSpec(
                    rows=p150_rows,
                    fastext=FastextLinks(0x104, 0x101, 0x103, 0x100, 0x8FF, 0x100),
                    page_status=0x8010,  # Transmit + C5 Newsflash box flag
                )
            ],
        )
    )

    # --- P154 Sci-Tech (2-subpage carousel) ---
    sci_mast = _news_masthead("SCI-TECH")
    sci_subs: list[SubpageSpec] = []
    for s_idx, st in enumerate(scitech[:2], start=1):
        s_rows: dict[int, str] = {
            0: format_header_ol0(0x154),
            **sci_mast,
            **build_story_rows(st.story_headline(), st.paragraphs),
        }
        s_rows[22] = format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, f"SCI-TECH DIGEST {s_idx}/2   8085 LAB ON 888"
        )
        s_rows[23] = format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "HEADLINES 101  FINANCE 200  MAIN 100"
        )
        s_rows[24] = format_fastext_ol24("8085 Lab", "Headlines", "Finance", "Main Index")
        sci_subs.append(
            SubpageSpec(
                rows=s_rows,
                fastext=FastextLinks(0x888, 0x101, 0x200, 0x100, 0x8FF, 0x100),
            )
        )
    out["P154.tti"] = build_tti(
        PageSpec(
            page_number=0x154,
            description="Science and Technology Digest",
            source_path="P154.tti",
            subpages=sci_subs,
        )
    )

    # --- P160 UK Nations & Regions (4-subpage carousel: Scotland, Wales, NI, England) ---
    reg_subs: list[SubpageSpec] = []
    for s_idx, st in enumerate(regions[:4], start=1):
        r_rows: dict[int, str] = {
            0: format_header_ol0(0x160),
            **mast,
            4: pad_ol_payload(
                f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}"
                f"{st.category} NEWS"
            ),
            5: " " * 40,
            6: divider,
        }
        rr = 7
        for p_i, para in enumerate(st.paragraphs[:3]):
            fg = Ctrl.ALPHA_WHITE if p_i == 0 else Ctrl.ALPHA_CYAN
            for wline in wrap_ceefax_text(para, width=38)[:4]:
                if rr >= 20:
                    break
                r_rows[rr] = format_coloured_text_row(fg, wline)
                rr += 1
            if rr < 20:
                r_rows[rr] = " " * 40
                rr += 1
        r_rows[21] = pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}UK NATIONS & REGIONS{'':15s}{esc(Ctrl.ALPHA_WHITE)}{s_idx}/4"
        )
        r_rows[22] = format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "SCOTLAND 1  WALES 2  N.IRE 3  ENG 4"
        )
        r_rows[23] = format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "WEATHER MAP 401   MAIN HEADLINES 101"
        )
        r_rows[24] = format_fastext_ol24("News 101", "Weather", "Sport", "Main Index")
        reg_subs.append(
            SubpageSpec(
                rows=r_rows,
                fastext=FastextLinks(0x101, 0x401, 0x302, 0x100, 0x8FF, 0x100),
            )
        )
    out["P160.tti"] = build_tti(
        PageSpec(
            page_number=0x160,
            description="UK Regional News Carousel",
            source_path="P160.tti",
            subpages=reg_subs,
        )
    )

    return out
