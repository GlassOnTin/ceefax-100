"""BBC Sport Football + Live ESPN UK Scoreboards (P316), Full Standings (P324), and Pools (P339)."""

from __future__ import annotations

from dataclasses import dataclass
import json
import urllib.error
import urllib.request

from generator.feeds.news import build_paginated_story_rows, build_story_rows
from generator.sub_editor import (
    USER_AGENT,
    WireArticle,
    compress_headline_35,
    fetch_bbc_rss_articles,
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
)

BBC_FOOTBALL_RSS = "https://feeds.bbci.co.uk/sport/football/rss.xml"
BBC_SPORT_RSS = "https://feeds.bbci.co.uk/sport/rss.xml"

ESPN_SCOREBOARD_URLS: list[tuple[str, str]] = [
    ("PREMIER LEAGUE", "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard"),
    ("CHAMPIONS LEAGUE", "https://site.api.espn.com/apis/site/v2/sports/soccer/uefa.champions/scoreboard"),
    ("FA CUP", "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.fa/scoreboard"),
    ("CARABAO CUP", "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.league_cup/scoreboard"),
    ("CHAMPIONSHIP", "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.2/scoreboard"),
    ("LEAGUE ONE", "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.3/scoreboard"),
    ("SCOT PREMIERSHIP", "https://site.api.espn.com/apis/site/v2/sports/soccer/sco.1/scoreboard"),
]

ESPN_STANDINGS_URLS: list[tuple[str, str]] = [
    ("PREMIER LEAGUE", "https://site.api.espn.com/apis/v2/sports/soccer/eng.1/standings"),
    ("EFL CHAMPIONSHIP", "https://site.api.espn.com/apis/v2/sports/soccer/eng.2/standings"),
]


@dataclass
class MatchScore:
    competition: str
    home: str
    away: str
    home_goals: int | None
    away_goals: int | None
    status: str
    home_scorers: str
    away_scorers: str


@dataclass
class TableEntry:
    rank: int
    club: str
    played: int
    won: int
    drawn: int
    lost: int
    gf: int
    ga: int
    pts: int


FALLBACK_FOOTBALL_STORIES: list[WireArticle] = [
    WireArticle(
        title="Reds hold nerve in Merseyside derby",
        headline_35="REDS HOLD NERVE IN MERSEYSIDE DERBY",
        short_index_35="Reds hold nerve in Merseyside derby",
        category="FOOTBALL",
        paragraphs=[
            "Liverpool maintained momentum at the top of the table after edging a fierce Merseyside contest.",
            "Second-half pressure told as a late header settled the points in front of the Kop.",
            "Everton created clear early openings on the counter-attack before tiring late on.",
        ],
    ),
    WireArticle(
        title="Arsenal sweat on late fitness checks",
        headline_35="ARSENAL SWEAT ON FITNESS CHECKS",
        short_index_35="Arsenal sweat on fitness checks",
        category="FOOTBALL",
        paragraphs=[
            "Mikel Arteta will assess two senior forwards ahead of this week's league fixture.",
            "Medical staff reported encouraging progress following light training at London Colney.",
            "Teenage academy midfielders remain on standby for the matchday squad.",
        ],
    ),
    WireArticle(
        title="Guardiola backs young midfield pairing",
        headline_35="GUARDIOLA BACKS YOUNG MIDFIELD PAIR",
        short_index_35="Guardiola backs young midfield pair",
        category="FOOTBALL",
        paragraphs=[
            "Pep Guardiola praised his side's composure through a congested December schedule.",
            "City face three away trips in ten days across domestic and European competition.",
            "Senior defenders are set to return to full training later this week.",
        ],
    ),
    WireArticle(
        title="Villa climb into top-four reckoning",
        headline_35="VILLA CLIMB INTO TOP-FOUR RECKONING",
        short_index_35="Villa climb into top-four reckoning",
        category="FOOTBALL",
        paragraphs=[
            "Aston Villa extended their unbeaten Villa Park sequence with another disciplined display.",
            "Unai Emery highlighted set-piece organisation as decisive in tight winter fixtures.",
            "Supporters applauded a resilient defensive second-half shutout.",
        ],
    ),
    WireArticle(
        title="Newcastle Cup tie moved for television",
        headline_35="NEWCASTLE CUP TIE MOVED FOR LIVE TV",
        short_index_35="Newcastle Cup tie moved for live TV",
        category="FOOTBALL",
        paragraphs=[
            "Newcastle United's upcoming domestic cup tie at St James' Park has been selected for broadcast.",
            "Club officials confirmed additional late-evening Metro trains for matchgoers.",
            "Ticket allocations for visiting supporters remain unchanged.",
        ],
    ),
    WireArticle(
        title="Celtic stretch lead in Scottish Premiership",
        headline_35="CELTIC STRETCH SCOTTISH LEAD",
        short_index_35="Celtic stretch Scottish lead",
        category="SCOTLAND",
        paragraphs=[
            "Celtic opened a commanding cushion at the summit after a clinical away victory.",
            "Two first-half strikes settled nerves despite blustery conditions.",
            "Rangers and Aberdeen both face midweek fixtures in hand.",
        ],
    ),
    WireArticle(
        title="Leeds top Championship into festive run",
        headline_35="LEEDS TOP CHAMPIONSHIP AT CHRISTMAS",
        short_index_35="Leeds top Championship at Christmas",
        category="EFL",
        paragraphs=[
            "Leeds United moved clear at the top of the Championship following victory at Elland Road.",
            "Daniel Farke urged focus ahead of back-to-back Yorkshire and Lancashire derbies.",
            "Sheffield United and Burnley remain within striking distance in the automatic places.",
        ],
    ),
    WireArticle(
        title="FA Cup third round draw ties confirmed",
        headline_35="FA CUP THIRD ROUND TIES CONFIRMED",
        short_index_35="FA Cup third round ties confirmed",
        category="FA CUP",
        paragraphs=[
            "Non-league survivors earned lucrative third-round trips against top-flight opposition.",
            "Ties will take place across the second weekend of January.",
            "Broadcast picks and kick-off times will be announced on Friday.",
        ],
    ),
]

FALLBACK_SCORES: list[MatchScore] = [
    MatchScore("PREMIER LEAGUE", "Everton", "Fulham", 2, 2, "FT", "Barry 19, Beto 74", "Larsson 22, Iwobi 68"),
    MatchScore("PREMIER LEAGUE", "Arsenal", "Nottm Forest", 2, 0, "FT", "Saka 24, Odegaard 69", ""),
    MatchScore("PREMIER LEAGUE", "Aston Villa", "Newcastle", 1, 1, "FT", "Watkins 54", "Isak 77"),
    MatchScore("PREMIER LEAGUE", "Brighton", "Bournemouth", 2, 2, "FT", "Mitoma 14, Welbeck 61", "Semenyo 41, 88"),
    MatchScore("PREMIER LEAGUE", "Brentford", "Chelsea", 1, 1, "FT", "Mbeumo 33", "Palmer 81"),
    MatchScore("CHAMPIONSHIP", "Leeds Utd", "Derby County", 2, 0, "FT", "Rodon 39, Wober 44", ""),
    MatchScore("CHAMPIONSHIP", "Sheff Utd", "Sunderland", 1, 0, "FT", "Davies 83", ""),
    MatchScore("CHAMPIONSHIP", "Burnley", "Middlesbrough", 1, 1, "FT", "Roberts 37", "ijksteel 13"),
]

FALLBACK_PREM_TABLE: list[TableEntry] = [
    TableEntry(1, "Arsenal", 14, 9, 4, 1, 21, 11, 31),
    TableEntry(2, "Liverpool", 14, 9, 3, 2, 27, 13, 30),
    TableEntry(3, "Chelsea", 14, 8, 4, 2, 29, 15, 28),
    TableEntry(4, "Man City", 14, 8, 2, 4, 25, 19, 26),
    TableEntry(5, "Aston Villa", 14, 7, 4, 3, 22, 19, 25),
    TableEntry(6, "Brighton", 14, 6, 6, 2, 23, 18, 24),
    TableEntry(7, "Nottm Forest", 14, 6, 4, 4, 17, 16, 22),
    TableEntry(8, "Bournemouth", 14, 6, 3, 5, 21, 19, 21),
    TableEntry(9, "Fulham", 14, 5, 6, 3, 20, 18, 21),
    TableEntry(10, "Brentford", 14, 6, 2, 6, 26, 25, 20),
    TableEntry(11, "Newcastle", 14, 5, 5, 4, 18, 18, 20),
    TableEntry(12, "Tottenham", 14, 6, 2, 6, 28, 17, 20),
    TableEntry(13, "Man Utd", 14, 5, 4, 5, 17, 15, 19),
    TableEntry(14, "West Ham", 14, 4, 3, 7, 18, 27, 15),
    TableEntry(15, "Everton", 14, 3, 5, 6, 14, 21, 14),
    TableEntry(16, "Crystal Pal", 14, 2, 6, 6, 12, 18, 12),
    TableEntry(17, "Leicester", 14, 3, 4, 7, 18, 28, 13),
    TableEntry(18, "Ipswich", 14, 1, 6, 7, 13, 25, 9),
    TableEntry(19, "Wolves", 14, 2, 3, 9, 22, 36, 9),
    TableEntry(20, "Southampton", 14, 1, 2, 11, 10, 30, 5),
]


def _football_masthead(sport_generic: bool = False) -> dict[int, str]:
    if sport_generic:
        return {
            1: (
                f"{esc(Ctrl.MOSAIC_WHITE)}j#3kj#3kj#3k"
                f"{esc(Ctrl.MOSAIC_BLUE)}{esc(Ctrl.NEW_BACKGROUND)}{esc(Ctrl.MOSAIC_GREEN)}"
                "    |,h<|h<|h<th4|      "
            ),
            2: (
                f"{esc(Ctrl.MOSAIC_WHITE)}j $kj $kj 'k"
                f"{esc(Ctrl.MOSAIC_BLUE)}{esc(Ctrl.NEW_BACKGROUND)}{esc(Ctrl.MOSAIC_GREEN)}"
                "    s\x7fju0\x7fju\x7fju?j7      "
            ),
            3: (
                f'{esc(Ctrl.MOSAIC_WHITE)}"###"###"###'
                f"{esc(Ctrl.MOSAIC_BLUE)}////-,,/,,/,/,-.,-//////"
            ),
        }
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


def fetch_espn_scores(*, offline: bool = False) -> list[MatchScore]:
    if offline:
        return list(FALLBACK_SCORES)
    matches: list[MatchScore] = []
    for comp_name, url in ESPN_SCOREBOARD_URLS:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=8.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            for ev in data.get("events", []):
                comp = (ev.get("competitions") or [{}])[0]
                competitors = comp.get("competitors") or []
                home_c = next((c for c in competitors if c.get("homeAway") == "home"), None)
                away_c = next((c for c in competitors if c.get("homeAway") == "away"), None)
                if not home_c or not away_c:
                    continue
                home_id = home_c.get("team", {}).get("id")
                home_name = to_ceefax_ascii(home_c.get("team", {}).get("shortDisplayName", "Home"))[:14]
                away_name = to_ceefax_ascii(away_c.get("team", {}).get("shortDisplayName", "Away"))[:14]

                st_type = comp.get("status", {}).get("type", {})
                state = st_type.get("state", "pre")
                short_detail = to_ceefax_ascii(st_type.get("shortDetail", ""))
                if state == "pre":
                    # Extract HH:MM kick-off if scheduled
                    ko = short_detail.split(" - ")[-1][:5] if " - " in short_detail else "FIX"
                    hg, ag, status = None, None, ko[:5]
                else:
                    hg = int(home_c.get("score") or 0)
                    ag = int(away_c.get("score") or 0)
                    status = "FT" if state == "post" else short_detail[:5]

                h_goals: list[str] = []
                a_goals: list[str] = []
                for det in comp.get("details") or []:
                    if int(det.get("scoreValue") or 0) < 1:
                        continue
                    mins = to_ceefax_ascii(det.get("clock", {}).get("displayValue", "")).replace("'", "")
                    ath = (det.get("athletesInvolved") or [{}])[0].get("shortName", "")
                    surname = to_ceefax_ascii(ath.split(".")[-1].strip())[:10]
                    label = f"{surname} {mins}".strip()
                    if det.get("team", {}).get("id") == home_id:
                        h_goals.append(label)
                    else:
                        a_goals.append(label)

                matches.append(
                    MatchScore(
                        competition=comp_name,
                        home=home_name,
                        away=away_name,
                        home_goals=hg,
                        away_goals=ag,
                        status=status,
                        home_scorers=", ".join(h_goals[:2])[:18],
                        away_scorers=", ".join(a_goals[:2])[:18],
                    )
                )
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
            continue

    # Prioritise live/recent finished games so midweek Cup/UCL cards sit on top
    played = [m for m in matches if m.home_goals is not None]
    upcoming = [m for m in matches if m.home_goals is None]
    ordered = (played + upcoming)[:15]
    return ordered if ordered else list(FALLBACK_SCORES)


def fetch_espn_tables(*, offline: bool = False) -> list[tuple[str, list[TableEntry]]]:
    if offline:
        return [("PREMIER LEAGUE", list(FALLBACK_PREM_TABLE))]

    leagues: list[tuple[str, list[TableEntry]]] = []
    for title, url in ESPN_STANDINGS_URLS:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=8.0) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            children = data.get("children") or []
            entries = (children[0].get("standings", {}).get("entries") if children else None) or []
            parsed: list[TableEntry] = []
            for idx, ent in enumerate(entries, start=1):
                club = to_ceefax_ascii(ent.get("team", {}).get("shortDisplayName", "Club"))[:14]
                stats = {
                    s.get("name"): s.get("displayValue", "0")
                    for s in ent.get("stats") or []
                }
                def _ival(k: str, default: int = 0) -> int:
                    raw = str(stats.get(k, default)).replace("+", "")
                    return int(float(raw)) if raw and raw.lstrip("-").replace(".", "").isdigit() else default

                parsed.append(
                    TableEntry(
                        rank=_ival("rank", idx),
                        club=club,
                        played=_ival("gamesPlayed"),
                        won=_ival("wins"),
                        drawn=_ival("ties"),
                        lost=_ival("losses"),
                        gf=_ival("pointsFor"),
                        ga=_ival("pointsAgainst"),
                        pts=_ival("points"),
                    )
                )
            parsed.sort(key=lambda r: r.rank)
            if parsed:
                leagues.append((title, parsed))
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
            continue

    return leagues if leagues else [("PREMIER LEAGUE", list(FALLBACK_PREM_TABLE))]


def build_football_pages(*, offline: bool = False) -> dict[str, str]:
    """Generate P300, P301, P302, P303..P310 (stories), P316 (live scores), P324 (tables), P339 (pools)."""
    mast = _football_masthead(False)
    sport_mast = _football_masthead(True)
    divider = f"{esc(Ctrl.MOSAIC_GREEN)}{esc(Ctrl.SEPARATED_MOSAICS)}" + ("," * 38)

    if offline:
        fb_stories = list(FALLBACK_FOOTBALL_STORIES)
        gen_sport = list(FALLBACK_FOOTBALL_STORIES[:6])
    else:
        fb_stories = fetch_bbc_rss_articles([BBC_FOOTBALL_RSS], "FOOTBALL", limit=12)
        while len(fb_stories) < 12:
            fb_stories.append(FALLBACK_FOOTBALL_STORIES[len(fb_stories) % len(FALLBACK_FOOTBALL_STORIES)])
        gen_sport = fetch_bbc_rss_articles([BBC_SPORT_RSS], "SPORT", limit=8, fetch_bodies=False)
        if len(gen_sport) < 6:
            gen_sport = list(fb_stories[:6])

    scores = fetch_espn_scores(offline=offline)
    tables = fetch_espn_tables(offline=offline)
    out: dict[str, str] = {}

    # --- P300 Sport Main Index ---
    p300_rows: dict[int, str] = {
        0: format_header_ol0(0x300),
        **sport_mast,
        4: pad_ol_payload(
            f"{esc(Ctrl.DOUBLE_HEIGHT)}{fb_stories[0].headline_35:<35s}{esc(Ctrl.ALPHA_YELLOW)}303"
        ),
        5: " " * 40,
        6: divider,
        7: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "SPORT HEADLINES ............... 301"),
        8: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "FOOTBALL HEADLINES ............ 302"),
        9: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "FOOTBALL STORIES .......... 303-310"),
        10: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "LIVE SCORES 316     TABLES .... 324"),
        11: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "FOOTBALL POOLS 339  CRICKET ... 340"),
        12: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "FORMULA 1 ... 360   RUGBY ..... 370"),
        13: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "HORSE RACING CARDS & RESULTS .. 660"),
        15: divider,
        16: format_coloured_text_row(Ctrl.ALPHA_WHITE, gen_sport[0].short_index_35[:38]),
        18: format_coloured_text_row(Ctrl.ALPHA_CYAN, gen_sport[1].short_index_35[:38]),
        20: format_coloured_text_row(Ctrl.ALPHA_WHITE, gen_sport[2].short_index_35[:38]),
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC SPORT TELETEXT   MAIN DIRECTORY"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "SCORES 316   TABLES 324   POOLS 339"
        ),
        24: format_fastext_ol24("Football", "Scores", "Tables", "Main Index"),
    }
    out["P300.tti"] = build_tti(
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

    # --- P301 General Sport Headlines ---
    p301_rows: dict[int, str] = {
        0: format_header_ol0(0x301),
        **sport_mast,
        4: pad_ol_payload(
            f"{esc(Ctrl.DOUBLE_HEIGHT)}{gen_sport[0].headline_35:<35s}{esc(Ctrl.ALPHA_YELLOW)}302"
        ),
        5: " " * 40,
        6: divider,
    }
    rr = 7
    for idx, st in enumerate(gen_sport[1:8]):
        if rr >= 20:
            break
        col = Ctrl.ALPHA_WHITE if idx < 4 else Ctrl.ALPHA_CYAN
        pg = f"{303 + (idx % 8):3d}"
        p301_rows[rr] = pad_ol_payload(
            f"{esc(col)}{st.short_index_35:<35s}{esc(Ctrl.ALPHA_YELLOW)}{pg}"
        )
        rr += 1
        if idx == 3 and rr < 20:
            p301_rows[rr] = " " * 40
            rr += 1
    p301_rows[22] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "FOOTBALL 302  SCORES 316  TABLES 324"
    )
    p301_rows[23] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "BBC SPORT TELETEXT   HEADLINES 301"
    )
    p301_rows[24] = format_fastext_ol24("Football", "Scores", "Tables", "Main Index")
    out["P301.tti"] = build_tti(
        PageSpec(
            page_number=0x301,
            description="Sport Headlines",
            source_path="P301.tti",
            subpages=[
                SubpageSpec(
                    rows=p301_rows,
                    fastext=FastextLinks(0x302, 0x316, 0x324, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )

    # --- P302 Football Headlines (2 subpages linking directly to P303..P310!) ---
    p302_subs: list[SubpageSpec] = []
    for sub_i in range(2):
        base_story_idx = sub_i * 4
        lead_st = fb_stories[base_story_idx]
        lead_pg = 303 + base_story_idx
        rows: dict[int, str] = {
            0: format_header_ol0(0x302),
            **mast,
            4: pad_ol_payload(
                f"{esc(Ctrl.DOUBLE_HEIGHT)}{lead_st.headline_35:<35s}"
                f"{esc(Ctrl.ALPHA_YELLOW)}{lead_pg:3d}"
            ),
            5: " " * 40,
            6: divider,
        }
        rr = 7
        for offset in range(1, 8):
            st_idx = (base_story_idx + offset) % 8
            pg = 303 + st_idx
            col = Ctrl.ALPHA_WHITE if offset <= 4 else Ctrl.ALPHA_CYAN
            rows[rr] = pad_ol_payload(
                f"{esc(col)}{fb_stories[st_idx].short_index_35:<35s}"
                f"{esc(Ctrl.ALPHA_YELLOW)}{pg:3d}"
            )
            rr += 1
            if offset == 4:
                rows[rr] = " " * 40
                rr += 1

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
        rows[24] = format_fastext_ol24("Top Foot", "Scores", "Tables", "Main Index")
        p302_subs.append(
            SubpageSpec(
                rows=rows,
                fastext=FastextLinks(int(str(lead_pg), 16), 0x316, 0x324, 0x100, 0x8FF, 0x100),
            )
        )
    out["P302.tti"] = build_tti(
        PageSpec(
            page_number=0x302,
            description="Football Headlines",
            source_path="P302.tti",
            subpages=p302_subs,
        )
    )

    # --- P303..P310 Individual Multi-Paragraph Football Stories (1-2 subpages) ---
    for i, st in enumerate(fb_stories[:8]):
        p_dec = 303 + i
        p_hex = int(str(p_dec), 16)
        nxt_dec = 303 + ((i + 1) % 8)
        nxt_hex = int(str(nxt_dec), 16)
        page_slices = build_paginated_story_rows(
            st.story_headline(), st.paragraphs, max_subpages=2
        )
        total_sub = len(page_slices)
        subs: list[SubpageSpec] = []
        for s_idx, body_rows in enumerate(page_slices, start=1):
            label_tag = "FOOTBALL STORY" if total_sub == 1 else f"FOOTBALL ({s_idx}/{total_sub})"
            s_rows: dict[int, str] = {
                0: format_header_ol0(p_hex),
                **mast,
                **body_rows,
                22: format_banner_row(
                    Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, f"{label_tag:<16s} NEXT PAGE {nxt_dec}"
                ),
                23: format_banner_row(
                    Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "HEADLINES 302  SCORES 316  TABLES 324"
                ),
                24: format_fastext_ol24("Next", "Football", "Scores", "Main Index"),
            }
            subs.append(
                SubpageSpec(
                    rows=s_rows,
                    fastext=FastextLinks(nxt_hex, 0x302, 0x316, 0x100, 0x8FF, 0x100),
                    cycle_seconds=18,
                )
            )
        out[f"P{p_dec}.tti"] = build_tti(
            PageSpec(
                page_number=p_hex,
                description=f"Football Story {p_dec}",
                source_path=f"P{p_dec}.tti",
                subpages=subs,
            )
        )

    # --- P316 Live & Latest Scores (auto-split into 5 matches/subpage) ---
    p316_subs: list[SubpageSpec] = []
    chunks = [scores[i : i + 5] for i in range(0, min(len(scores), 15), 5)] or [FALLBACK_SCORES[:5]]
    total_sc_subs = len(chunks)
    for s_idx, m_chunk in enumerate(chunks, start=1):
        comp_label = m_chunk[0].competition
        sc_rows: dict[int, str] = {
            0: format_header_ol0(0x316),
            **mast,
            4: format_coloured_text_row(
                Ctrl.ALPHA_YELLOW, f"{comp_label:<32s} {s_idx}/{total_sc_subs}"
            ),
            5: divider,
        }
        rr = 6
        for m in m_chunk:
            if rr >= 21:
                break
            score_str = (
                f"{m.home_goals}-{m.away_goals}"
                if m.home_goals is not None and m.away_goals is not None
                else " v "
            )
            line_main = f"{m.home:<14s} {score_str:^5s} {m.away:<13s} {m.status:>4s}"
            sc_rows[rr] = format_coloured_text_row(Ctrl.ALPHA_WHITE, line_main[:39])
            rr += 1
            if (m.home_scorers or m.away_scorers) and rr < 21:
                sc_line = f"{m.home_scorers:<19s} {m.away_scorers:<19s}".rstrip()
                sc_rows[rr] = format_coloured_text_row(Ctrl.ALPHA_CYAN, sc_line[:39])
                rr += 1
            if rr < 21:
                sc_rows[rr] = " " * 40
                rr += 1
        sc_rows[22] = format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "LEAGUE TABLES 324   POOLS CHECK 339"
        )
        sc_rows[23] = format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "LIVE SCOREBOARD   HEADLINES 302"
        )
        sc_rows[24] = format_fastext_ol24("Football", "Tables", "Pools", "Main Index")
        p316_subs.append(
            SubpageSpec(
                rows=sc_rows,
                fastext=FastextLinks(0x302, 0x324, 0x339, 0x100, 0x8FF, 0x100),
                cycle_seconds=15,
            )
        )
    out["P316.tti"] = build_tti(
        PageSpec(
            page_number=0x316,
            description="Live and Latest Football Scores",
            source_path="P316.tti",
            subpages=p316_subs,
        )
    )

    # --- P324 Full League Standings (paginated 12 clubs per subpage!) ---
    p324_pages_raw: list[tuple[str, list[TableEntry]]] = []
    for div_name, entries in tables:
        if len(entries) <= 12:
            p324_pages_raw.append((div_name, entries))
        else:
            half = (len(entries) + 1) // 2
            p324_pages_raw.append((f"{div_name} (TOP {half})", entries[:half]))
            p324_pages_raw.append((f"{div_name} ({half + 1}-{len(entries)})", entries[half:]))

    p324_subs: list[SubpageSpec] = []
    tot_tb = len(p324_pages_raw)
    for s_idx, (label, rows_data) in enumerate(p324_pages_raw, start=1):
        t_rows: dict[int, str] = {
            0: format_header_ol0(0x324),
            **mast,
            4: format_coloured_text_row(
                Ctrl.ALPHA_YELLOW, f"{label[:33]:<33s} {s_idx}/{tot_tb}"
            ),
            5: format_coloured_text_row(
                Ctrl.ALPHA_CYAN, "                  P  W  D  L   F  A Pts"
            ),
            6: divider,
        }
        for idx, ent in enumerate(rows_data[:13]):
            col = Ctrl.ALPHA_WHITE if idx % 2 == 0 else Ctrl.ALPHA_CYAN
            line = (
                f"{ent.rank:2d} {ent.club:<13s} "
                f"{ent.played:2d} {ent.won:2d} {ent.drawn:2d} {ent.lost:2d} "
                f"{ent.gf:3d}{ent.ga:3d} {ent.pts:3d}"
            )
            t_rows[7 + idx] = format_coloured_text_row(col, line[:39])
        t_rows[21] = divider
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
                cycle_seconds=16,
            )
        )
    out["P324.tti"] = build_tti(
        PageSpec(
            page_number=0x324,
            description="Football League Standings",
            source_path="P324.tti",
            subpages=p324_subs,
        )
    )

    # --- P339 Saturday Football Pools Coupon (built from real matches + draws!) ---
    finished = [m for m in scores if m.home_goals is not None and m.away_goals is not None]
    pool_rows_src = finished[:10] if len(finished) >= 6 else FALLBACK_SCORES
    score_draws = 0
    p339_rows: dict[int, str] = {
        0: format_header_ol0(0x339),
        **mast,
        4: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "SATURDAY POOLS   TREBLE CHANCE CHECK"),
        5: divider,
    }
    for idx, m in enumerate(pool_rows_src[:10]):
        hg = m.home_goals if m.home_goals is not None else 1
        ag = m.away_goals if m.away_goals is not None else 1
        if hg == ag and hg > 0:
            pts = "3pt"
            col = Ctrl.ALPHA_YELLOW
            score_draws += 1
        elif hg == ag:
            pts = "2pt"
            col = Ctrl.ALPHA_CYAN
        elif ag > hg:
            pts = "1pt"
            col = Ctrl.ALPHA_WHITE
        else:
            pts = " - "
            col = Ctrl.ALPHA_WHITE
        coupon_no = (idx + 1) * 4
        line = f"{coupon_no:2d} {m.home:<13s} {hg}-{ag}  {m.away:<11s} {pts}"
        p339_rows[6 + idx] = format_coloured_text_row(col, line[:39])

    p339_rows[16] = divider
    p339_rows[17] = format_coloured_text_row(
        Ctrl.ALPHA_YELLOW, "PTS: Score Draw=3  No-Score=2  Away=1"
    )
    p339_rows[19] = pad_ol_payload(
        f"{esc(Ctrl.ALPHA_YELLOW)}COUPON CHECK:"
        f"{esc(Ctrl.CONCEAL)} {score_draws} SCORE DRAW(S) LISTED"
    )
    p339_rows[20] = format_coloured_text_row(
        Ctrl.ALPHA_CYAN, "Press REVEAL on remote for draw count."
    )
    p339_rows[22] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "POOLS PANEL   FOR INFORMATION ONLY"
    )
    p339_rows[23] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "SCORES 316   TABLES 324   SPORT 302"
    )
    p339_rows[24] = format_fastext_ol24("Scores", "Tables", "Football", "Main Index")
    out["P339.tti"] = build_tti(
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

    return out
