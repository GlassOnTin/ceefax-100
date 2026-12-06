"""BBC News RSS fetcher + Ceefax 101-110 story & index page builder."""

from __future__ import annotations

from dataclasses import dataclass
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

from generator.sub_editor import (
    call_gemini_json,
    compress_headline_35,
    split_wire_paragraphs,
    to_ceefax_ascii,
)
from generator.tti_builder import (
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


@dataclass
class NewsStory:
    headline_35: str
    short_index_35: str
    category: str
    paragraphs: list[str]


FALLBACK_STORIES: list[NewsStory] = [
    NewsStory(
        headline_35="WINTER GALES SWEEP NORTHERN BRITAIN",
        short_index_35="Winter gales sweep northern Britain",
        category="HOME NEWS",
        paragraphs=[
            "Forecasters have issued yellow wind warnings across northern Scotland and exposed coastal routes.",
            "Ferry operators said several Hebridean crossings face delays until swells ease tomorrow morning.",
            "Network Rail speed restrictions remain in place on Highland lines overnight.",
        ],
    ),
    NewsStory(
        headline_35="RAIL TIMETABLE ADDS EXTRA SERVICES",
        short_index_35="Rail timetable adds extra services",
        category="TRANSPORT",
        paragraphs=[
            "Intercity operators will introduce twelve additional weekday services under the winter timetable.",
            "Passenger groups welcomed extra seating capacity on East Coast and CrossCountry corridors.",
            "Ministers said punctuality targets will be reviewed again in the spring.",
        ],
    ),
    NewsStory(
        headline_35="COMMONS DEBATES REGIONAL GRID PLAN",
        short_index_35="Commons debates regional grid plan",
        category="POLITICS",
        paragraphs=[
            "MPs are examining proposals to fast-track high-voltage grid upgrades linking offshore wind farms.",
            "Supporters say modernised transmission lines will cut constraint payments across Britain.",
            "Rural councils urged ministers to place new cables underground in scenic valleys.",
        ],
    ),
    NewsStory(
        headline_35="BANK HOLDS STEADY ON CREDIT OUTLOOK",
        short_index_35="Bank holds steady on credit outlook",
        category="ECONOMY",
        paragraphs=[
            "High-street lenders reported steady mortgage approvals ahead of the final Monetary Policy meeting.",
            "Analysts expect policymakers to weigh services inflation against softer manufacturing output.",
            "Sterling traded little changed against the dollar and euro in London.",
        ],
    ),
    NewsStory(
        headline_35="NHS MOBILE CLINICS EXPAND SCREENING",
        short_index_35="NHS mobile clinics expand screening",
        category="HEALTH",
        paragraphs=[
            "Mobile diagnostic vans will visit forty additional market towns across England and Wales this winter.",
            "Health officials said earlier community checks have shortened hospital outpatient waits.",
            "Appointments will be offered directly through local GP practices.",
        ],
    ),
    NewsStory(
        headline_35="NORTH SEA PORT SECURES TURBINE WORK",
        short_index_35="North Sea port secures turbine work",
        category="INDUSTRY",
        paragraphs=[
            "Engineering yards on the Humber and Cromarty Firth have won contracts to assemble turbine towers.",
            "Project managers estimate up to 450 skilled fabrication roles over three years.",
            "First quayside deliveries are scheduled for next autumn.",
        ],
    ),
    NewsStory(
        headline_35="UNIVERSITIES LAUNCH CHIP LAB SCHEME",
        short_index_35="Universities launch chip lab scheme",
        category="SCI-TECH",
        paragraphs=[
            "Six British universities will share cleanroom equipment under a semiconductor training partnership.",
            "Undergraduate engineers will design and test open-source RISC and 8-bit educational cores.",
            "Industry sponsors pledged bursaries for laboratory placements.",
        ],
    ),
    NewsStory(
        headline_35="EUROPEAN MINISTERS MEET ON TRADE",
        short_index_35="European ministers meet on trade",
        category="WORLD",
        paragraphs=[
            "Trade representatives gathered in Brussels to review customs simplification for perishable goods.",
            "Exporters said streamlined veterinary checks would reduce port turnaround times.",
            "Further technical talks are scheduled next month.",
        ],
    ),
    NewsStory(
        headline_35="RARE WINTER GEESE ARRIVE ON SOLWAY",
        short_index_35="Rare winter geese arrive on Solway",
        category="HOME NEWS",
        paragraphs=[
            "Wardens on the Solway Firth have recorded more than 38,000 barnacle geese after Arctic tailwinds.",
            "Reserve hides opened early as birdwatchers travelled across Dumfries and Cumbria.",
            "Counts remain in line with the five-year winter average.",
        ],
    ),
]


def _fetch_rss_items(url: str, timeout: float = 10.0) -> list[tuple[str, str]]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Ceefax100-Broadcast/1.0 (+https://github.com/GlassOnTin/ceefax-100)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        xml_bytes = resp.read()
    root = ET.fromstring(xml_bytes)
    items: list[tuple[str, str]] = []
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        desc = (item.findtext("description") or "").strip()
        if title and desc and not title.upper().startswith("WATCH:"):
            items.append((title, desc))
    return items


def fetch_news_stories(*, offline: bool = False, use_llm: bool = True) -> list[NewsStory]:
    """Fetch up to 9 UK & World news stories for Pages 102..110 (plus 101 index)."""
    if offline:
        return list(FALLBACK_STORIES)

    raw_items: list[tuple[str, str]] = []
    for feed_url in (BBC_UK_RSS, BBC_TOP_RSS):
        try:
            for t, d in _fetch_rss_items(feed_url):
                if all(existing_t != t for existing_t, _ in raw_items):
                    raw_items.append((t, d))
                if len(raw_items) >= 9:
                    break
        except (urllib.error.URLError, TimeoutError, ET.ParseError):
            continue
        if len(raw_items) >= 9:
            break

    if not raw_items:
        return list(FALLBACK_STORIES)

    if use_llm:
        schema = {
            "type": "OBJECT",
            "properties": {
                "stories": {
                    "type": "ARRAY",
                    "items": {
                        "type": "OBJECT",
                        "properties": {
                            "headline_35": {"type": "STRING"},
                            "short_index_35": {"type": "STRING"},
                            "category": {"type": "STRING"},
                            "paragraphs": {
                                "type": "ARRAY",
                                "items": {"type": "STRING"},
                            },
                        },
                        "required": ["headline_35", "short_index_35", "category", "paragraphs"],
                    },
                }
            },
            "required": ["stories"],
        }
        prompt_lines = [
            "Rewrite these 9 BBC RSS items into Ceefax stories (headline_35 ALL CAPS <=35 chars, "
            "short_index_35 mixed-case <=35 chars, category in HOME NEWS/POLITICS/WORLD/ECONOMY/SCI-TECH, "
            "and 2-3 crisp wire-service paragraphs each):"
        ]
        for idx, (t, d) in enumerate(raw_items[:9], start=1):
            prompt_lines.append(f"{idx}. TITLE: {t}\n   SUMMARY: {d}")
        llm_res = call_gemini_json("\n".join(prompt_lines), schema)
        if llm_res and isinstance(llm_res.get("stories"), list) and len(llm_res["stories"]) >= 5:
            built: list[NewsStory] = []
            for item in llm_res["stories"][:9]:
                paras = [to_ceefax_ascii(p) for p in item.get("paragraphs", [])[:3] if p.strip()]
                if not paras:
                    continue
                built.append(
                    NewsStory(
                        headline_35=compress_headline_35(item.get("headline_35", "NEWS"), 35),
                        short_index_35=to_ceefax_ascii(item.get("short_index_35", "News"))[:35],
                        category=to_ceefax_ascii(item.get("category", "HOME NEWS")).upper()[:16],
                        paragraphs=paras,
                    )
                )
            if len(built) >= 5:
                while len(built) < 9:
                    built.append(FALLBACK_STORIES[len(built)])
                return built

    stories: list[NewsStory] = []
    for idx, (title, desc) in enumerate(raw_items[:9]):
        hl = compress_headline_35(title, 35)
        short = to_ceefax_ascii(title.split(" - BBC")[0])
        if len(short) > 35:
            wrapped_s = wrap_ceefax_text(short, width=35)
            short = wrapped_s[0] if wrapped_s else hl.title()[:35]
        cat = "UK NEWS" if idx < 6 else "WORLD NEWS"
        paras = split_wire_paragraphs(
            desc,
            extra_sentences=[
                "Further updates follow on BBC1 Ceefax news pages 101-110."
            ],
        )
        stories.append(
            NewsStory(
                headline_35=hl,
                short_index_35=short[:35],
                category=cat,
                paragraphs=paras,
            )
        )

    while len(stories) < 9:
        stories.append(FALLBACK_STORIES[len(stories)])
    return stories


def _news_masthead() -> dict[int, str]:
    # Authentic BBC [B][B][C] + NEWS mosaic masthead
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


def build_news_pages(stories: list[NewsStory]) -> dict[str, str]:
    """Build P101 (Headlines Index) and P102..P110 (9 story pages)."""
    mast = _news_masthead()
    divider = f"{esc(Ctrl.MOSAIC_BLUE)}{esc(Ctrl.SEPARATED_MOSAICS)}" + ("," * 38)
    out: dict[str, str] = {}

    lead = stories[0]
    p101_rows: dict[int, str] = {
        0: format_header_ol0(0x101),
        **mast,
        4: pad_ol_payload(
            f"{esc(Ctrl.DOUBLE_HEIGHT)}{lead.headline_35:<35s}{esc(Ctrl.ALPHA_YELLOW)}102"
        ),
        5: " " * 40,
        6: divider,
    }
    row_cursor = 7
    for idx, st in enumerate(stories[1:9], start=103):
        if row_cursor >= 21:
            break
        col = Ctrl.ALPHA_WHITE if idx < 108 else Ctrl.ALPHA_CYAN
        p101_rows[row_cursor] = pad_ol_payload(
            f"{esc(col)}{st.short_index_35:<35s}{esc(Ctrl.ALPHA_YELLOW)}{idx:3d}"
        )
        row_cursor += 1
        if idx in (105, 108) and row_cursor < 21:
            p101_rows[row_cursor] = " " * 40
            row_cursor += 1

    p101_rows[21] = pad_ol_payload(
        f"{esc(Ctrl.ALPHA_YELLOW)}{'MAIN INDEX':<14s}"
        f"{esc(Ctrl.ALPHA_WHITE)}100"
        f"{esc(Ctrl.ALPHA_YELLOW)}{'WEATHER MAP':<16s}"
        f"{esc(Ctrl.ALPHA_WHITE)}401"
    )
    p101_rows[22] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "HOME & WORLD NEWS DIGEST  102-110"
    )
    p101_rows[23] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "BBC CEEFAX NEWSROOM   LIVE WIRE"
    )
    p101_rows[24] = format_fastext_ol24("Top News", "Sport", "Weather", "Main Index")

    out["P101.tti"] = build_tti(
        PageSpec(
            page_number=0x101,
            description="News Headlines Index",
            source_path="P101.tti",
            subpages=[
                SubpageSpec(
                    rows=p101_rows,
                    fastext=FastextLinks(0x102, 0x302, 0x401, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )

    # Individual story pages P102..P110
    for offset, st in enumerate(stories[:9]):
        p_dec = 102 + offset
        p_hex = int(str(p_dec), 16)
        next_dec = 102 + ((offset + 1) % 9)
        next_hex = int(str(next_dec), 16)

        hl_wrapped = wrap_ceefax_text(st.headline_35, width=37)
        hl_line = hl_wrapped[0] if hl_wrapped else "NEWS BULLETIN"

        s_rows: dict[int, str] = {
            0: format_header_ol0(p_hex),
            **mast,
            4: pad_ol_payload(f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}{hl_line}"),
            5: " " * 40,
            6: divider,
        }
        r = 7
        for p_i, para in enumerate(st.paragraphs[:3]):
            fg = Ctrl.ALPHA_WHITE if p_i == 0 else Ctrl.ALPHA_CYAN
            for wline in wrap_ceefax_text(para, width=38):
                if r >= 21:
                    break
                s_rows[r] = format_coloured_text_row(fg, wline)
                r += 1
            if r < 21:
                s_rows[r] = " " * 40
                r += 1

        s_rows[22] = format_banner_row(
            Ctrl.ALPHA_BLUE,
            Ctrl.ALPHA_YELLOW,
            f"{st.category:<18s} NEXT STORY {next_dec}",
        )
        s_rows[23] = format_banner_row(
            Ctrl.ALPHA_BLUE,
            Ctrl.ALPHA_WHITE,
            "HEADLINES 101   SPORT 302   MAIN 100",
        )
        s_rows[24] = format_fastext_ol24("Next", "Headlines", "Sport", "Main Index")

        out[f"P{p_dec}.tti"] = build_tti(
            PageSpec(
                page_number=p_hex,
                description=f"News Story {p_dec} - {st.category}",
                source_path=f"P{p_dec}.tti",
                subpages=[
                    SubpageSpec(
                        rows=s_rows,
                        fastext=FastextLinks(next_hex, 0x101, 0x302, 0x100, 0x8FF, 0x100),
                    )
                ],
            )
        )

    return out
