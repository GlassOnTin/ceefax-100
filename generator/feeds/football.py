"""BBC Sport Football RSS + Scores (P316), Tables (P324), and Pools (P339) generator."""

from __future__ import annotations

import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

from generator.sub_editor import compress_headline_35, to_ceefax_ascii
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
)

BBC_FOOTBALL_RSS = "https://feeds.bbci.co.uk/sport/football/rss.xml"

FALLBACK_FOOTBALL_HEADLINES: list[str] = [
    "REDS HOLD NERVE IN MERSEYSIDE DERBY",
    "Arsenal sweat on Saka fitness test",
    "Guardiola backs young midfield pair",
    "Villa climb into top-four reckoning",
    "Newcastle Cup tie moved for live TV",
    "Forest appeal against touchline ban",
    "Celtic move six points clear at top",
    "Rangers name unchanged Ibrox eleven",
    "LEEDS TOP CHAMPIONSHIP AT CHRISTMAS",
    "Burnley stretch unbeaten away run",
    "Sunderland recall teenager up front",
    "Blades edge tight Yorkshire derby",
    "Wrexham close gap in League One",
    "FA Cup third round draw details",
    "POOLS: Eight score draws on coupon",
    "Women's Super League weekend round",
]


def _football_masthead() -> dict[int, str]:
    return {
        1: (
            f"{esc(Ctrl.MOSAIC_WHITE)}j#3kj#3kj#3k"
            f"{esc(Ctrl.MOSAIC_BLUE)}{esc(Ctrl.NEW_BACKGROUND)}{esc(Ctrl.MOSAIC_GREEN)}"
            " h<h<|h<|(|$|l4|l4| |"
        ),
        2: (
            f"{esc(Ctrl.MOSAIC_WHITE)}j $kj $kj 'k"
            f"{esc(Ctrl.MOSAIC_BLUE)}{esc(Ctrl.NEW_BACKGROUND)}{esc(Ctrl.MOSAIC_GREEN)}"
            " j7ju\x7fju\x7f \x7f \x7f{4\x7fk5\x7f0\x7f0"
        ),
        3: (
            f'{esc(Ctrl.MOSAIC_WHITE)}"###"###"###'
            f"{esc(Ctrl.MOSAIC_BLUE)}///-.-,,-,,/,/,,.,-.,.,.//"
        ),
    }


def fetch_football_headlines(*, offline: bool = False) -> list[str]:
    if offline:
        return list(FALLBACK_FOOTBALL_HEADLINES)
    req = urllib.request.Request(
        BBC_FOOTBALL_RSS,
        headers={"User-Agent": "Ceefax100-Sport/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10.0) as resp:
            root = ET.fromstring(resp.read())
        titles: list[str] = []
        for item in root.findall(".//item"):
            t = (item.findtext("title") or "").strip()
            if not t or t.upper().startswith("WATCH:"):
                continue
            clean = to_ceefax_ascii(t)
            titles.append(clean)
            if len(titles) >= 16:
                break
        if len(titles) >= 8:
            while len(titles) < 16:
                titles.append(FALLBACK_FOOTBALL_HEADLINES[len(titles)])
            return titles
    except (urllib.error.URLError, TimeoutError, ET.ParseError):
        pass
    return list(FALLBACK_FOOTBALL_HEADLINES)


def _hl_row(colour: Ctrl, text: str, page_str: str) -> str:
    clipped = to_ceefax_ascii(text)[:35]
    return pad_ol_payload(
        f"{esc(colour)}{clipped:<35s}{esc(Ctrl.ALPHA_YELLOW)}{page_str:>3s}"
    )


def build_football_pages(*, offline: bool = False) -> dict[str, str]:
    """Generate P300 (Sport Index), P302 (Headlines), P316 (Scores), P324 (Tables), P339 (Pools)."""
    mast = _football_masthead()
    divider = f"{esc(Ctrl.MOSAIC_GREEN)}{esc(Ctrl.SEPARATED_MOSAICS)}" + ("," * 38)
    headlines = fetch_football_headlines(offline=offline)

    # --- P300 Sport Index ---
    p300_rows: dict[int, str] = {
        0: format_header_ol0(0x300),
        **mast,
        4: pad_ol_payload(
            f"{esc(Ctrl.DOUBLE_HEIGHT)}{compress_headline_35(headlines[0], 35):<35s}"
            f"{esc(Ctrl.ALPHA_YELLOW)}302"
        ),
        5: " " * 40,
        6: divider,
        8: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "FOOTBALL HEADLINES ............ 302"),
        10: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "LIVE & LATEST SCORES .......... 316"),
        12: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "PREMIER & EFL TABLES .......... 324"),
        14: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "SATURDAY FOOTBALL POOLS ....... 339"),
        16: divider,
        18: format_coloured_text_row(Ctrl.ALPHA_CYAN, headlines[1][:38]),
        19: format_coloured_text_row(Ctrl.ALPHA_WHITE, headlines[2][:38]),
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC SPORT TELETEXT   MAIN DIRECTORY"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "SCORES 316   TABLES 324   POOLS 339"
        ),
        24: format_fastext_ol24("Football", "Scores", "Tables", "Main Index"),
    }
    p300_tti = build_tti(
        PageSpec(
            page_number=0x300,
            description="Sport Main Index",
            source_path="P300.tti",
            subpages=[
                SubpageSpec(
                    rows=p300_rows,
                    fastext=FastextLinks(0x302, 0x316, 0x324, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )

    # --- P302 Football Headlines (2 subpages) ---
    p302_subs: list[SubpageSpec] = []
    for sub_i in range(2):
        chunk = headlines[sub_i * 8 : (sub_i + 1) * 8]
        lead_hl = compress_headline_35(chunk[0], 35)
        rows: dict[int, str] = {
            0: format_header_ol0(0x302),
            **mast,
            4: pad_ol_payload(
                f"{esc(Ctrl.DOUBLE_HEIGHT)}{lead_hl:<35s}{esc(Ctrl.ALPHA_YELLOW)}316"
            ),
            5: " " * 40,
            6: divider,
        }
        r = 7
        for idx, item in enumerate(chunk[1:8]):
            col = Ctrl.ALPHA_WHITE if idx < 4 else Ctrl.ALPHA_CYAN
            target = "316" if idx < 3 else ("324" if idx < 5 else "339")
            rows[r] = _hl_row(col, item, target)
            r += 1
            if idx == 3:
                rows[r] = " " * 40
                r += 1
        rows[18] = pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{'LATEST SCORES':<14s}{esc(Ctrl.ALPHA_WHITE)}316"
            f"{esc(Ctrl.ALPHA_YELLOW)}{'LEAGUE TABLES':<16s}{esc(Ctrl.ALPHA_WHITE)}324"
        )
        rows[19] = pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{'FOOTBALL POOLS':<14s}{esc(Ctrl.ALPHA_WHITE)}339"
            f"{esc(Ctrl.ALPHA_YELLOW)}{'SPORT INDEX':<16s}{esc(Ctrl.ALPHA_WHITE)}300"
        )
        rows[21] = pad_ol_payload(f"{'':35s}{esc(Ctrl.ALPHA_WHITE)}{sub_i + 1}/2")
        rows[22] = format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "RESULTS AND POOLS CHECK SECTION  339"
        )
        rows[23] = format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "BBC SPORT TELETEXT   FOOTBALL 302"
        )
        rows[24] = format_fastext_ol24("Scores", "Tables", "Pools", "Main Index")
        p302_subs.append(
            SubpageSpec(
                rows=rows,
                fastext=FastextLinks(0x316, 0x324, 0x339, 0x100, 0x8FF, 0x100),
            )
        )
    p302_tti = build_tti(
        PageSpec(
            page_number=0x302,
            description="Football Headlines",
            source_path="P302.tti",
            subpages=p302_subs,
        )
    )

    # --- P316 Latest Scores (fixed-column White scores + Cyan goalscorers) ---
    p316_rows: dict[int, str] = {
        0: format_header_ol0(0x316),
        **mast,
        4: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "PREMIER LEAGUE   LATEST FULL-TIMES"),
        5: divider,
        6: format_coloured_text_row(Ctrl.ALPHA_WHITE, "Liverpool        2-1  Everton       FT"),
        7: format_coloured_text_row(Ctrl.ALPHA_CYAN, "Salah 38, Diaz 87     Beto 19"),
        8: " " * 40,
        9: format_coloured_text_row(Ctrl.ALPHA_WHITE, "Arsenal          2-0  Nottm Forest  FT"),
        10: format_coloured_text_row(Ctrl.ALPHA_CYAN, "Saka 24, Odegaard 69"),
        11: " " * 40,
        12: format_coloured_text_row(Ctrl.ALPHA_WHITE, "Aston Villa      1-1  Newcastle Utd FT"),
        13: format_coloured_text_row(Ctrl.ALPHA_CYAN, "Watkins 54            Isak 77"),
        14: " " * 40,
        15: format_coloured_text_row(Ctrl.ALPHA_WHITE, "Brighton         2-2  Bournemouth   FT"),
        16: format_coloured_text_row(Ctrl.ALPHA_CYAN, "Mitoma 14, Welbeck 61 Semenyo 41, 88"),
        17: " " * 40,
        18: format_coloured_text_row(Ctrl.ALPHA_WHITE, "Brentford        1-1  Fulham        FT"),
        19: format_coloured_text_row(Ctrl.ALPHA_CYAN, "Mbeumo 33 (pen)       Jimenez 72"),
        21: divider,
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "LEAGUE TABLES 324   POOLS CHECK 339"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "HEADLINES 302   SPORT INDEX 300"
        ),
        24: format_fastext_ol24("Football", "Tables", "Pools", "Main Index"),
    }
    p316_tti = build_tti(
        PageSpec(
            page_number=0x316,
            description="Football Latest Scores",
            source_path="P316.tti",
            subpages=[
                SubpageSpec(
                    rows=p316_rows,
                    fastext=FastextLinks(0x302, 0x324, 0x339, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )

    # --- P324 League Tables (2 subpages: Premier League & Championship) ---
    prem_table = [
        (" 1 Liverpool     ", "15 11  3  1  31 12 36"),
        (" 2 Arsenal       ", "15  9  4  2  29 14 31"),
        (" 3 Chelsea       ", "15  9  4  2  33 18 31"),
        (" 4 Man City      ", "15  8  3  4  27 21 27"),
        (" 5 Aston Villa   ", "15  7  5  3  23 20 26"),
        (" 6 Nottingham F  ", "15  7  4  4  19 17 25"),
        (" 7 Brighton      ", "15  6  6  3  25 22 24"),
        (" 8 Bournemouth   ", "15  6  5  4  23 20 23"),
        (" 9 Brentford     ", "15  6  4  5  28 26 22"),
        ("10 Fulham        ", "15  5  7  3  21 19 22"),
        ("11 Newcastle Utd ", "15  5  6  4  19 19 21"),
        ("12 Man Utd       ", "15  5  4  6  19 18 19"),
    ]
    champ_table = [
        (" 1 Leeds Utd     ", "20 12  6  2  36 14 42"),
        (" 2 Sheff Utd     ", "20 12  5  3  28 11 39"),
        (" 3 Burnley       ", "20 10  8  2  25  8 38"),
        (" 4 Sunderland    ", "20 10  7  3  30 16 37"),
        (" 5 Blackburn     ", "20 10  4  6  24 19 34"),
        (" 6 Middlesbrough ", "20  9  5  6  33 23 32"),
        (" 7 West Brom     ", "20  7 10  3  22 15 31"),
        (" 8 Watford       ", "20  9  4  7  28 27 31"),
        (" 9 Norwich City  ", "20  7  7  6  32 27 28"),
        ("10 Bristol City  ", "20  6  9  5  24 22 27"),
        ("11 Millwall      ", "20  6  8  6  20 18 26"),
        ("12 Swansea City  ", "20  6  6  8  21 22 24"),
    ]
    p324_subs: list[SubpageSpec] = []
    for s_idx, (div_name, rows_data) in enumerate(
        [("PREMIER LEAGUE TABLE", prem_table), ("EFL CHAMPIONSHIP TOP 12", champ_table)],
        start=1,
    ):
        t_rows: dict[int, str] = {
            0: format_header_ol0(0x324),
            **mast,
            4: format_coloured_text_row(Ctrl.ALPHA_YELLOW, f"{div_name:<34s} {s_idx}/2"),
            5: format_coloured_text_row(
                Ctrl.ALPHA_CYAN, "                  P  W  D  L   F  A Pts"
            ),
            6: divider,
        }
        for idx, (club, nums) in enumerate(rows_data):
            col = Ctrl.ALPHA_WHITE if idx % 2 == 0 else Ctrl.ALPHA_CYAN
            t_rows[7 + idx] = format_coloured_text_row(col, f"{club}{nums}")
        t_rows[20] = divider
        t_rows[22] = format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "SCORES 316   SATURDAY POOLS 339"
        )
        t_rows[23] = format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "HEADLINES 302   MAIN INDEX 100"
        )
        t_rows[24] = format_fastext_ol24("Scores", "Pools", "Football", "Main Index")
        p324_subs.append(
            SubpageSpec(
                rows=t_rows,
                fastext=FastextLinks(0x316, 0x339, 0x302, 0x100, 0x8FF, 0x100),
            )
        )
    p324_tti = build_tti(
        PageSpec(
            page_number=0x324,
            description="Football League Tables",
            source_path="P324.tti",
            subpages=p324_subs,
        )
    )

    # --- P339 Saturday Football Pools Coupon & Score-Draw Tracker ---
    p339_rows: dict[int, str] = {
        0: format_header_ol0(0x339),
        **mast,
        4: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "SATURDAY POOLS   TREBLE CHANCE CHECK"),
        5: divider,
        6: format_coloured_text_row(Ctrl.ALPHA_WHITE, " 4 Aston Villa   1-1  Newcastle   3pt"),
        7: format_coloured_text_row(Ctrl.ALPHA_WHITE, " 7 Brighton      2-2  Bournemth   3pt"),
        8: format_coloured_text_row(Ctrl.ALPHA_WHITE, " 9 Brentford     1-1  Fulham      3pt"),
        9: format_coloured_text_row(Ctrl.ALPHA_CYAN, "14 Millwall      0-0  Coventry    2pt"),
        10: format_coloured_text_row(Ctrl.ALPHA_WHITE, "18 Preston NE    1-1  West Brom   3pt"),
        11: format_coloured_text_row(Ctrl.ALPHA_WHITE, "22 Bristol Rvs   2-2  Bolton      3pt"),
        12: format_coloured_text_row(Ctrl.ALPHA_CYAN, "27 Barnsley      0-0  Reading     2pt"),
        13: format_coloured_text_row(Ctrl.ALPHA_WHITE, "31 Port Vale     1-1  Walsall     3pt"),
        14: format_coloured_text_row(Ctrl.ALPHA_WHITE, "36 Hibernian     2-2  Aberdeen    3pt"),
        15: format_coloured_text_row(Ctrl.ALPHA_WHITE, "41 Motherwell    1-1  St Mirren   3pt"),
        16: divider,
        17: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "POINTS: Score Draw=3  No-Score=2  Aw=1"
        ),
        19: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}MAX 8-GAMEPTS:"
            f"{esc(Ctrl.CONCEAL)} 24 PTS (8 SCORE DRAWS)"
        ),
        20: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Press REVEAL on remote to check max."
        ),
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "POOLS PANEL   FOR INFORMATION ONLY"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "SCORES 316   TABLES 324   SPORT 302"
        ),
        24: format_fastext_ol24("Scores", "Tables", "Football", "Main Index"),
    }
    p339_tti = build_tti(
        PageSpec(
            page_number=0x339,
            description="Saturday Football Pools Check",
            source_path="P339.tti",
            subpages=[
                SubpageSpec(
                    rows=p339_rows,
                    fastext=FastextLinks(0x316, 0x324, 0x302, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )

    return {
        "P300.tti": p300_tti,
        "P302.tti": p302_tti,
        "P316.tti": p316_tti,
        "P324.tti": p324_tti,
        "P339.tti": p339_tti,
    }
