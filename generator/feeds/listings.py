"""Ceefax Travel (430), Entertainment/Lottery (500-555), and Live UK TV/Radio (600-640)."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import urllib.error
import urllib.request

from generator.feeds.news import build_story_page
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
)

BBC_ENT_RSS = "https://feeds.bbci.co.uk/news/entertainment_and_arts/rss.xml"
TVMAZE_UK_URL = "https://api.tvmaze.com/schedule?country=GB"
EA_FLOODS_URL = "https://environment.data.gov.uk/flood-monitoring/id/floods"


def _fetch_ea_flood_lines(*, offline: bool = False) -> tuple[str, str]:
    """Fetch live England flood warnings/alerts summary from Environment Agency API."""
    if offline:
        return (
            "EA FLOOD WATCH: Standard seasonal watch",
            "River catchments & coasts open cleanly.",
        )
    req = urllib.request.Request(EA_FLOODS_URL, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=8.0) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        items = payload.get("items") or []
        active = [
            it for it in items if int(it.get("severityLevel", 4)) in (1, 2, 3)
        ]
        severe = sum(1 for it in active if int(it.get("severityLevel", 4)) <= 2)
        if not active:
            return (
                "EA FLOOD WATCH: 0 active warnings live",
                "Catchments and coastal defences clear.",
            )
        top = active[0]
        area = to_ceefax_ascii(str(top.get("eaAreaName") or top.get("eaRegionName") or "UK"))
        desc = to_ceefax_ascii(str(top.get("description") or "Low-lying paths"))
        l1 = f"EA FLOODS LIVE: {len(active)} active ({severe} warn)"[:39]
        l2 = f"{area}: {desc}"[:39]
        return (l1, l2)
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError):
        return (
            "EA FLOOD WATCH: Standard seasonal watch",
            "Check local catchment alerts if wet.",
        )

FALLBACK_ENT: list[WireArticle] = [
    WireArticle(
        title="West End winter season sets box-office record",
        headline_35="WEST END WINTER BOX-OFFICE RECORD",
        short_index_35="West End winter box-office record",
        category="ARTS",
        paragraphs=[
            "London theatres reported record advance bookings for December repertory and pantomime runs.",
            "Regional touring houses in Manchester, Edinburgh, and Cardiff also saw strong matinee demand.",
            "Producers credited family ticket schemes for first-time theatregoers.",
        ],
    ),
    WireArticle(
        title="BBC Symphony announces New Year concert bill",
        headline_35="BBC SYMPHONY UNVEILS WINTER BILL",
        short_index_35="BBC Symphony unveils winter bill",
        category="MUSIC",
        paragraphs=[
            "The BBC Symphony Orchestra will perform works by Vaughan Williams and Britten at the Barbican.",
            "Every concert in the winter series will be broadcast live on BBC Radio 3.",
            "Student standby tickets remain priced at £8 on the evening.",
        ],
    ),
    WireArticle(
        title="British independent film tops festival jury poll",
        headline_35="BRITISH INDIE TOPS FESTIVAL POLL",
        short_index_35="British indie tops festival poll",
        category="FILM",
        paragraphs=[
            "A low-budget Yorkshire coastal drama won best screenplay at this week's European showcase.",
            "Cinema release across forty independent UK screens begins next Friday.",
            "Full reviews appear on Ceefax Film page 526.",
        ],
    ),
]

FALLBACK_TV: dict[str, list[tuple[str, str]]] = {
    "BBC1": [
        ("06:00", "Breakfast"),
        ("09:00", "Sunday with Laura Kuenssberg"),
        ("10:00", "Politics England"),
        ("12:15", "Bargain Hunt"),
        ("13:00", "BBC News; Weather"),
        ("13:15", "Songs of Praise"),
        ("16:05", "Points of View"),
        ("18:00", "BBC News; Regional News"),
        ("18:30", "Countryfile"),
        ("19:30", "Strictly Come Dancing Results"),
        ("20:15", "Antiques Roadshow"),
        ("21:00", " Drama: Wolf Hall"),
        ("22:00", "BBC News at Ten"),
        ("22:30", "Match of the Day 2"),
    ],
    "BBC2": [
        ("09:00", "Gardeners' World Compilation"),
        ("10:30", "Saturday Kitchen Best Bites"),
        ("12:00", "rick Stein's Cornwall"),
        ("13:30", "Live Snooker: UK Championship"),
        ("17:15", "Flog It"),
        ("18:00", "Celebrity Mastermind"),
        ("18:30", " Coast"),
        ("19:00", "Live Snooker: Evening Session"),
        ("22:00", "QI XL"),
        ("22:45", "Film: The Ladykillers"),
    ],
    "ITV1": [
        ("09:25", "ITV News"),
        ("09:30", "Love Your Weekend"),
        ("11:30", "James Martin's Sunday"),
        ("13:35", "ITV Lunchtime News"),
        ("14:00", "Film: Classic Matinee"),
        ("16:30", "Tipping Point"),
        ("17:30", "The Chase: Celebrity Special"),
        ("18:30", "ITV Evening News"),
        ("19:00", " wheel of Fortune"),
        ("20:00", " Midsomer Murders"),
        ("22:00", "ITV News at Ten"),
    ],
    "C4": [
        ("09:30", "Sunday Brunch"),
        ("12:30", "The Simpsons"),
        ("14:00", "Four in a Bed"),
        ("16:35", "Channel 4 News"),
        ("17:05", "Time Team Special"),
        ("18:00", "escape to the Chateau"),
        ("19:00", "Great Canal Journeys"),
        ("20:00", "Grand Designs"),
        ("21:00", "Gogglebox"),
        ("22:05", "8 Out of 10 Cats Does Countdown"),
    ],
}


def _tv_channel_masthead(chan: str, day_name: str, span: str) -> dict[int, str]:
    """Authentic 4-row BBC Ceefax TV Listings mosaic header from Nathan Dane's listings.php."""
    chan_sixels = {
        "BBC1": (" {% {% +%( ", " z5 z5 z5` 0"),
        "BBC2": (" {% {% +%bs", " z5 z5 z5jup"),
        "ITV1": (" j5# #j5   ", "oz%   \"m'   "),
        "C4":   (" +% p0  h4 ", " x4 j5 #k7  "),
    }
    s2, s3 = chan_sixels.get(chan, chan_sixels["BBC1"])
    return {
        1: pad_ol_payload(
            f"{esc(Ctrl.MOSAIC_YELLOW)}|,,,,,,l|4{esc(Ctrl.ALPHA_CYAN)}" + ("`" * 28)
        ),
        2: pad_ol_payload(
            f'{esc(Ctrl.MOSAIC_YELLOW)} " ! j5j=5{esc(Ctrl.MOSAIC_WHITE)}{s2[:11]:<11s}'
            f"{esc(Ctrl.ALPHA_YELLOW)}{day_name:>15s}"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.MOSAIC_YELLOW)}    +>!j 5{esc(Ctrl.MOSAIC_WHITE)}{s3[:12]:<12s}"
            f"{esc(Ctrl.ALPHA_WHITE)}{span:>14s}"
        ),
        4: pad_ol_payload(
            f"{esc(Ctrl.MOSAIC_YELLOW)}/,,,,,,.-%{esc(Ctrl.ALPHA_CYAN)}" + ("`" * 28)
        ),
    }


def fetch_uk_tv_listings(*, offline: bool = False) -> dict[str, list[tuple[str, str]]]:
    if offline:
        return {k: list(v) for k, v in FALLBACK_TV.items()}
    req = urllib.request.Request(TVMAZE_UK_URL, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=8.0) as resp:
            items = json.loads(resp.read().decode("utf-8"))
        by_chan: dict[str, list[tuple[str, str]]] = {
            "BBC1": [],
            "BBC2": [],
            "ITV1": [],
            "C4": [],
        }
        net_map = {
            "BBC One": "BBC1",
            "BBC Two": "BBC2",
            "ITV1": "ITV1",
            "ITV": "ITV1",
            "Channel 4": "C4",
        }
        for entry in items:
            show = entry.get("show") or {}
            net = ((show.get("network") or {}).get("name") or "").strip()
            key = net_map.get(net)
            if not key:
                continue
            airtime = to_ceefax_ascii(entry.get("airtime") or "20:00")[:5]
            title = to_ceefax_ascii(show.get("name") or "Programme")
            ep = to_ceefax_ascii(entry.get("name") or "")
            label = f"{title}: {ep}" if ep and not ep.lower().startswith("episode") else title
            if all(existing_t != airtime for existing_t, _ in by_chan[key]):
                by_chan[key].append((airtime, label[:32]))

        # Fill any channel with fewer than 5 daytime/evening listings from realistic schedule
        for k in by_chan:
            by_chan[k].sort(key=lambda pair: pair[0])
            if len(by_chan[k]) < 5:
                merged = dict(FALLBACK_TV[k])
                for t, name in by_chan[k]:
                    merged[t] = name
                by_chan[k] = sorted(merged.items(), key=lambda p: p[0])
        return by_chan
    except (urllib.error.URLError, TimeoutError, ValueError):
        return {k: list(v) for k, v in FALLBACK_TV.items()}


def build_travel_ent_tv_pages(*, offline: bool = False) -> dict[str, str]:
    out: dict[str, str] = {}
    now = datetime.now(timezone.utc)
    day_upper = now.strftime("%A").upper()

    ea_l1, ea_l2 = _fetch_ea_flood_lines(offline=offline)

    # --- P430 UK Travel News (Rail, Trunk Roads, Airports) ---
    div_cyan = f"{esc(Ctrl.MOSAIC_CYAN)}{esc(Ctrl.SEPARATED_MOSAICS)}" + ("," * 38)
    p430_rows: dict[int, str] = {
        0: format_header_ol0(0x430),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   UK TRAVEL BULLETIN 430"
        ),
        2: div_cyan,
        3: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "NATIONAL RAILWAYS"),
        4: format_coloured_text_row(Ctrl.ALPHA_WHITE, "East Coast & West Coast Main Lines:"),
        5: format_coloured_text_row(Ctrl.ALPHA_CYAN, "Good service; winter leaf-fall timings"),
        6: format_coloured_text_row(Ctrl.ALPHA_CYAN, "apply on exposed northern gradients."),
        8: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "STRATEGIC ROAD NETWORK"),
        9: format_coloured_text_row(Ctrl.ALPHA_WHITE, "M25 / M1 / M6 / M4 / A9 corridors:"),
        10: format_coloured_text_row(Ctrl.ALPHA_CYAN, "Advisory crosswind matrix signs active"),
        11: format_coloured_text_row(Ctrl.ALPHA_CYAN, "on Forth, Severn, and Humber bridges."),
        13: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "UK AIRPORTS & FERRIES"),
        14: format_coloured_text_row(Ctrl.ALPHA_WHITE, "Heathrow, Gatwick, Manchester, Edin:"),
        15: format_coloured_text_row(Ctrl.ALPHA_CYAN, "Departures operating to schedule; check"),
        16: format_coloured_text_row(Ctrl.ALPHA_CYAN, "CalMac & NorthLink swells on West Coast"),
        17: format_coloured_text_row(Ctrl.ALPHA_YELLOW, ea_l1),
        18: format_coloured_text_row(Ctrl.ALPHA_WHITE, ea_l2),
        19: div_cyan,
        20: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "UK Map 401  Shipping 404  Flights 440"),
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "MAP 401  SHIPPING 404  FLIGHTS 440"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "CEEFAX TRAVEL   AA / NATIONAL RAIL"
        ),
        24: format_fastext_ol24("UK Map", "Outlook", "Regions", "Main Index"),
    }
    out["P430.tti"] = build_tti(
        PageSpec(
            page_number=0x430,
            description="UK Travel News",
            source_path="P430.tti",
            subpages=[
                SubpageSpec(
                    rows=p430_rows,
                    fastext=FastextLinks(0x401, 0x402, 0x160, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )

    # --- P500..P503, P526, P555 Entertainment, Film & Lottery ---
    ent = (
        list(FALLBACK_ENT)
        if offline
        else fetch_bbc_rss_articles([BBC_ENT_RSS], "ARTS & ENT", limit=4)
    )
    while len(ent) < 3:
        ent.append(FALLBACK_ENT[len(ent)])

    div_mag = f"{esc(Ctrl.MOSAIC_MAGENTA)}{esc(Ctrl.SEPARATED_MOSAICS)}" + ("," * 38)
    p500_rows: dict[int, str] = {
        0: format_header_ol0(0x500),
        1: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   ENTERTAINMENT & ARTS 500"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.DOUBLE_HEIGHT)}{ent[0].headline_35:<35s}{esc(Ctrl.ALPHA_YELLOW)}501"
        ),
        4: " " * 40,
        5: div_mag,
        7: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_WHITE)}{ent[1].short_index_35:<35s}{esc(Ctrl.ALPHA_YELLOW)}502"
        ),
        9: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_WHITE)}{ent[2].short_index_35:<35s}{esc(Ctrl.ALPHA_YELLOW)}503"
        ),
        10: div_mag,
        11: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "LETTERS .... 506   FILMS ...... 526"),
        12: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "VIDEO GAMES  527   TOP 40 ..... 528"),
        13: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "CEEFAX MUSIC 535   QUIZ GAME .. 540"),
        14: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "JOKES/PUNS . 546   HOROSCOPES . 550"),
        15: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "LOTTERY .... 555   RECIPES .... 558"),
        16: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "ART GALLERY  560   CHESS ...... 568"),
        17: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "NEWSROUND .. 570   ITV/C4 TEXT  571"),
        18: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "GARDENING .. 559   FLIPBOOK ... 561"),
        19: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "SIGN INDEX . 551   ZINE / SOAP  589"),
        20: div_mag,
        22: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "QUIZ 540  JOKES 546  ART 560  STARS 550"[:37]
        ),
        23: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_WHITE, "CEEFAX ARTS, GAMES & FUN PALACE"
        ),
        24: format_fastext_ol24("Quiz 540", "Jokes 546", "Art 560", "Stars 550"[:10]),
    }
    out["P500.tti"] = build_tti(
        PageSpec(
            page_number=0x500,
            description="Entertainment and Arts Index",
            source_path="P500.tti",
            subpages=[
                SubpageSpec(
                    rows=p500_rows,
                    fastext=FastextLinks(0x540, 0x546, 0x560, 0x550, 0x8FF, 0x100),
                )
            ],
        )
    )

    for i, st in enumerate(ent[:3]):
        p_dec = 501 + i
        nxt = 501 + ((i + 1) % 3)
        out[f"P{p_dec}.tti"] = build_story_page(p_dec, st, nxt)

    # P526 Film Reviews & Screen Guide
    out["P526.tti"] = build_story_page(526, ent[-1], 501)

    # P555 National Lottery Draw Check (seeded weekly draw + REVEAL bonus ball!)
    seed = hashlib.sha256(now.strftime("%Y-W%W").encode("ascii")).digest()
    balls: list[int] = []
    idx_b = 0
    while len(balls) < 7:
        cand = (seed[idx_b % len(seed)] + idx_b * 11) % 59 + 1
        if cand not in balls:
            balls.append(cand)
        idx_b += 1
    main_six = sorted(balls[:6])
    bonus = balls[6]
    balls_str = "  ".join(f"{b:02d}" for b in main_six)

    p555_rows: dict[int, str] = {
        0: format_header_ol0(0x555),
        1: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   NATIONAL LOTTERY 555"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}SATURDAY LOTTO DRAW CHECK"
        ),
        4: " " * 40,
        6: div_mag,
        8: format_coloured_text_row(Ctrl.ALPHA_CYAN, "DRAWN NUMBERS (IN ASCENDING ORDER):"),
        10: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_WHITE)}{esc(Ctrl.DOUBLE_HEIGHT)}  {balls_str}"
        ),
        11: " " * 40,
        13: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}BONUS BALL:"
            f"{esc(Ctrl.CONCEAL)} NUMBER {bonus:02d} (EST #7.4M)"
        ),
        15: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Press REVEAL on remote for Bonus Ball."
        ),
        17: div_mag,
        19: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "FOOTBALL POOLS COUPON CHECK ... 339"
        ),
        22: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "PLAYERS MUST BE 18 OR OVER"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_WHITE, "ENTERTAINMENT 500   STARS 550"
        ),
        24: format_fastext_ol24("Stars", "Pools", "Ent 500", "Main Index"),
    }
    out["P555.tti"] = build_tti(
        PageSpec(
            page_number=0x555,
            description="National Lottery Numbers",
            source_path="P555.tti",
            subpages=[
                SubpageSpec(
                    rows=p555_rows,
                    fastext=FastextLinks(0x550, 0x339, 0x500, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )

    # --- P600..P604 UK TV Listings + P640 BBC Radio ---
    tv_sched = fetch_uk_tv_listings(offline=offline)

    # P600 TV & Radio Main Directory + Prime-Time Highlights
    p600_rows: dict[int, str] = {
        0: format_header_ol0(0x600),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, f"BBC CEEFAX   TV & RADIO GUIDE ({day_upper[:3]})"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}TELEVISION & RADIO LISTINGS"
        ),
        4: " " * 40,
        5: div_cyan,
        6: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "BBC ONE .. 601   BBC TWO ...... 602"),
        7: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "ITV1 ..... 603   CHANNEL 4 .... 604"),
        8: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "CHANNEL 5  605   BBC RADIO .... 640"),
        9: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "READ HEAR  650   HORSE RACING . 660"),
        10: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "BBC INFO . 695   TELESOFTWARE . 700"),
        11: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "SUBTITLING & 8085 LAB ......... 888"),
        12: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "TV PICK OF DAY & NOW/NEXT ..... 606"),
        13: div_cyan,
        14: format_coloured_text_row(Ctrl.ALPHA_CYAN, "TONIGHT'S HIGHLIGHTS:"),
    }
    rr = 15
    for ch_key, label_ch in [("BBC1", "BBC1"), ("BBC2", "BBC2"), ("ITV1", "ITV1"), ("C4", "CH4 ")]:
        progs = tv_sched.get(ch_key) or []
        eve = next((p for p in progs if p[0] >= "19:00"), progs[-1] if progs else ("20:00", "Evening Schedule"))
        p600_rows[rr] = format_coloured_text_row(
            Ctrl.ALPHA_WHITE, f"{label_ch} {eve[0]}  {eve[1][:26]}"
        )
        rr += 1

    p600_rows[22] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC1 601  BBC2 602  ITV1 603  CH4 604"
    )
    p600_rows[23] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "RADIO 640   ENTERTAINMENT 500"
    )
    p600_rows[24] = format_fastext_ol24("BBC1", "BBC2", "ITV1", "Channel 4")
    out["P600.tti"] = build_tti(
        PageSpec(
            page_number=0x600,
            description="TV and Radio Main Guide",
            source_path="P600.tti",
            subpages=[
                SubpageSpec(
                    rows=p600_rows,
                    fastext=FastextLinks(0x601, 0x602, 0x603, 0x604, 0x8FF, 0x100),
                )
            ],
        )
    )

    # P601..P604 Individual Terrestrial Channel Pages (with authentic 4-row mosaic logos!)
    chan_pages = [
        (601, "BBC1", "BBC One Listings"),
        (602, "BBC2", "BBC Two Listings"),
        (603, "ITV1", "ITV1 Listings"),
        (604, "C4", "Channel 4 Listings"),
    ]
    for p_dec, ch_key, desc in chan_pages:
        p_hex = int(str(p_dec), 16)
        progs = tv_sched.get(ch_key) or FALLBACK_TV[ch_key]
        chunks = [progs[i : i + 14] for i in range(0, len(progs), 14)] or [progs]
        subs: list[SubpageSpec] = []
        tot_s = len(chunks)
        for s_idx, p_chunk in enumerate(chunks, start=1):
            span = f"{p_chunk[0][0]}-{p_chunk[-1][0]}" if p_chunk else "TODAY"
            mast_tv = _tv_channel_masthead(ch_key, day_upper, span)
            c_rows: dict[int, str] = {
                0: format_header_ol0(p_hex),
                **mast_tv,
            }
            for idx_p, (air, pname) in enumerate(p_chunk[:15]):
                col = Ctrl.ALPHA_YELLOW if air >= "19:00" and air <= "22:00" else Ctrl.ALPHA_WHITE
                line = f"{air} {pname[:32]}"
                c_rows[5 + idx_p] = format_coloured_text_row(col, line)
            c_rows[21] = pad_ol_payload(
                f"{esc(Ctrl.ALPHA_CYAN)}888 SUBTITLES WHERE AVAILABLE{'':5s}"
                f"{esc(Ctrl.ALPHA_WHITE)}{s_idx}/{tot_s}"
            )
            c_rows[22] = format_banner_row(
                Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "TV GUIDE 600   RADIO 640   FILMS 526"
            )
            c_rows[23] = format_banner_row(
                Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "BBC1 601  BBC2 602  ITV1 603  CH4 604"
            )
            c_rows[24] = format_fastext_ol24("BBC1", "BBC2", "ITV1", "TV Index")
            subs.append(
                SubpageSpec(
                    rows=c_rows,
                    fastext=FastextLinks(0x601, 0x602, 0x603, 0x600, 0x8FF, 0x100),
                )
            )
        out[f"P{p_dec}.tti"] = build_tti(
            PageSpec(
                page_number=p_hex,
                description=desc,
                source_path=f"P{p_dec}.tti",
                subpages=subs,
            )
        )

    # P606 TV Pick of the Day & Now/Next Highlights (2 subpages)
    hhmm_now = "19:30" if offline else now.strftime("%H:%M")
    p606_picks: list[tuple[str, str, str, str]] = []
    p606_next: list[tuple[str, str, str, str]] = []
    for ch_key, label_ch in [("BBC1", "BBC1"), ("BBC2", "BBC2"), ("ITV1", "ITV1"), ("C4", "CH4 ")]:
        progs = tv_sched.get(ch_key) or FALLBACK_TV[ch_key]
        prime = next((p for p in progs if p[0] >= "20:00"), progs[-1])
        cur_p = next((p for p in reversed(progs) if p[0] <= hhmm_now), progs[0])
        nxt_p = next((p for p in progs if p[0] > cur_p[0]), None)
        nxt_label = f"{nxt_p[0]} {nxt_p[1]}" if nxt_p else f"{progs[0][0]} {progs[0][1]} (Tom)"
        p606_picks.append((label_ch, prime[0], prime[1].strip(), cur_p[1].strip()))
        p606_next.append((label_ch, cur_p[0], cur_p[1].strip(), nxt_label.strip()))

    p606_sub1: dict[int, str] = {
        0: format_header_ol0(0x606),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   TV PICK OF THE DAY 1/2"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}TONIGHT'S VIEWING CHOICES"
        ),
        4: " " * 40,
        5: div_cyan,
        6: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "PEAK-HOUR TELEVISION LINEUP (20:00+):"
        ),
    }
    rr = 8
    for idx_k, (ch_lbl, p_time, p_title, _) in enumerate(p606_picks):
        p606_sub1[rr] = format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, f"{ch_lbl}  {p_time}  {p_title[:27]}"[:39]
        )
        p606_sub1[rr + 1] = format_coloured_text_row(
            Ctrl.ALPHA_WHITE if idx_k % 2 == 0 else Ctrl.ALPHA_CYAN,
            f"  Full schedule & details: page {601 + idx_k}",
        )
        rr += 3
    p606_sub1.update({
        20: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, f"Now & Next listings (as of {hhmm_now}): 2/2"
        ),
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC1 601  BBC2 602  ITV1 603  CH4 604"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "TV GUIDE 600   CH5 605   RADIO 640"
        ),
        24: format_fastext_ol24("BBC1", "BBC2", "ITV1", "TV Guide"),
    })

    p606_sub2: dict[int, str] = {
        0: format_header_ol0(0x606),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   NOW & NEXT ON TV   2/2"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}NOW & NEXT TELEVISION"
        ),
        4: " " * 40,
        5: div_cyan,
        6: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, f"UK BROADCAST WINDOW CHECK ({hhmm_now} UTC):"
        ),
    }
    rr = 8
    for ch_lbl, cur_t, cur_n, nxt_str in p606_next:
        p606_sub2[rr] = format_coloured_text_row(
            Ctrl.ALPHA_WHITE, f"{ch_lbl} NOW  {cur_t}  {cur_n[:23]}"[:39]
        )
        p606_sub2[rr + 1] = format_coloured_text_row(
            Ctrl.ALPHA_CYAN, f"     NEXT {nxt_str[:28]}"[:39]
        )
        rr += 3
    p606_sub2.update({
        20: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "888 Teletext Subtitles check on P888."
        ),
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC1 601  BBC2 602  ITV1 603  CH4 604"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "TV GUIDE 600   CH5 605   RADIO 640"
        ),
        24: format_fastext_ol24("BBC1", "BBC2", "ITV1", "TV Guide"),
    })
    out["P606.tti"] = build_tti(
        PageSpec(
            page_number=0x606,
            description="TV Pick of the Day and Now and Next",
            source_path="P606.tti",
            subpages=[
                SubpageSpec(
                    rows=p606_sub1,
                    fastext=FastextLinks(0x601, 0x602, 0x603, 0x600, 0x8FF, 0x100),
                    cycle_seconds=16,
                ),
                SubpageSpec(
                    rows=p606_sub2,
                    fastext=FastextLinks(0x601, 0x602, 0x603, 0x600, 0x8FF, 0x100),
                    cycle_seconds=16,
                ),
            ],
        )
    )

    # P640 BBC National Radio Highlights
    p640_rows: dict[int, str] = {
        0: format_header_ol0(0x640),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   NATIONAL RADIO 640"
        ),
        3: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "BBC RADIO 4 (92-95 FM / 198 LW)"),
        4: format_coloured_text_row(Ctrl.ALPHA_WHITE, "06:00 Today  09:00 Desert Island Discs"),
        5: format_coloured_text_row(Ctrl.ALPHA_CYAN, "13:00 World at One   14:00 The Archers"),
        6: format_coloured_text_row(Ctrl.ALPHA_WHITE, "17:00 PM     18:00 Six O'Clock News"),
        7: format_coloured_text_row(Ctrl.ALPHA_CYAN, "00:48 Shipping Forecast (Met Office)"),
        9: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "BBC RADIO 2 (88-91 FM)"),
        10: format_coloured_text_row(Ctrl.ALPHA_WHITE, "07:00 Morning Show  12:00 Pick of Pops"),
        11: format_coloured_text_row(Ctrl.ALPHA_CYAN, "17:00 Sounds of 80s  21:00 Folk Show"),
        13: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "BBC RADIO 3 & 5 LIVE"),
        14: format_coloured_text_row(Ctrl.ALPHA_WHITE, "Radio 3: 19:30 BBC Symphony Concert"),
        15: format_coloured_text_row(Ctrl.ALPHA_CYAN, "5 Live:  14:00 Live Football Commentary"),
        18: div_cyan,
        19: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "TV Main Guide 600   BBC1 Schedule 601"),
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "TV GUIDE 600   ENTERTAINMENT 500"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "BBC RADIO   FM / LW / DIGITAL"
        ),
        24: format_fastext_ol24("TV Guide", "BBC1", "Ent 500", "Main Index"),
    }
    out["P640.tti"] = build_tti(
        PageSpec(
            page_number=0x640,
            description="BBC National Radio Schedule",
            source_path="P640.tti",
            subpages=[
                SubpageSpec(
                    rows=p640_rows,
                    fastext=FastextLinks(0x600, 0x601, 0x500, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )

    return out
