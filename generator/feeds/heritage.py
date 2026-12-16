"""Historic BBC Ceefax Sections Across Magazines 1, 2, 3, 4, 6, and 7.

Includes:
- P190: Almanac / 'On This Day' (live Wikimedia feed + offline chronicle)
- P198: BBC Ceefax Engineering Receiver Test Page (SAA5050 & Level 2.5 check)
- P205: City Market Indicators, FTSE Indices & Commodities
- P340: Cricket (live BBC Cricket RSS + 2-subpage wire/roundup)
- P360: Formula 1 & Motorsport (live BBC F1 RSS + 2-subpage wire/roundup)
- P370: Rugby Union (live BBC Rugby Union RSS + 2-subpage wire/roundup)
- P404: Met Office Shipping Forecast (2-subpage clockwise sea areas)
- P440: UK Airport Flight Information Board
- P605: Channel 5 Television Schedule (live TVMaze + 4-row mosaic header)
- P650: Read Hear — Community, Subtitling & Accessibility Guide
- P660: Horse Racing Cards, Going & Latest Results (2 subpages, UK G0 fractions)
- P695: BBC Information & UHF Transmitter Engineering Bulletin
- P700: Magazine 7 BBC Micro Telesoftware Index (1983-1989)
- P701: BBC Micro MODE 7 Telesoftware Broadcast Frame & Listing (2 subpages)
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import urllib.error
import urllib.request

from generator.feeds.finance import _finance_masthead
from generator.feeds.football import _football_masthead
from generator.sub_editor import (
    USER_AGENT,
    WireArticle,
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
    wrap_ceefax_text,
)

BBC_CRICKET_RSS = "https://feeds.bbci.co.uk/sport/cricket/rss.xml"
BBC_F1_RSS = "https://feeds.bbci.co.uk/sport/formula1/rss.xml"
BBC_RUGBY_RSS = "https://feeds.bbci.co.uk/sport/rugby-union/rss.xml"
TVMAZE_UK_URL = "https://api.tvmaze.com/schedule?country=GB"

FALLBACK_ON_THIS_DAY: list[tuple[int, str]] = [
    (
        1922,
        "Engineers at Savoy Hill transmit early evening bulletins from London station 2LO.",
    ),
    (
        1974,
        "BBC Television Centre operates live 40-column Ceefax pages on lines 17 and 18.",
    ),
    (
        1981,
        "Acorn Computers ships the BBC Microcomputer Model A and Model B to UK schools.",
    ),
    (
        1993,
        "Eurotunnel engineers complete track handover linking Folkestone and Coquelles.",
    ),
]

FALLBACK_CRICKET: list[WireArticle] = [
    WireArticle(
        title="England seamers strike late on benign pitch",
        headline_35="ENGLAND SEAMERS STRIKE WITH NEW BALL",
        short_index_35="England seamers strike with new ball",
        category="CRICKET",
        paragraphs=[
            "Two late wickets with the second new ball tilted an absorbing Test session back towards England.",
            "Disciplined line outside off stump rewarded the tourists after tea as shadows lengthened.",
            "County Championship fixtures for April and May were also confirmed at Lord's.",
        ],
    ),
    WireArticle(
        title="Spinners earn winter Lions tour call-ups",
        headline_35="YOUNG SPINNERS NAMED FOR LIONS TOUR",
        short_index_35="Young spinners named for Lions tour",
        category="CRICKET",
        paragraphs=[
            "Three uncapped county spinners were included in the England Lions red-ball squad.",
            "Selectors highlighted long first-innings spells during September's run-in.",
        ],
    ),
    WireArticle(
        title="Yorkshire confirm overseas pace signing",
        headline_35="YORKSHIRE SEAL OVERSEAS PACE DEAL",
        short_index_35="Yorkshire seal overseas pace deal",
        category="COUNTY",
        paragraphs=[
            "Headingley members welcomed an early-season overseas fast-bowling signing.",
        ],
    ),
]

FALLBACK_F1: list[WireArticle] = [
    WireArticle(
        title="Silverstone squads begin wind-tunnel correlation runs",
        headline_35="TEAMS BEGIN WINTER TUNNEL RUNS",
        short_index_35="Teams begin winter tunnel runs",
        category="FORMULA 1",
        paragraphs=[
            "British-based Formula 1 teams shifted factory benches onto next season's chassis aero packages.",
            "Engineers focused on kerb ride compliance and front-wing flexing tolerances.",
            "Pre-season shakedown mileage is scheduled ahead of the opening Grand Prix.",
        ],
    ),
    WireArticle(
        title="Junior single-seater calendar adds Brands Hatch",
        headline_35="BRANDS HATCH GP LOOP ON GB3 BILL",
        short_index_35="Brands Hatch GP loop on GB3 bill",
        category="MOTORSPORT",
        paragraphs=[
            "Kent's full Grand Prix circuit will host a double-header round next autumn.",
        ],
    ),
    WireArticle(
        title="Silverstone Classic confirms historic turbo grid",
        headline_35="HISTORIC TURBO CARS FOR SILVERSTONE",
        short_index_35="Historic turbo cars for Silverstone",
        category="MOTORSPORT",
        paragraphs=[
            "1980s ground-effect and turbo cars will demonstrate at Silverstone this summer.",
        ],
    ),
]

FALLBACK_RUGBY: list[WireArticle] = [
    WireArticle(
        title="Home nations assess fitness ahead of Six Nations",
        headline_35="SIX NATIONS SQUADS CHECK FITNESS",
        short_index_35="Six Nations squads check fitness",
        category="RUGBY UNION",
        paragraphs=[
            "Coaches in London, Cardiff, Edinburgh, and Dublin monitored European club weekend workloads.",
            "Tight-five depth proved decisive across heavy winter pitches in the Premiership and URC.",
            "Championship kick-off times were finalised by tournament organisers.",
        ],
    ),
    WireArticle(
        title="Bath hold off late Leicester pack surge",
        headline_35="BATH HOLD OFF LATE TIGERS SURGE",
        short_index_35="Bath hold off late Tigers surge",
        category="PREMIERSHIP",
        paragraphs=[
            "A touchline penalty in the closing minutes sealed victory at the Recreation Ground.",
        ],
    ),
    WireArticle(
        title="Glasgow Warriors claim bonus-point Scotstoun win",
        headline_35="GLASGOW CLAIM BONUS WIN AT SCOTSTOUN",
        short_index_35="Glasgow claim bonus win at Scotstoun",
        category="URC",
        paragraphs=[
            "Four first-half tries kept Glasgow near the top of the United Rugby Championship.",
        ],
    ),
]

FALLBACK_C5_TV: list[tuple[str, str]] = [
    ("06:00", "Milkshake! Children's Strand"),
    ("09:15", "Jeremy Vine"),
    ("11:30", "Storm Huntley"),
    ("12:45", "5 News at Lunchtime"),
    ("14:15", "Film: Afternoon Mystery"),
    ("16:00", " Bargain-Loving Brits"),
    ("17:00", "5 News at 5"),
    ("18:00", "Police Interceptors"),
    ("19:00", "Traffic Cops"),
    ("20:00", "All Creatures Great and Small"),
    ("21:00", "The Yorkshire Vet"),
    ("22:00", "Ben Fogle: New Lives in the Wild"),
]


def _div(colour: Ctrl = Ctrl.MOSAIC_CYAN) -> str:
    return f"{esc(colour)}{esc(Ctrl.SEPARATED_MOSAICS)}" + ("," * 38)


def _fetch_on_this_day(now: datetime, *, offline: bool) -> list[tuple[int, str]]:
    if offline:
        return list(FALLBACK_ON_THIS_DAY)
    url = (
        "https://api.wikimedia.org/feed/v1/wikipedia/en/onthisday/selected/"
        f"{now.month:02d}/{now.day:02d}"
    )
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=8.0) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        raw_events = payload.get("selected") or []
        picked: list[tuple[int, str]] = []
        # Sort chronologically and pick 4 concise historical milestones across eras
        valid = [
            (int(e["year"]), to_ceefax_ascii(str(e.get("text") or "")))
            for e in raw_events
            if isinstance(e.get("year"), int) and e.get("text")
        ]
        valid.sort(key=lambda pair: pair[0])
        if len(valid) >= 4:
            step = max(1, len(valid) // 4)
            indices = [0, step, min(len(valid) - 2, step * 2), len(valid) - 1]
            seen: set[int] = set()
            for i in indices:
                yr, txt = valid[i]
                if i not in seen:
                    seen.add(i)
                    picked.append((yr, txt))
        else:
            picked = valid[:4]
        return picked if len(picked) >= 4 else list(FALLBACK_ON_THIS_DAY)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
        return list(FALLBACK_ON_THIS_DAY)


def _build_p190_almanac(*, offline: bool) -> str:
    now = datetime.now(timezone.utc)
    day_label = now.strftime("%d %B").upper()
    events = _fetch_on_this_day(now, offline=offline)
    div = _div(Ctrl.MOSAIC_BLUE)
    fl = FastextLinks(0x101, 0x154, 0x198, 0x100, 0x8FF, 0x100)

    subs: list[SubpageSpec] = []
    pairs = [events[:2], events[2:4]]
    for idx, grp in enumerate(pairs, start=1):
        rows: dict[int, str] = {
            0: format_header_ol0(0x190),
            1: format_banner_row(
                Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, f"BBC CEEFAX   ALMANAC {day_label} {idx}/2"
            ),
            3: pad_ol_payload(
                f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}ON THIS DAY IN HISTORY"
            ),
            4: " " * 40,
            5: div,
        }
        rr = 7
        for yr, desc in grp:
            rows[rr] = format_coloured_text_row(Ctrl.ALPHA_YELLOW, f"YEAR {yr}:")
            rr += 1
            for line in wrap_ceefax_text(desc, width=38)[:4]:
                if rr >= 20:
                    break
                rows[rr] = format_coloured_text_row(Ctrl.ALPHA_WHITE, line)
                rr += 1
            rr += 1

        rows[20] = format_coloured_text_row(
            Ctrl.ALPHA_CYAN, f"Historical Chronicle   Subpage {idx}/2"
        )
        rows[22] = format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "HEADLINES 101  SCI-TECH 154  TEST 198"
        )
        rows[23] = format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "CEEFAX ALMANAC & ARCHIVE CHRONICLE"
        )
        rows[24] = format_fastext_ol24("News 101", "Sci-Tech", "Test 198", "Main Idx")
        subs.append(SubpageSpec(rows=rows, fastext=fl, cycle_seconds=16))

    return build_tti(
        PageSpec(
            page_number=0x190,
            description="Ceefax Almanac On This Day",
            source_path="P190.tti",
            subpages=subs,
        )
    )


def _build_p198_engineering_test() -> str:
    """BBC Ceefax Engineering Test Page (SAA5050 attributes, G0 UK ROM, mosaics)."""
    swatches_contig = "".join(
        f"{esc(c)}" + ("\x7f" * 4)
        for c in (
            Ctrl.MOSAIC_WHITE,
            Ctrl.MOSAIC_YELLOW,
            Ctrl.MOSAIC_CYAN,
            Ctrl.MOSAIC_GREEN,
            Ctrl.MOSAIC_MAGENTA,
            Ctrl.MOSAIC_RED,
            Ctrl.MOSAIC_BLUE,
        )
    )
    swatches_sep = (
        f"{esc(Ctrl.SEPARATED_MOSAICS)}"
        + "".join(
            f"{esc(c)}" + ("\x7f" * 4)
            for c in (
                Ctrl.MOSAIC_WHITE,
                Ctrl.MOSAIC_YELLOW,
                Ctrl.MOSAIC_CYAN,
                Ctrl.MOSAIC_GREEN,
                Ctrl.MOSAIC_MAGENTA,
                Ctrl.MOSAIC_RED,
                Ctrl.MOSAIC_BLUE,
            )
        )
    )

    rows: dict[int, str] = {
        0: format_header_ol0(0x198),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC R&D   TELETEXT RECEIVER TEST 198"
        ),
        2: pad_ol_payload(swatches_contig),
        3: pad_ol_payload(swatches_sep),
        5: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}SAA5050 DOUBLE-HEIGHT LOCK"
        ),
        6: " " * 40,
        8: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "UK G0 ROM SUBSET (ETS 300 706 RE,0):"
        ),
        9: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_WHITE)}Pound:# Half:\\ Qtr:{{ 3Qtr:}} Div:~"
        ),
        10: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_WHITE)}Arrows:[ ^ ]  Hash:_  Bar:`  Pipe:|"
        ),
        12: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}FLASH TEST:"
            f"{esc(Ctrl.ALPHA_RED)}{esc(Ctrl.FLASH)} 1HZ SYNC "
            f"{esc(Ctrl.STEADY)}{esc(Ctrl.ALPHA_GREEN)}STEADY OK"
        ),
        14: pad_ol_payload(
            f"{esc(Ctrl.MOSAIC_CYAN)}\x7f\x7f{esc(Ctrl.HOLD_MOSAICS)}"
            f"{esc(Ctrl.MOSAIC_YELLOW)}\x7f\x7f{esc(Ctrl.RELEASE_MOSAICS)}"
            f"{esc(Ctrl.ALPHA_WHITE)} HOLD-MOSAIC BRIDGE PASS"
        ),
        16: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}CONCEAL:"
            f"{esc(Ctrl.ALPHA_GREEN)}{esc(Ctrl.CONCEAL)} 6.9375 MBIT/S NRZ OK"
        ),
        18: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "ABCDEFGHIJKLMNOPQRSTUVWXYZ 0123456789"
        ),
        19: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "abcdefghijklmnopqrstuvwxyz !\"$%&'()*+"
        ),
        20: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "Press REVEAL & LVL 2.5 to test modes."
        ),
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "8085 BUS 888  MICRO 700  BBC INFO 695"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "KINGSWOOD WARREN  LINES 17-18/330-331"
        ),
        24: format_fastext_ol24("8085 Lab", "Micro700", "BBC Info", "Main Idx"),
    }

    return build_tti(
        PageSpec(
            page_number=0x198,
            description="BBC Engineering Teletext Receiver Test",
            source_path="P198.tti",
            subpages=[
                SubpageSpec(
                    rows=rows,
                    fastext=FastextLinks(0x888, 0x700, 0x695, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )


def _build_p205_markets() -> str:
    mast = _finance_masthead()
    div = _div(Ctrl.MOSAIC_CYAN)
    rows: dict[int, str] = {
        0: format_header_ol0(0x205),
        **mast,
        4: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "LONDON MARKET INDICATORS & COMMODITIES"
        ),
        5: div,
        6: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "INDEX / BENCHMARK       VALUE     CHG"
        ),
        7: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "FTSE 100 Index        8312.40   +24.8"
        ),
        8: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "FTSE 250 Mid-Cap     20845.10   +61.2"
        ),
        9: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "FTSE All-Share        4548.75   +12.4"
        ),
        10: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "UK 10-Yr Gilt Yield     4.24%   -0.03"
        ),
        11: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Bank of England Rate    4.75%    UNCH"
        ),
        13: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "ENERGY & BULLION (LONDON FIX)"
        ),
        14: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Brent Crude (bbl)      $72.85   +0.40"
        ),
        15: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Gold Bullion (oz)     $2642.50   +8.10"
        ),
        16: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Silver Spot (oz)       $31.15   +0.18"
        ),
        17: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "LME Copper (tonne)    $9085.00  +42.00"
        ),
        19: div,
        20: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "Live Sterling £ FX Rates on page 220."
        ),
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "FINANCE 200   BIZ 201   £ RATES 220"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "BBC CEEFAX CITY & COMMODITIES DESK"
        ),
        24: format_fastext_ol24("Finance", "£ Rates", "Biz News", "Main Idx"),
    }
    return build_tti(
        PageSpec(
            page_number=0x205,
            description="London Market Indicators and Commodities",
            source_path="P205.tti",
            subpages=[
                SubpageSpec(
                    rows=rows,
                    fastext=FastextLinks(0x200, 0x220, 0x201, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )


def _build_extra_sport_page(
    page_dec: int,
    label: str,
    rss_url: str,
    fallbacks: list[WireArticle],
    next_sport_hex: int,
    *,
    offline: bool,
) -> str:
    p_hex = int(str(page_dec), 16)
    mast = _football_masthead(sport_generic=True)
    div = _div(Ctrl.MOSAIC_GREEN)
    stories = (
        list(fallbacks)
        if offline
        else fetch_bbc_rss_articles([rss_url], label, limit=5)
    )
    while len(stories) < 3:
        stories.append(fallbacks[len(stories) % len(fallbacks)])

    lead = stories[0]
    sub1: dict[int, str] = {
        0: format_header_ol0(p_hex),
        **mast,
        4: format_coloured_text_row(Ctrl.ALPHA_YELLOW, f"{label} LEAD STORY (1/2)"),
        5: pad_ol_payload(f"{esc(Ctrl.DOUBLE_HEIGHT)}{lead.headline_35[:36]}"),
        6: " " * 40,
    }
    rr = 8
    for p_idx, para in enumerate(lead.paragraphs[:3]):
        col = Ctrl.ALPHA_WHITE if p_idx == 0 else Ctrl.ALPHA_CYAN
        for line in wrap_ceefax_text(para, width=38):
            if rr >= 21:
                break
            sub1[rr] = format_coloured_text_row(col, line)
            rr += 1
        if rr < 20:
            sub1[rr] = " " * 40
            rr += 1

    sub1[22] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "SPORT 300  FOOTBALL 302  RACING 660"
    )
    sub1[23] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, f"BBC SPORT   {label} WIRE"[:37]
    )
    sub1[24] = format_fastext_ol24("NextSprt", "Sport300", "Football", "Main Idx")

    sub2: dict[int, str] = {
        0: format_header_ol0(p_hex),
        **mast,
        4: format_coloured_text_row(Ctrl.ALPHA_YELLOW, f"{label} HEADLINES & BRIEF (2/2)"),
        5: div,
    }
    rr = 7
    for idx_s, st in enumerate(stories[:4]):
        if rr >= 20:
            break
        sub2[rr] = format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, st.headline_35[:38]
        )
        rr += 1
        summary_line = (st.paragraphs[0] if st.paragraphs else st.short_index_35)
        for line in wrap_ceefax_text(summary_line, width=38)[:2]:
            if rr >= 21:
                break
            sub2[rr] = format_coloured_text_row(
                Ctrl.ALPHA_WHITE if idx_s % 2 == 0 else Ctrl.ALPHA_CYAN, line
            )
            rr += 1
        if rr < 20:
            rr += 1

    sub2[22] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "CRICKET 340   F1 360   RUGBY 370"
    )
    sub2[23] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, f"BBC SPORT   {label} ROUNDUP"[:37]
    )
    sub2[24] = format_fastext_ol24("NextSprt", "Sport300", "Football", "Main Idx")

    fl = FastextLinks(next_sport_hex, 0x300, 0x302, 0x100, 0x8FF, 0x100)
    return build_tti(
        PageSpec(
            page_number=p_hex,
            description=f"BBC Sport {label}",
            source_path=f"P{page_dec}.tti",
            subpages=[
                SubpageSpec(rows=sub1, fastext=fl, cycle_seconds=16),
                SubpageSpec(rows=sub2, fastext=fl, cycle_seconds=16),
            ],
        )
    )


_SEA_ZONES: list[tuple[str, str, float, float]] = [
    ("viking", "VIKING, NORTH UTSIRE, SOUTH UTSIRE", 60.5, 3.0),
    ("forties", "FORTIES, CROMARTY, FORTH, TYNE", 57.5, 1.0),
    ("dogger", "DOGGER, FISHER, GERMAN BIGHT", 54.8, 2.5),
    ("thames", "HUMBER, THAMES, DOVER, WIGHT", 51.2, 1.5),
    ("portland", "PORTLAND, PLYMOUTH, BISCAY, FITZROY", 49.8, -3.5),
    ("irish", "SOLE, LUNDY, FASTNET, IRISH SEA", 53.6, -4.6),
    ("rockall", "SHANNON, ROCKALL, MALIN, HEBRIDES", 57.5, -10.5),
    ("iceland", "BAILEY, FAIR ISLE, FAEROES, SE ICELAND", 63.0, -14.0),
]

_FALLBACK_SEA_REPORTS: list[tuple[str, str, str, int, int, float]] = [
    ("viking", "NW 6 to gale 8. Rough or very rough.", "Wintry showers. Good, occasionally mod", 8, 998, 4.1),
    ("forties", "Westerly 5 to 7, veering NW 6 later.", "Moderate or rough. Squally showers.", 7, 1003, 2.8),
    ("dogger", "SW 5 or 6, becoming cyclonic 4 or 5.", "Moderate. Rain then fair. Good.", 6, 1008, 1.9),
    ("thames", "Westerly 4 or 5, backing SW 5 later.", "Slight or moderate. Mainly fair. Good.", 5, 1014, 1.1),
    ("portland", "SW 5 or 6, occasionally 7 in west.", "Moderate or rough. Occasional drizzle.", 7, 1012, 2.4),
    ("irish", "West 5 or 6, backing SW 6 or 7 later.", "Rough in west. Passing showers. Good.", 7, 1009, 2.2),
    ("rockall", "Westerly gale 8, severe gale 9 Rockall", "Very rough or high. Hail squalls. Mod.", 9, 991, 5.8),
    ("iceland", "Cyclonic 6 to gale 8, N 7 in SE Icelnd", "Rough or very rough. Snow showers.", 8, 976, 5.2),
]


def _beaufort_force(kmh: float) -> int:
    thresholds = (2, 6, 12, 20, 29, 39, 50, 62, 75, 89, 103, 118)
    for b, limit in enumerate(thresholds):
        if kmh < limit:
            return b
    return 12


def _compass_word(deg: float) -> str:
    names = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
    return names[int(((deg % 360.0) + 22.5) // 45.0) % 8]


def _sea_state_text(wave_m: float) -> str:
    if wave_m < 0.5:
        return "Smooth or slight"
    if wave_m < 1.25:
        return "Slight or moderate"
    if wave_m < 2.5:
        return "Moderate or rough"
    if wave_m < 4.0:
        return "Rough or very rough"
    return "Very rough or high"


def _short_sea_state(wave_m: float) -> str:
    if wave_m < 0.5:
        return "Smooth"
    if wave_m < 1.25:
        return "Slight"
    if wave_m < 2.5:
        return "Moderate"
    if wave_m < 4.0:
        return "Rough"
    if wave_m < 6.0:
        return "Very rough"
    return "High"


def _marine_weather_text(wmo_code: int, force: int) -> str:
    if wmo_code in (71, 73, 75):
        return "Snow showers. Mod."
    if wmo_code in (95, 96, 99) or (wmo_code in (80, 81, 82) and force >= 7):
        return "Squally showers."
    if wmo_code in (45, 48):
        return "Fog patches. Poor."
    if wmo_code in (51, 53, 55, 61, 63, 65):
        return "Rain or drizzle."
    if wmo_code in (80, 81, 82):
        return "Passing showers."
    return "Fair. Good vis."


def _fetch_live_shipping_reports(*, offline: bool = False) -> list[tuple[str, str, str, int, int, float]]:
    if offline:
        return list(_FALLBACK_SEA_REPORTS)

    lats = ",".join(f"{lat:.2f}" for _, _, lat, _ in _SEA_ZONES)
    lons = ",".join(f"{lon:.2f}" for _, _, _, lon in _SEA_ZONES)
    f_url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lats}&longitude={lons}"
        "&current=wind_speed_10m,wind_gusts_10m,wind_direction_10m,surface_pressure,weather_code"
        "&timezone=UTC"
    )
    m_url = (
        "https://marine-api.open-meteo.com/v1/marine"
        f"?latitude={lats}&longitude={lons}"
        "&current=wave_height"
    )
    try:
        req_f = urllib.request.Request(f_url, headers={"User-Agent": USER_AGENT})
        req_m = urllib.request.Request(m_url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req_f, timeout=8.0) as rf:
            f_data = json.loads(rf.read().decode("utf-8"))
        with urllib.request.urlopen(req_m, timeout=8.0) as rm:
            m_data = json.loads(rm.read().decode("utf-8"))
        if not isinstance(f_data, list) or len(f_data) != len(_SEA_ZONES):
            return list(_FALLBACK_SEA_REPORTS)
        if not isinstance(m_data, list) or len(m_data) != len(_SEA_ZONES):
            m_data = [{} for _ in _SEA_ZONES]

        out: list[tuple[str, str, str, int, int, float]] = []
        for (key, _, _, _), fd, md in zip(_SEA_ZONES, f_data, m_data):
            cur = fd.get("current", {})
            mcur = md.get("current", {})
            ws = float(cur.get("wind_speed_10m", 25.0))
            wg = float(cur.get("wind_gusts_10m", ws + 8.0))
            wdir = float(cur.get("wind_direction_10m", 225.0))
            pres = round(float(cur.get("surface_pressure", 1010.0)))
            wmo = int(cur.get("weather_code", 2))
            wh = float(mcur.get("wave_height") or 1.5)

            b_min = max(2, _beaufort_force(ws))
            b_max = max(b_min, min(11, _beaufort_force(wg)))
            cdir = _compass_word(wdir)
            if b_max >= 8:
                wind_line = f"{cdir} {b_min} to gale {b_max}, gusts {round(wg)}km/h."
            elif b_max > b_min:
                wind_line = f"{cdir} {b_min} to {b_max}, occ {min(11, b_max + 1)}. {_sea_state_text(wh)}."
            else:
                wind_line = f"{cdir} force {b_min}. {_sea_state_text(wh)}."
            wx_line = f"{_short_sea_state(wh)} ({wh:.1f}m). {_marine_weather_text(wmo, b_max)}"
            out.append((key, wind_line[:39], wx_line[:39], b_max, pres, wh))
        return out
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
        return list(_FALLBACK_SEA_REPORTS)


def _build_p404_shipping_forecast(*, offline: bool = False) -> str:
    """Met Office Shipping Forecast across classic sea areas (2 subpages, Open-Meteo live)."""
    div = _div(Ctrl.MOSAIC_CYAN)
    fl = FastextLinks(0x401, 0x402, 0x430, 0x400, 0x8FF, 0x100)
    reports = _fetch_live_shipping_reports(offline=offline)

    gale_names = [
        _SEA_ZONES[i][1].split(",")[0].strip()
        for i, rep in enumerate(reports)
        if rep[3] >= 8
    ]
    if gale_names:
        warn_line = f"GALE WARNINGS: {' '.join(gale_names[:4])}"[:39]
        warn_col = Ctrl.ALPHA_RED
    else:
        strong = [
            _SEA_ZONES[i][1].split(",")[0].strip()
            for i, rep in enumerate(reports)
            if rep[3] >= 6
        ]
        if strong:
            warn_line = f"STRONG WINDS: {' '.join(strong[:4])}"[:39]
            warn_col = Ctrl.ALPHA_YELLOW
        else:
            warn_line = "NO GALE WARNINGS CURRENTLY IN FORCE"
            warn_col = Ctrl.ALPHA_GREEN

    min_rep = min(zip(_SEA_ZONES, reports), key=lambda pair: pair[1][4])
    low_area = min_rep[0][1].split(",")[-1].strip()
    low_mb = min_rep[1][4]
    sys_kind = "LOW" if low_mb < 1015 else "HIGH"
    synopsis = f"GENERAL SYNOPSIS: {sys_kind} {low_area} {low_mb} MB"[:39]

    sub1: dict[int, str] = {
        0: format_header_ol0(0x404),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "MET OFFICE   SHIPPING FORECAST  1/2"
        ),
        2: format_coloured_text_row(warn_col, warn_line),
        3: div,
    }
    for idx in range(4):
        rr = 4 + idx * 4
        _, title, _, _ = _SEA_ZONES[idx]
        _, wind_line, wx_line, _, _, _ = reports[idx]
        sub1[rr] = format_coloured_text_row(Ctrl.ALPHA_YELLOW, title[:39])
        sub1[rr + 1] = format_coloured_text_row(Ctrl.ALPHA_WHITE, wind_line[:39])
        sub1[rr + 2] = format_coloured_text_row(Ctrl.ALPHA_CYAN, wx_line[:39])
    sub1[20] = format_coloured_text_row(
        Ctrl.ALPHA_YELLOW, "Western & Atlantic areas on 2/2."
    )
    sub1[22] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "UK MAP 401   SUMMARY 402   TRAVEL 430"
    )
    sub1[23] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "MARITIME & OPEN-METEO MARINE LIVE"
    )
    sub1[24] = format_fastext_ol24("UK Map", "Summary", "Travel", "Wthr 400")

    sub2: dict[int, str] = {
        0: format_header_ol0(0x404),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "MET OFFICE   SHIPPING FORECAST  2/2"
        ),
        2: format_coloured_text_row(Ctrl.ALPHA_CYAN, synopsis),
        3: div,
    }
    for idx in range(4):
        rr = 4 + idx * 4
        _, title, _, _ = _SEA_ZONES[4 + idx]
        _, wind_line, wx_line, _, _, _ = reports[4 + idx]
        sub2[rr] = format_coloured_text_row(Ctrl.ALPHA_YELLOW, title[:39])
        sub2[rr + 1] = format_coloured_text_row(Ctrl.ALPHA_WHITE, wind_line[:39])
        sub2[rr + 2] = format_coloured_text_row(Ctrl.ALPHA_CYAN, wx_line[:39])
    sub2[20] = format_coloured_text_row(
        Ctrl.ALPHA_YELLOW, "Radio 4 LW 198 kHz: 00:48 & 05:20."
    )
    sub2[22] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "UK MAP 401   SUMMARY 402   RADIO 640"
    )
    sub2[23] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "MARITIME & OPEN-METEO MARINE LIVE"
    )
    sub2[24] = format_fastext_ol24("UK Map", "Summary", "Travel", "Wthr 400")

    return build_tti(
        PageSpec(
            page_number=0x404,
            description="Met Office Shipping Forecast",
            source_path="P404.tti",
            subpages=[
                SubpageSpec(rows=sub1, fastext=fl, cycle_seconds=18),
                SubpageSpec(rows=sub2, fastext=fl, cycle_seconds=18),
            ],
        )
    )


def _airport_ops_status(weather_by_city: dict | None, city_key: str, default_status: str) -> str:
    if not weather_by_city or city_key not in weather_by_city:
        return default_status
    cw = weather_by_city[city_key]
    cond = cw.condition.lower()
    if "fog" in cond or "mist" in cond:
        return f"FOG ADV ({cw.temp_c}C)"
    if "snow" in cond or cw.temp_c <= 1:
        return f"DE-ICING ({cw.temp_c}C)"
    if cw.wind_kmh >= 40:
        return f"GUSTS {cw.wind_kmh}KM/H"
    if "heavy" in cond or "thunder" in cond:
        return f"WX DELAY {cw.wind_kmh}K"
    return f"ON TIME ({cw.temp_c}C {cw.wind_dir})"


def _build_p440_flights(weather_by_city: dict | None = None) -> str:
    div = _div(Ctrl.MOSAIC_CYAN)
    airports = [
        ("Heathrow T2-T5", "LHR", "london", "ON SCHEDULE"),
        ("London Gatwick", "LGW", "london", "ON SCHEDULE"),
        ("Manchester", "MAN", "manchester", "ON SCHEDULE"),
        ("London Stansted", "STN", "cambridge", "ON SCHEDULE"),
        ("Edinburgh", "EDI", "edinburgh", "DE-ICING CARE"),
        ("Glasgow Intl", "GLA", "edinburgh", "ON SCHEDULE"),
        ("Belfast Intl", "BFS", "belfast", "ON SCHEDULE"),
        ("Cardiff Wales", "CWL", "cardiff", "ON SCHEDULE"),
    ]
    rows: dict[int, str] = {
        0: format_header_ol0(0x440),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   UK FLIGHT CHECK 440"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}UK AIRPORT OPERATIONS"
        ),
        4: " " * 40,
        5: div,
        6: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "AIRPORT          CODE  STATUS"
        ),
    }
    for idx, (name, code, city_key, fallback_st) in enumerate(airports):
        status = _airport_ops_status(weather_by_city, city_key, fallback_st)
        col = Ctrl.ALPHA_WHITE if idx % 2 == 0 else Ctrl.ALPHA_CYAN
        rows[7 + idx] = format_coloured_text_row(
            col, f"{name:<16s} {code}   {status[:14]}"[:39]
        )

    if weather_by_city:
        max_w = max(weather_by_city.values(), key=lambda c: c.wind_kmh)
        min_p = min(weather_by_city.values(), key=lambda c: c.pressure_hpa)
        flow_l1 = f"Peak UK wind: {max_w.label} {max_w.wind_kmh}km/h ({max_w.wind_dir})."[:39]
        flow_l2 = f"Lowest barometer: {min_p.label} {min_p.pressure_hpa}mb."[:39]
    else:
        flow_l1 = "North Atlantic tracks & UK terminal"
        flow_l2 = "control sectors operating normally."

    rows.update({
        16: div,
        17: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "NATS UK AIRSPACE & RUNWAY WX:"
        ),
        18: format_coloured_text_row(Ctrl.ALPHA_WHITE, flow_l1),
        19: format_coloured_text_row(Ctrl.ALPHA_WHITE, flow_l2),
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "RAIL/ROADS 430  SHIPPING 404  MAP 401"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "PASSENGERS: VERIFY WITH CARRIER DESK"
        ),
        24: format_fastext_ol24("Travel", "Shipping", "UK Map", "Wthr 400"),
    })
    return build_tti(
        PageSpec(
            page_number=0x440,
            description="UK Airport Flight Status",
            source_path="P440.tti",
            subpages=[
                SubpageSpec(
                    rows=rows,
                    fastext=FastextLinks(0x430, 0x404, 0x401, 0x400, 0x8FF, 0x100),
                )
            ],
        )
    )


def _fetch_c5_listings(*, offline: bool) -> list[tuple[str, str]]:
    if offline:
        return list(FALLBACK_C5_TV)
    req = urllib.request.Request(TVMAZE_UK_URL, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=8.0) as resp:
            items = json.loads(resp.read().decode("utf-8"))
        progs: list[tuple[str, str]] = []
        for entry in items:
            show = entry.get("show") or {}
            net = ((show.get("network") or {}).get("name") or "").strip()
            if net not in ("Channel 5", "5"):
                continue
            airtime = to_ceefax_ascii(entry.get("airtime") or "20:00")[:5]
            title = to_ceefax_ascii(show.get("name") or "Programme")[:32]
            if all(t != airtime for t, _ in progs):
                progs.append((airtime, title))
        progs.sort(key=lambda p: p[0])
        if len(progs) < 6:
            merged = dict(FALLBACK_C5_TV)
            for t, n in progs:
                merged[t] = n
            progs = sorted(merged.items(), key=lambda p: p[0])
        return progs[:15]
    except (urllib.error.URLError, TimeoutError, ValueError):
        return list(FALLBACK_C5_TV)


def _build_p605_channel5(*, offline: bool) -> str:
    now = datetime.now(timezone.utc)
    day_upper = now.strftime("%A").upper()
    progs = _fetch_c5_listings(offline=offline)
    span = f"{progs[0][0]}-{progs[-1][0]}" if progs else "TODAY"

    rows: dict[int, str] = {
        0: format_header_ol0(0x605),
        1: pad_ol_payload(
            f"{esc(Ctrl.MOSAIC_YELLOW)}|,,,,,,l|4{esc(Ctrl.ALPHA_CYAN)}" + ("`" * 28)
        ),
        2: pad_ol_payload(
            f'{esc(Ctrl.MOSAIC_YELLOW)} " ! j5j=5{esc(Ctrl.MOSAIC_WHITE)} +% j5 {{#3 '
            f"{esc(Ctrl.ALPHA_YELLOW)}{day_upper:>15s}"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.MOSAIC_YELLOW)}    +>!j 5{esc(Ctrl.MOSAIC_WHITE)} x4 j7  .\"7 "
            f"{esc(Ctrl.ALPHA_WHITE)}{span:>14s}"
        ),
        4: pad_ol_payload(
            f"{esc(Ctrl.MOSAIC_YELLOW)}/,,,,,,.-%{esc(Ctrl.ALPHA_CYAN)}" + ("`" * 28)
        ),
    }
    for idx_p, (air, pname) in enumerate(progs[:15]):
        col = Ctrl.ALPHA_YELLOW if "19:00" <= air <= "22:00" else Ctrl.ALPHA_WHITE
        rows[5 + idx_p] = format_coloured_text_row(col, f"{air} {pname.strip()[:32]}")
    rows[21] = format_coloured_text_row(
        Ctrl.ALPHA_CYAN, "888 SUBTITLES WHERE AVAILABLE    1/1"
    )
    rows[22] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "TV GUIDE 600   RADIO 640   FILMS 526"
    )
    rows[23] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "BBC1 601  BBC2 602  ITV1 603  CH4 604"
    )
    rows[24] = format_fastext_ol24("BBC1", "CH4 604", "Radio", "TV Index")
    return build_tti(
        PageSpec(
            page_number=0x605,
            description="Channel 5 Television Listings",
            source_path="P605.tti",
            subpages=[
                SubpageSpec(
                    rows=rows,
                    fastext=FastextLinks(0x601, 0x604, 0x640, 0x600, 0x8FF, 0x100),
                )
            ],
        )
    )


def _build_p650_community() -> str:
    """BBC Ceefax 650 'Read Hear' Community & Accessibility Services."""
    div = _div(Ctrl.MOSAIC_CYAN)
    rows: dict[int, str] = {
        0: format_header_ol0(0x650),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   READ HEAR & ACCESS 650"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}SUBTITLING & ACCESS GUIDE"
        ),
        4: " " * 40,
        5: div,
        7: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "CEEFAX PAGE 888 SUBTITLES:"
        ),
        8: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "BBC Television pioneered pre-recorded"
        ),
        9: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "and live Palantype speech-to-teletext"
        ),
        10: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "captions on Page 888 from 1979."
        ),
        12: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "IN-VISION SIGNING & AUDIO NOTES:"
        ),
        13: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "* See Hear Magazine: BBC2 Wednesdays"
        ),
        14: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "* In Touch Bulletin: Radio 4 Tuesdays"
        ),
        16: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "VIEWER ACCESSIBILITY CONTROLS:"
        ),
        17: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Use MIX on the remote for transparent"
        ),
        18: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "in-vision overlay; P150 for boxed mode"
        ),
        20: div,
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "888 TRIBUTE   BBC INFO 695   TV 600"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "BBC COMMUNITY & ACCESSIBILITY UNIT"
        ),
        24: format_fastext_ol24("888 Page", "BBC Info", "TV 600", "Main Idx"),
    }
    return build_tti(
        PageSpec(
            page_number=0x650,
            description="Read Hear Community and Access Guide",
            source_path="P650.tti",
            subpages=[
                SubpageSpec(
                    rows=rows,
                    fastext=FastextLinks(0x888, 0x695, 0x600, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )


def _build_p660_racing() -> str:
    """BBC Ceefax 660 Horse Racing Cards, Going & Results (with UK G0 fractions)."""
    div = _div(Ctrl.MOSAIC_GREEN)
    fl = FastextLinks(0x300, 0x316, 0x340, 0x100, 0x8FF, 0x100)

    sub1: dict[int, str] = {
        0: format_header_ol0(0x660),
        1: format_banner_row(
            Ctrl.ALPHA_GREEN, Ctrl.ALPHA_BLACK, "BBC CEEFAX   RACING CARDS & GOING 1/2"
        ),
        2: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "CHELTENHAM - GOING: GOOD TO SOFT"
        ),
        3: div,
        4: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "14:25 DECEMBER GOLD HANDICAP (2m 4½f)"
        ),
        6: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "1 STAGE STAR (IRE)     12-0   7-2"
        ),
        7: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "2 GA LAW (FR)          11-9   9-2"
        ),
        8: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "3 IL RIDOTO (FR)       11-2   4-1JF"
        ),
        9: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "4 FUGITIF (FR)         11-4   4-1JF"
        ),
        10: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "5 JAMES DU BERLAIS     11-6   8-1"
        ),
        11: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "6 MADARA (FR)          10-9  10-1"
        ),
        13: div,
        14: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "OTHER UK MEETINGS & INSPECTIONS:"
        ),
        15: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "DONCASTER: Good to Soft (Soft in plcs)"
        ),
        16: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "KELSO:     Soft (Frost covers lifted)"
        ),
        17: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "WOLVERHAMPTON (AW): Standard"
        ),
        19: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "Latest Results & Distances on 2/2."
        ),
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "SPORT 300  SCORES 316  CRICKET 340"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "CEEFAX RACING   PRESS ASSOC. DATA"
        ),
        24: format_fastext_ol24("Sport300", "Scores", "Cricket", "Main Idx"),
    }

    sub2: dict[int, str] = {
        0: format_header_ol0(0x660),
        1: format_banner_row(
            Ctrl.ALPHA_GREEN, Ctrl.ALPHA_BLACK, "BBC CEEFAX   RACING RESULTS 660   2/2"
        ),
        2: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "LATEST NATIONAL HUNT RESULTS"
        ),
        3: div,
        5: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "13:15 CHELTENHAM NOVICES' HURDLE (2m½f)"
        ),
        6: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "1st POTTERS CHARM       11-4F"
        ),
        7: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "2nd VALGRAND             4-1"
        ),
        8: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "3rd GALE MAHLER          9-1"
        ),
        9: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "8 ran. Won by 2¼L, 1¾L. Tote £3.70."
        ),
        11: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "13:50 CHELTENHAM MARES' CHASE (2m 4½f)"
        ),
        12: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "1st LIMERICK LACE        3-1"
        ),
        13: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "2nd BRIDES HILL          7-2"
        ),
        14: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "3rd MARSH WREN          12-1"
        ),
        15: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "7 ran. Won by ½L, 3¼L. Non-runners: 0."
        ),
        18: div,
        19: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Feature Handicap Card on subpage 1/2."
        ),
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "SPORT 300  SCORES 316  CRICKET 340"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "CEEFAX RACING   PRESS ASSOC. DATA"
        ),
        24: format_fastext_ol24("Sport300", "Scores", "Cricket", "Main Idx"),
    }

    return build_tti(
        PageSpec(
            page_number=0x660,
            description="Horse Racing Cards and Results",
            source_path="P660.tti",
            subpages=[
                SubpageSpec(rows=sub1, fastext=fl, cycle_seconds=16),
                SubpageSpec(rows=sub2, fastext=fl, cycle_seconds=16),
            ],
        )
    )


def _build_p695_bbc_info() -> str:
    div = _div(Ctrl.MOSAIC_BLUE)
    fl = FastextLinks(0x198, 0x700, 0x888, 0x100, 0x8FF, 0x100)
    sub1: dict[int, str] = {
        0: format_header_ol0(0x695),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC INFORMATION & ENGINEERING 695 1/2"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}ABOUT CEEFAX (1974 - 2012)"
        ),
        4: " " * 40,
        5: div,
        6: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Ceefax ('See Facts'), the world's"
        ),
        7: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "first broadcast teletext service,"
        ),
        8: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "went live on 23 September 1974 and"
        ),
        9: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "closed in Northern Ireland on"
        ),
        10: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "23 October 2012 after 38 years."
        ),
        12: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "TRANSMITTER & VBIT2 COMPATIBILITY:"
        ),
        13: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Every page in this carousel is stored"
        ),
        14: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "as pure 7-bit VBIT2 .tti packets ready"
        ),
        15: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "for Raspberry Pi PAL VBI insertion."
        ),
        17: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "ENGINEERING & DATA SOURCES:"
        ),
        18: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Receiver Test 198   Telesoftware 700"
        ),
        19: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "8085 Lab 888  Data Sources: Subpage 2/2"
        ),
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "TEST 198   MICRO 700   8085 LAB 888"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "BBC ENGINEERING INFORMATION DEPT."
        ),
        24: format_fastext_ol24("Test 198", "Micro700", "8085 Lab", "Main Idx"),
    }
    sub2: dict[int, str] = {
        0: format_header_ol0(0x695),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   DATA SOURCES LIST    2/2"
        ),
        2: div,
        3: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "LIVE FEEDS & PUBLIC APIS:"
        ),
        4: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "News/Sport/Ent 100-526: BBC RSS feeds"
        ),
        5: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Football Scores/Tables 316/324: ESPN"
        ),
        6: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Weather/Ski/Marine 401-420: Open-Meteo"
        ),
        7: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Floods 430: UK Env Agency   FX 220: ECB"
        ),
        8: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Charts 528: Apple Music  TV 600: TVMaze"
        ),
        9: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "On This Day 190: Wikimedia API"
        ),
        11: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "AI, RELAYS & EDITORIAL PAGES:"
        ),
        12: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Lead Copy/Stars 104-109/550: xAI Grok"
        ),
        13: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Browser Sync: rss2json/jina/allorigins"
        ),
        14: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Local AI Mode: Chrome Gemini Nano"
        ),
        15: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "FTSE 205/Pools 339/Lotto 555/Racing 660"
        ),
        16: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "/Fun 540-590/Basic 701: Editorial/Demo"
        ),
        18: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "CREDITS: Bedstead CC0; VBIT2; P401 map"
        ),
        19: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "P Kwan & NJ Dane (MIT); CH2-4 WS relays"
        ),
        20: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Click 'Information sources' below TV."
        ),
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "TEST 198   MICRO 700   8085 LAB 888"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "CEEFAX 100 DATA PROVENANCE BULLETIN"
        ),
        24: format_fastext_ol24("Test 198", "Micro700", "8085 Lab", "Main Idx"),
    }
    return build_tti(
        PageSpec(
            page_number=0x695,
            description="BBC Information and Ceefax Data Sources",
            source_path="P695.tti",
            subpages=[
                SubpageSpec(rows=sub1, fastext=fl, cycle_seconds=18),
                SubpageSpec(rows=sub2, fastext=fl, cycle_seconds=18),
            ],
        )
    )


def _build_p700_telesoftware_index() -> str:
    """Magazine 7 BBC Microcomputer Telesoftware Service (1983-1989)."""
    div = _div(Ctrl.MOSAIC_RED)
    rows: dict[int, str] = {
        0: format_header_ol0(0x700, service="CEEFAX 2"),
        1: format_banner_row(
            Ctrl.ALPHA_RED, Ctrl.ALPHA_YELLOW, "BBC MICRO   TELESOFTWARE INDEX 700"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}MAGAZINE 7 TELESOFTWARE"
        ),
        4: " " * 40,
        5: div,
        6: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "From 1983 to 1989 BBC Ceefax broadcast"
        ),
        7: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "computer programs free over the air to"
        ),
        8: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Acorn BBC Micros fitted with the"
        ),
        9: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Cheese Wedge Teletext Adapter."
        ),
        11: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "THIS WEEK'S DOWNLOAD CAROUSEL:"
        ),
        12: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "701  CEEFAX.BAS  MODE 7 Banner & Chime"
        ),
        13: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "527  8-Bit Retro & Homebrew Reviews"
        ),
        14: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "888  Intel 8085A 960-Byte VRAM Routine"
        ),
        16: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "BBC BASIC ATS ROM COMMANDS:"
        ),
        17: format_coloured_text_row(
            Ctrl.ALPHA_GREEN, " >*TELETEXT     >*CAT"
        ),
        18: format_coloured_text_row(
            Ctrl.ALPHA_GREEN, ' >CHAIN "CEEFAX1"'
        ),
        20: div,
        22: format_banner_row(
            Ctrl.ALPHA_RED, Ctrl.ALPHA_YELLOW, "DOWNLOAD 701  GAMES 527  8085 LAB 888"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "BBC COMPUTER LITERACY PROJECT 1983"
        ),
        24: format_fastext_ol24("Prog 701", "Games527", "8085 Lab", "Main Idx"),
    }
    return build_tti(
        PageSpec(
            page_number=0x700,
            description="BBC Micro Telesoftware Index",
            source_path="P700.tti",
            subpages=[
                SubpageSpec(
                    rows=rows,
                    fastext=FastextLinks(0x701, 0x527, 0x888, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )


_BBC_BASIC_II_TOKENS: list[tuple[str, int]] = [
    ("PRINT", 0xF1),
    ("SOUND", 0xD4),
    ("MODE", 0xEB),
    ("NEXT", 0xED),
    ("READ", 0xF3),
    ("DATA", 0xDC),
    ("THEN", 0x8C),
    ("CHR$", 0xBD),
    ("VDU", 0xEF),
    ("FOR", 0xE3),
    ("TO", 0xB8),
    ("IF", 0xE7),
]

_P701_PROGRAM_LINES: list[tuple[int, str]] = [
    (10, "MODE 7:VDU 23,1,0;0;0;0;"),
    (20, "FOR R%=1 TO 2"),
    (30, 'PRINT CHR$(131);CHR$(141);"BBC ";'),
    (40, 'PRINT "CEEFAX MODE 7 LIVE"'),
    (50, "NEXT R%"),
    (60, "FOR I%=1 TO 4:READ P%"),
    (70, "SOUND 1,-12,P%,6:NEXT I%"),
    (80, "DATA 100,120,148,168"),
]


def _encode_bbc_basic_ii(lines: list[tuple[int, str]]) -> bytes:
    """Encode BBC BASIC II source lines into authentic Acorn 6502 tokenized binary."""
    buf = bytearray()
    for line_num, stmt in lines:
        body = bytearray()
        i = 0
        in_quote = False
        in_data = False
        while i < len(stmt):
            ch = stmt[i]
            if ch == '"':
                in_quote = not in_quote
                body.append(ord(ch))
                i += 1
                continue
            if not in_quote and not in_data:
                matched = False
                for kw, tok in _BBC_BASIC_II_TOKENS:
                    if stmt.startswith(kw, i):
                        # Avoid splitting an identifier like R% or PRINTX
                        after = i + len(kw)
                        if after < len(stmt) and stmt[after].isalnum() and kw != "CHR$":
                            continue
                        body.append(tok)
                        i = after
                        if kw == "DATA":
                            in_data = True
                        matched = True
                        break
                if matched:
                    continue
            body.append(ord(ch))
            i += 1
        line_len = 4 + len(body)
        buf.extend([0x0D, (line_num >> 8) & 0xFF, line_num & 0xFF, line_len])
        buf.extend(body)
    buf.extend([0x0D, 0xFF])
    return bytes(buf)


def _ccitt_crc16(data: bytes) -> int:
    """Compute CCITT-16 (poly 0x1021, init 0x0000) used by Acorn telesoftware blocks."""
    crc = 0x0000
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def _build_p701_telesoftware_block() -> str:
    """P701: Subpage 1 = BBC BASIC II listing; Subpage 2 = real tokenized |A..|Z block + CRC."""
    div = _div(Ctrl.MOSAIC_RED)
    fl = FastextLinks(0x700, 0x888, 0x198, 0x100, 0x8FF, 0x100)

    sub1: dict[int, str] = {
        0: format_header_ol0(0x701, service="CEEFAX 2"),
        1: format_banner_row(
            Ctrl.ALPHA_RED, Ctrl.ALPHA_YELLOW, "TELESOFTWARE 701  BBC BASIC LIST  1/2"
        ),
        3: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "PROGRAM: CEEFAX1 (BBC B 32K / MODE 7)"
        ),
        4: div,
    }
    for idx_l, (ln, txt) in enumerate(_P701_PROGRAM_LINES):
        sub1[6 + idx_l] = format_coloured_text_row(
            Ctrl.ALPHA_GREEN, f" {ln} {txt}"[:39]
        )
    sub1.update({
        15: div,
        16: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "CHR$(141) triggers SAA5050 double"
        ),
        17: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "height on Acorn's IC15 video ULA/ROM."
        ),
        19: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "Tokenized |A block + CRC-16 on 2/2."
        ),
        22: format_banner_row(
            Ctrl.ALPHA_RED, Ctrl.ALPHA_YELLOW, "INDEX 700   8085 LAB 888   TEST 198"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "ACORN ANFS / ATS TELESOFTWARE FORMAT"
        ),
        24: format_fastext_ol24("Index700", "8085 Lab", "Test 198", "Main Idx"),
    })

    tokenized = _encode_bbc_basic_ii(_P701_PROGRAM_LINES)
    crc_hex = f"{_ccitt_crc16(tokenized):04X}"
    hex_str = tokenized.hex().upper()
    # Chunk all bytes at 36 hex chars/row (<=39 cols with colour byte, <=10 rows max)
    hex_chunks = [hex_str[i : i + 36] for i in range(0, len(hex_str), 36)]

    sub2: dict[int, str] = {
        0: format_header_ol0(0x701, service="CEEFAX 2"),
        1: format_banner_row(
            Ctrl.ALPHA_RED, Ctrl.ALPHA_YELLOW, "TELESOFTWARE 701  DATA BLOCK 01  2/2"
        ),
        2: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, f" protocol:BBC-TS-1983  bytes:{len(tokenized)}"
        ),
        4: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "|ACEEFAX1|01|01|L0E00|E0E00|"
        ),
    }
    rr = 5
    for chunk in hex_chunks[:10]:
        sub2[rr] = format_coloured_text_row(Ctrl.ALPHA_GREEN, chunk)
        rr += 1
    sub2[rr] = format_coloured_text_row(
        Ctrl.ALPHA_WHITE, f"|Z|CRC={crc_hex}|EOF|"
    )
    sub2.update({
        16: div,
        17: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "6502 BBC BASIC II tokenized bytecode"
        ),
        18: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, f"with CCITT-16 checksum (|Z|CRC={crc_hex})."
        ),
        20: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Source listing 1/2 - save via viewer."
        ),
        22: format_banner_row(
            Ctrl.ALPHA_RED, Ctrl.ALPHA_YELLOW, "INDEX 700   8085 LAB 888   TEST 198"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "ACORN ANFS / ATS TELESOFTWARE FORMAT"
        ),
        24: format_fastext_ol24("Index700", "8085 Lab", "Test 198", "Main Idx"),
    })

    return build_tti(
        PageSpec(
            page_number=0x701,
            description="BBC Micro Telesoftware Broadcast Frame",
            source_path="P701.tti",
            subpages=[
                SubpageSpec(rows=sub1, fastext=fl, cycle_seconds=18),
                SubpageSpec(rows=sub2, fastext=fl, cycle_seconds=18),
            ],
        )
    )


def build_heritage_pages(
    *, offline: bool = False, weather_by_city: dict | None = None
) -> dict[str, str]:
    """Build all historic sections across Magazines 1, 2, 3, 4, 6, and 7."""
    return {
        "P190.tti": _build_p190_almanac(offline=offline),
        "P198.tti": _build_p198_engineering_test(),
        "P205.tti": _build_p205_markets(),
        "P340.tti": _build_extra_sport_page(
            340, "CRICKET", BBC_CRICKET_RSS, FALLBACK_CRICKET, 0x360, offline=offline
        ),
        "P360.tti": _build_extra_sport_page(
            360, "FORMULA 1", BBC_F1_RSS, FALLBACK_F1, 0x370, offline=offline
        ),
        "P370.tti": _build_extra_sport_page(
            370, "RUGBY UNION", BBC_RUGBY_RSS, FALLBACK_RUGBY, 0x660, offline=offline
        ),
        "P404.tti": _build_p404_shipping_forecast(offline=offline),
        "P440.tti": _build_p440_flights(weather_by_city=weather_by_city),
        "P605.tti": _build_p605_channel5(offline=offline),
        "P650.tti": _build_p650_community(),
        "P660.tti": _build_p660_racing(),
        "P695.tti": _build_p695_bbc_info(),
        "P700.tti": _build_p700_telesoftware_index(),
        "P701.tti": _build_p701_telesoftware_block(),
    }
