"""Classic BBC Ceefax Magazine 5 Features & BBC2 'Fun Palace' Pages.

Includes:
- P506: Backchat / Chatterbox Viewer Letters (2 subpages)
- P527: Video & Retro Computer Games Reviews (2 subpages)
- P528: Official UK Top 40 Singles & Albums Chart (2 subpages)
- P535: 'Pages from Ceefax' BBC In-Vision Library Music Guide
- P540-P545: Playable 'Brainbox' Fastext Quiz (4 rounds + Trophy + Bamboozled)
- P546: Fun Palace Jokes, Puns & Riddles (3 subpages with CONCEAL/REVEAL)
- P558: Ceefax Kitchen Recipe of the Day (using UK G0 fractions)
- P560: Teletext Sixel Mosaic Art Gallery (4-subpage 2x3 sixel exhibition)
- P568: Ceefax Chess (8x8 algebraic diagram + REVEAL Mate-in-Two)
- P570: Newsround Youth News & Wildlife Factfile (2 subpages)
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import urllib.error
import urllib.request

from generator.sub_editor import USER_AGENT, to_ceefax_ascii
from generator.tti_builder import (
    Ctrl,
    FastextLinks,
    PageSpec,
    SubpageSpec,
    bitmap_to_mosaics,
    build_tti,
    build_x26_packets,
    build_x28_level25_packet,
    esc,
    format_banner_row,
    format_coloured_text_row,
    format_fastext_ol24,
    format_header_ol0,
    pad_ol_payload,
    x26_bg_colour,
    x26_fg_colour,
    x26_set_row,
)


def _fun_divider(colour: Ctrl = Ctrl.MOSAIC_MAGENTA) -> str:
    return f"{esc(colour)}{esc(Ctrl.SEPARATED_MOSAICS)}" + ("," * 38)


def _build_p506_backchat() -> str:
    div = _fun_divider(Ctrl.MOSAIC_MAGENTA)
    sub1: dict[int, str] = {
        0: format_header_ol0(0x506),
        1: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   BACKCHAT LETTERS 506 1/2"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}VIEWERS' LETTERS & CHATTERBOX"
        ),
        4: " " * 40,
        5: div,
        6: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "From M. Whitaker, Harrogate:"
        ),
        7: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Thank you for restoring the separated"
        ),
        8: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "cyan weather map on 401. Waiting for"
        ),
        9: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "subpage 2/2 with a mug of tea takes me"
        ),
        10: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "straight back to winter mornings 1986."
        ),
        12: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "From D. Patel, Guildford:"
        ),
        13: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "What is the brass library tune played"
        ),
        14: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "during night-time Pages from Ceefax?"
        ),
        15: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "ED: See our full Bartek & KPM Test"
        ),
        16: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "Card playlist guide on page 535."
        ),
        19: div,
        20: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "More viewer mail on subpage 2/2."
        ),
        22: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "MUSIC 535   QUIZ 540   GALLERY 560"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_WHITE, "WRITE TO: CEEFAX ROOM 7059 TV CENTRE"
        ),
        24: format_fastext_ol24("Music", "Quiz 540", "Gallery", "Ent 500"),
    }

    sub2: dict[int, str] = {
        0: format_header_ol0(0x506),
        1: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   BACKCHAT LETTERS 506 2/2"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}MORE VIEWERS' LETTERS"
        ),
        4: " " * 40,
        5: div,
        6: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "From R. MacLeod, Stornoway:"
        ),
        7: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Delighted to see Hebrides and Bailey"
        ),
        8: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "back on Shipping Forecast page 404."
        ),
        9: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Essential reading before the ferry."
        ),
        11: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "From H. Evans, Llandudno:"
        ),
        12: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "My grandchildren were baffled that you"
        ),
        13: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "cannot scroll down a teletext page -"
        ),
        14: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "now they race me on Quiz page 540!"
        ),
        16: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "ED: Tell them to press REVEAL on 546"
        ),
        17: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "for the Fun Palace riddles too."
        ),
        19: div,
        20: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Subpage 1/2 returns in 18 seconds."
        ),
        22: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "JOKES 546   CHESS 568   ARTS 500"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_WHITE, "WRITE TO: CEEFAX ROOM 7059 TV CENTRE"
        ),
        24: format_fastext_ol24("Music", "Quiz 540", "Gallery", "Ent 500"),
    }

    fl = FastextLinks(0x535, 0x540, 0x560, 0x500, 0x8FF, 0x100)
    return build_tti(
        PageSpec(
            page_number=0x506,
            description="Backchat Viewer Letters",
            source_path="P506.tti",
            subpages=[SubpageSpec(rows=sub1, fastext=fl), SubpageSpec(rows=sub2, fastext=fl)],
        )
    )


def _build_p527_games_reviews() -> str:
    div = _fun_divider(Ctrl.MOSAIC_GREEN)
    sub1: dict[int, str] = {
        0: format_header_ol0(0x527),
        1: format_banner_row(
            Ctrl.ALPHA_GREEN, Ctrl.ALPHA_BLACK, "BBC CEEFAX  GAMES & COMPUTING 527 1/2"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}NEW VIDEO & MICRO RELEASES"
        ),
        4: " " * 40,
        5: div,
        6: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "ASTRO BOT: WINTER ORBIT (PS5)    9/10"
        ),
        7: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Inventive clockwork platforming that"
        ),
        8: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "packs tactile joy into brisk stages"
        ),
        9: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "worthy of classic 8-bit arcade craft."
        ),
        11: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "FLIGHT SIMULATOR UK VFR (PC/XBX) 8/10"
        ),
        12: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Updated Scottish glens and Pennine"
        ),
        13: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "cloud decks test instrument flying in"
        ),
        14: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "authentic December crosswinds."
        ),
        16: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "BALATRO POCKET EDITION (SWITCH)  9/10"
        ),
        17: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Deceptively simple card arithmetic"
        ),
        18: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "with dangerous one-more-hand pull."
        ),
        20: div,
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "RETRO CORNER 2/2   TELESOFTWARE 700"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "QUIZ 540   FILMS 526   TOP 40 528"
        ),
        24: format_fastext_ol24("Top 40", "Quiz 540", "Micro700", "Ent 500"),
    }

    sub2: dict[int, str] = {
        0: format_header_ol0(0x527),
        1: format_banner_row(
            Ctrl.ALPHA_GREEN, Ctrl.ALPHA_BLACK, "BBC CEEFAX  RETRO MICRO SCENE 527 2/2"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}8-BIT HOMEBREW & ARCHIVE"
        ),
        4: " " * 40,
        5: div,
        6: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "ELITE 40TH ANNIVERSARY (BBC B)  10/10"
        ),
        7: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Bell and Braben's wireframe space"
        ),
        8: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "trader in 32 KB RAM remains a marvel"
        ),
        9: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "of procedural galaxy engineering."
        ),
        11: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "REPTON: LOST CAVERNS (ELECTRON)  8/10"
        ),
        12: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Fresh boulder-dropping brainteasers"
        ),
        13: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "designed for crisp MODE 5 graphics."
        ),
        15: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "MANIC MINER 8085 PORT (HOMEBREW) 9/10"
        ),
        16: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, " pixel-accurate Miner Willy running"
        ),
        17: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "on bare Intel 8085 silicon; see P888."
        ),
        20: div,
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC MICRO TELESOFTWARE ON PAGE 700"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "8085 LAB 888   CHESS 568   QUIZ 540"
        ),
        24: format_fastext_ol24("Top 40", "Quiz 540", "Micro700", "Ent 500"),
    }

    fl = FastextLinks(0x528, 0x540, 0x700, 0x500, 0x8FF, 0x100)
    return build_tti(
        PageSpec(
            page_number=0x527,
            description="Video and Computer Games Reviews",
            source_path="P527.tti",
            subpages=[SubpageSpec(rows=sub1, fastext=fl), SubpageSpec(rows=sub2, fastext=fl)],
        )
    )


def _fetch_uk_music_chart(
    kind: str, fallback: list[tuple[str, str, str, str, str]], *, offline: bool = False
) -> tuple[list[tuple[str, str, str, str, str]], bool]:
    """Fetch live UK songs or albums chart from Apple feeds with fast static fallback."""
    if offline:
        return list(fallback), False

    apple_url = f"https://rss.applemarketingtools.com/api/v2/gb/music/most-played/10/{kind}.json"
    itunes_kind = "topsongs" if kind == "songs" else "topalbums"
    itunes_url = f"https://itunes.apple.com/gb/rss/{itunes_kind}/limit=12/json"

    try:
        req = urllib.request.Request(apple_url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=4.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        items = data.get("feed", {}).get("results") or []
        if items:
            rows_out: list[tuple[str, str, str, str, str]] = []
            for pos, item in enumerate(items[:12], start=1):
                artist = to_ceefax_ascii(str(item.get("artistName", "VARIOUS"))).upper()
                title = to_ceefax_ascii(str(item.get("name", "Untitled")))
                rows_out.append((f"{pos:2d}", "(LIVE)", "*", artist, title))
            return rows_out, True
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError):
        pass

    try:
        req2 = urllib.request.Request(itunes_url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req2, timeout=5.0) as resp2:
            data2 = json.loads(resp2.read().decode("utf-8"))
        entries = data2.get("feed", {}).get("entry") or []
        if entries:
            rows_out = []
            for pos, ent in enumerate(entries[:12], start=1):
                artist = to_ceefax_ascii(
                    str((ent.get("im:artist") or {}).get("label", "VARIOUS"))
                ).upper()
                title = to_ceefax_ascii(
                    str((ent.get("im:name") or {}).get("label", "Untitled"))
                )
                rows_out.append((f"{pos:2d}", "(UK) ", "*", artist, title))
            return rows_out, True
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError, TypeError):
        pass

    return list(fallback), False


def _build_p528_top40_charts(*, offline: bool = False) -> str:
    div = _fun_divider(Ctrl.MOSAIC_CYAN)
    fallback_singles = [
        (" 1", "( 1)", " ", "GRACIE ABRAMS", "That's So True"),
        (" 2", "( 3)", "^", "WHAM!", "Last Christmas"),
        (" 3", "( 2)", " ", "GIGI PEREZ", "Sailor Song"),
        (" 4", "( 6)", "^", "MARIAH CAREY", "All I Want For Xmas"),
        (" 5", "( 4)", " ", "ROSE & BRUNO MARS", "APT."),
        (" 6", "(NEW)", "*", "SAM FENDER", "People Watching"),
        (" 7", "( 5)", " ", "CHAPPELL ROAN", "Good Luck, Babe!"),
        (" 8", "(11)", "^", "POGUES FT K MACCOLL", "Fairytale of NY"),
        (" 9", "( 8)", " ", "SABRINA CARPENTER", "Taste"),
        ("10", "( 9)", " ", "BILLIE EILISH", "Birds of a Feather"),
        ("11", "(14)", "^", "BRENDA LEE", "Rockin' Around Tree"),
        ("12", "(10)", " ", "CHARLI XCX", "Apple"),
    ]
    singles, singles_live = _fetch_uk_music_chart("songs", fallback_singles, offline=offline)
    sub1: dict[int, str] = {
        0: format_header_ol0(0x528),
        1: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "BBC RADIO 1   UK TOP SINGLES 528 1/2"
        ),
        2: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "TW  TAG  ARTIST / TRACK" if singles_live else "TW  LW   ARTIST / TITLE"
        ),
        3: div,
    }
    for idx, (tw, lw, move, artist, song) in enumerate(singles[:12]):
        col = Ctrl.ALPHA_YELLOW if idx < 3 else (Ctrl.ALPHA_WHITE if idx % 2 == 0 else Ctrl.ALPHA_CYAN)
        # Note: '^' maps to UK G0 up-arrow (0x5E) on SAA5050!
        entry = f"{tw} {lw:<4s}{move} {artist[:14]:<14s} {song[:14]:<14s}"
        sub1[4 + idx] = format_coloured_text_row(col, entry[:39])
    sub1[17] = div
    sub1[18] = format_coloured_text_row(
        Ctrl.ALPHA_YELLOW,
        "Live UK Apple Music / iTunes Feed" if singles_live else "^ Climber   * New Entry in Top 40",
    )
    sub1[20] = format_coloured_text_row(
        Ctrl.ALPHA_WHITE, "UK Top Albums on subpage 2/2."
    )
    sub1[22] = format_banner_row(
        Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "CEEFAX MUSIC 535  RADIO 640  ENT 500"
    )
    sub1[23] = format_banner_row(
        Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_WHITE,
        "UK LIVE CHART FEED / OFFICIAL CHARTS" if singles_live else "COMPILED BY OFFICIAL CHARTS COMPANY",
    )
    sub1[24] = format_fastext_ol24("CfxMusic", "Radio", "Films", "Ent 500")

    fallback_albums = [
        (" 1", "(NEW)", "*", "KENDRICK LAMAR", "GNX"),
        (" 2", "( 1)", " ", "SABRINA CARPENTER", "Short n' Sweet"),
        (" 3", "( 2)", " ", "MICHAEL BUBLE", "Christmas"),
        (" 4", "( 3)", " ", "CHARLI XCX", "BRAT"),
        (" 5", "(NEW)", "*", "FATHER JOHN MISTY", "Mahashmashana"),
        (" 6", "( 4)", " ", "CHAPPELL ROAN", "Midwest Princess"),
        (" 7", "( 5)", " ", "THE CURE", "Songs Of A Lost Wld"),
        (" 8", "( 7)", " ", "BILLIE EILISH", "Hit Me Hard & Soft"),
        (" 9", "( 6)", " ", "LINKIN PARK", "From Zero"),
        ("10", "(12)", "^", "FLEETWOOD MAC", "50 Years - Don't Stp"),
        ("11", "( 9)", " ", "TAYLOR SWIFT", "Tortured Poets Dept"),
        ("12", "(15)", "^", "OASIS", "Time Flies 1994-2009"),
    ]
    albums, albums_live = _fetch_uk_music_chart("albums", fallback_albums, offline=offline)
    sub2: dict[int, str] = {
        0: format_header_ol0(0x528),
        1: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "BBC RADIO 1   UK TOP ALBUMS 528  2/2"
        ),
        2: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "TW  TAG  ARTIST / ALBUM" if albums_live else "TW  LW   ARTIST / ALBUM"
        ),
        3: div,
    }
    for idx, (tw, lw, move, artist, album) in enumerate(albums[:12]):
        col = Ctrl.ALPHA_YELLOW if idx < 3 else (Ctrl.ALPHA_WHITE if idx % 2 == 0 else Ctrl.ALPHA_CYAN)
        entry = f"{tw} {lw:<4s}{move} {artist[:14]:<14s} {album[:14]:<14s}"
        sub2[4 + idx] = format_coloured_text_row(col, entry[:39])
    sub2[17] = div
    sub2[18] = format_coloured_text_row(
        Ctrl.ALPHA_YELLOW, "Pick of the Pops: Radio 2 Sat 13:00."
    )
    sub2[20] = format_coloured_text_row(
        Ctrl.ALPHA_WHITE, "Official Top Singles on subpage 1/2."
    )
    sub2[22] = format_banner_row(
        Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "CEEFAX MUSIC 535  RADIO 640  ENT 500"
    )
    sub2[23] = format_banner_row(
        Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_WHITE,
        "UK LIVE ALBUM FEED / OFFICIAL CHARTS" if albums_live else "COMPILED BY OFFICIAL CHARTS COMPANY",
    )
    sub2[24] = format_fastext_ol24("CfxMusic", "Radio", "Films", "Ent 500")

    fl = FastextLinks(0x535, 0x640, 0x526, 0x500, 0x8FF, 0x100)
    return build_tti(
        PageSpec(
            page_number=0x528,
            description="Official UK Top 40 Singles and Albums",
            source_path="P528.tti",
            subpages=[SubpageSpec(rows=sub1, fastext=fl), SubpageSpec(rows=sub2, fastext=fl)],
        )
    )


def _build_p535_ceefax_music() -> str:
    div = _fun_divider(Ctrl.MOSAIC_YELLOW)
    rows: dict[int, str] = {
        0: format_header_ol0(0x535),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "PAGES FROM CEEFAX   MUSIC REEL 535"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}TEST CARD & IN-VISION REEL"
        ),
        4: " " * 40,
        5: div,
        6: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Between 1983 and October 2012 BBC1 &"
        ),
        7: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "BBC2 broadcast Pages from Ceefax set"
        ),
        8: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "to production library instrumentals:"
        ),
        10: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "REEL A - KPM / BRUTON CLASSICS"
        ),
        11: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "* Bartek - Sweet Nightingale (1985)"
        ),
        12: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "* Keith Mansfield - Funky Fanfare"
        ),
        13: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "* Brian Bennett - Coast To Coast"
        ),
        15: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "REEL B - ATMOSPHERE & CHAPPELL"
        ),
        16: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "* Steve Everitt - Izzi-Wizzi"
        ),
        17: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "* Darryl Way - Life On The Line"
        ),
        19: div,
        20: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "Press AUDIO on remote for live synth!"
        ),
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "LETTERS 506  TOP 40 528  GALLERY 560"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "BBC PRESERVATION   CONTINUITY REELS"
        ),
        24: format_fastext_ol24("Letters", "Top 40", "Gallery", "Ent 500"),
    }
    return build_tti(
        PageSpec(
            page_number=0x535,
            description="Pages from Ceefax Music Guide",
            source_path="P535.tti",
            subpages=[
                SubpageSpec(
                    rows=rows,
                    fastext=FastextLinks(0x506, 0x528, 0x560, 0x500, 0x8FF, 0x100),
                )
            ],
        )
    )


def _build_fastext_quiz_pages() -> dict[str, str]:
    """Build P540..P545 interactive Fastext quiz ('BRAINBOX' / 'BAMBOOZLE' style)."""
    out: dict[str, str] = {}
    div = _fun_divider(Ctrl.MOSAIC_YELLOW)

    questions = [
        (
            0x540,
            1,
            "On 23 September of which year did BBC",
            "Ceefax launch regular live broadcasts?",
            ("1971", "1974", "1978", "1982"),
            FastextLinks(0x545, 0x541, 0x545, 0x545, 0x8FF, 0x100),  # Green correct!
        ),
        (
            0x541,
            2,
            "Which Mullard chip generated Level 1",
            "Teletext characters inside BBC Micros?",
            ("Z80A", "MOS 6502", "SAA5050", "SN76489"),
            FastextLinks(0x545, 0x545, 0x542, 0x545, 0x8FF, 0x100),  # Yellow correct!
        ),
        (
            0x542,
            3,
            "How many character columns wide is a",
            "standard World System Teletext row?",
            ("40 cols", "32 cols", "64 cols", "80 cols"),
            FastextLinks(0x543, 0x545, 0x545, 0x545, 0x8FF, 0x100),  # Red correct!
        ),
        (
            0x543,
            4,
            "In the Shipping Forecast, which sea",
            "area lies directly north of Dogger?",
            ("Biscay", "Sole", "Lundy", "Forties"),
            FastextLinks(0x545, 0x545, 0x545, 0x544, 0x8FF, 0x100),  # Cyan correct!
        ),
    ]

    for p_hex, q_num, q_line1, q_line2, opts, fl in questions:
        q_rows: dict[int, str] = {
            0: format_header_ol0(p_hex),
            1: format_banner_row(
                Ctrl.ALPHA_YELLOW, Ctrl.ALPHA_BLACK, f"CEEFAX FUN PALACE   BRAINBOX Q{q_num} OF 4"
            ),
            3: pad_ol_payload(
                f"{esc(Ctrl.ALPHA_CYAN)}{esc(Ctrl.DOUBLE_HEIGHT)}QUESTION {q_num} OF 4"
            ),
            4: " " * 40,
            5: div,
            7: format_coloured_text_row(Ctrl.ALPHA_WHITE, q_line1),
            8: format_coloured_text_row(Ctrl.ALPHA_WHITE, q_line2),
            10: div,
            12: pad_ol_payload(
                f"{esc(Ctrl.ALPHA_RED)}[RED]    {esc(Ctrl.ALPHA_WHITE)}{opts[0]}"
            ),
            14: pad_ol_payload(
                f"{esc(Ctrl.ALPHA_GREEN)}[GREEN]  {esc(Ctrl.ALPHA_WHITE)}{opts[1]}"
            ),
            16: pad_ol_payload(
                f"{esc(Ctrl.ALPHA_YELLOW)}[YELLOW] {esc(Ctrl.ALPHA_WHITE)}{opts[2]}"
            ),
            18: pad_ol_payload(
                f"{esc(Ctrl.ALPHA_CYAN)}[CYAN]   {esc(Ctrl.ALPHA_WHITE)}{opts[3]}"
            ),
            20: format_coloured_text_row(
                Ctrl.ALPHA_YELLOW, "Press matching COLOUR button below!"
            ),
            22: format_banner_row(
                Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "ONE COLOUR ADVANCES - THREE BAMBOOZLE"
            ),
            23: format_banner_row(
                Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "FUN PALACE   JOKES 546   CHESS 568"
            ),
            24: format_fastext_ol24(
                opts[0][:8], opts[1][:9], opts[2][:9], opts[3][:10]
            ),
        }
        out[f"P{p_hex:03X}.tti"] = build_tti(
            PageSpec(
                page_number=p_hex,
                description=f"Brainbox Fastext Quiz Question {q_num}",
                source_path=f"P{p_hex:03X}.tti",
                subpages=[SubpageSpec(rows=q_rows, fastext=fl)],
            )
        )

    # P544: Champion 4/4 Trophy Page (2x3 sixel golden loving cup!)
    trophy_rows = [
        bitmap_to_mosaics([
            "..################..",
            "####################",
            "##..############..##",
        ]),
        bitmap_to_mosaics([
            "##..############..##",
            "..################..",
            "....############....",
        ]),
        bitmap_to_mosaics([
            "......########......",
            "........####........",
            "........####........",
        ]),
        bitmap_to_mosaics([
            "......########......",
            "....############....",
            "....############....",
        ]),
    ]
    p544_rows: dict[int, str] = {
        0: format_header_ol0(0x544),
        1: format_banner_row(
            Ctrl.ALPHA_GREEN, Ctrl.ALPHA_BLACK, "BRAINBOX CHAMPION!   FULL SCORE 4/4"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}  CONGRATULATIONS - 4 OUT OF 4!"
        ),
        4: " " * 40,
        6: pad_ol_payload(f"{'':13s}{esc(Ctrl.MOSAIC_YELLOW)}{trophy_rows[0]}"),
        7: pad_ol_payload(f"{'':13s}{esc(Ctrl.MOSAIC_YELLOW)}{trophy_rows[1]}"),
        8: pad_ol_payload(f"{'':13s}{esc(Ctrl.MOSAIC_YELLOW)}{trophy_rows[2]}"),
        9: pad_ol_payload(f"{'':13s}{esc(Ctrl.MOSAIC_YELLOW)}{trophy_rows[3]}"),
        11: div,
        13: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "You navigated 1974 Television Centre,"
        ),
        14: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "the Mullard SAA5050 ROM, 40-col WST,"
        ),
        15: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "and Forties without a single slip!"
        ),
        17: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Try today's Mate-in-Two Chess on 568"
        ),
        18: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "or visit the Sixel Art Gallery on 560."
        ),
        22: format_banner_row(
            Ctrl.ALPHA_GREEN, Ctrl.ALPHA_BLACK, "RED: PLAY AGAIN   GREEN: JOKES 546"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "YELLOW: ART 560   CYAN: ENT INDEX 500"
        ),
        24: format_fastext_ol24("PlayAgn", "Jokes 546", "Art 560", "Ent 500"),
    }
    out["P544.tti"] = build_tti(
        PageSpec(
            page_number=0x544,
            description="Brainbox Quiz Champion Trophy",
            source_path="P544.tti",
            subpages=[
                SubpageSpec(
                    rows=p544_rows,
                    fastext=FastextLinks(0x540, 0x546, 0x560, 0x500, 0x8FF, 0x100),
                )
            ],
        )
    )

    # P545: Wrong Answer / Bamboozled Page
    splat = [
        bitmap_to_mosaics([
            "....########....",
            "..############..",
            "####..####..####",
        ]),
        bitmap_to_mosaics([
            "################",
            "####..####..####",
            "..##..####..##..",
        ]),
        bitmap_to_mosaics([
            "..############..",
            "....########....",
            "................",
        ]),
    ]
    p545_rows: dict[int, str] = {
        0: format_header_ol0(0x545),
        1: format_banner_row(
            Ctrl.ALPHA_RED, Ctrl.ALPHA_WHITE, "CEEFAX BRAINBOX   BAMBOOZLED!"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_RED)}{esc(Ctrl.DOUBLE_HEIGHT)}  OOH, WRONG COLOUR BUTTON!"
        ),
        4: " " * 40,
        6: pad_ol_payload(f"{'':15s}{esc(Ctrl.MOSAIC_RED)}{splat[0]}"),
        7: pad_ol_payload(f"{'':15s}{esc(Ctrl.MOSAIC_RED)}{splat[1]}"),
        8: pad_ol_payload(f"{'':15s}{esc(Ctrl.MOSAIC_RED)}{splat[2]}"),
        10: div,
        12: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "That answer sent you down a blind VBI"
        ),
        13: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "scanline! Press RED to try again from"
        ),
        14: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Question 1."
        ),
        16: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "Need a sneaky clue? Press REVEAL:"
        ),
        17: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_CYAN)}{esc(Ctrl.CONCEAL)}"
            "Clues: 1974, SAA5050, 40 cols, Forties"
        ),
        22: format_banner_row(
            Ctrl.ALPHA_RED, Ctrl.ALPHA_WHITE, "PRESS RED BUTTON TO RESTART QUIZ 540"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "JOKES 546   CHESS 568   ENT INDEX 500"
        ),
        24: format_fastext_ol24("TryAgain", "Jokes 546", "Chess 568", "Ent 500"),
    }
    out["P545.tti"] = build_tti(
        PageSpec(
            page_number=0x545,
            description="Brainbox Wrong Answer Try Again",
            source_path="P545.tti",
            subpages=[
                SubpageSpec(
                    rows=p545_rows,
                    fastext=FastextLinks(0x540, 0x546, 0x568, 0x500, 0x8FF, 0x100),
                )
            ],
        )
    )
    return out


_JOKE_SETS = [
    [
        [
            ("Why did the scarecrow win a BAFTA?", "He was outstanding in his field!"),
            ("Why do teletext editors hate stairs?", "They prefer 24 flat teletext rows!"),
            ("What do you call a sheep in Dover?", "A woolly jumper awaiting a ferry!"),
        ],
        [
            ("Why'd the capacitor kiss the diode?", "He just could not resistor!"),
            ("What is an astronaut's best key?", "The space bar (column 0x20)!"),
            ("Why was six afraid of seven on BBC1?", "700 ate 800's telesoftware!"),
        ],
        [
            ("RIDDLE: What has cities, no houses;", "forests, no trees; sea, no fish?", "Page 401 - a map!"),
            ("RIDDLE: The more of me you take,", "the more you leave behind. What am I?", "Footsteps!"),
        ],
    ],
    [
        [
            ("Why do British bakers work early?", "Every loaf needs a rise at dawn!"),
            ("What runs round a pitch legless?", "The touchline on Saturday 316!"),
            ("Why is the 8085 always polite?", "It checks Ready before every write!"),
        ],
        [
            ("Why did the umbrella go into acting?", "It wanted to cover bigger openings!"),
            ("What do you call a sleeping bull?", "A bulldozer waiting for Monday!"),
            ("Why don't seagulls fly over the bay?", "Else they'd be bagels by dusk!"),
        ],
        [
            ("RIDDLE: I speak without a mouth and", "hear without ears, woken by wind.", "An echo!"),
            ("RIDDLE: What month of the year on UK", "calendars definitely has 28 days?", "All twelve of them!"),
        ],
    ],
    [
        [
            ("Why did the clock feel underpaid?", "It worked overtime every leap year!"),
            ("What tea do TV engineers drink?", "High-definition Assam at 625 lines!"),
            ("Why did the bicycle stand still?", "Because it was two-tyred for Dover!"),
        ],
        [
            ("How do trains hear on East Coast?", "Through their engineers!"),
            ("What stays in a corner yet travels?", "A Royal Mail stamp bound for Skye!"),
            ("Why do sailors love Shipping 404?", "It shows which waves wave back!"),
        ],
        [
            ("RIDDLE: Forward I am heavy, but back", "I am not. Name this common word.", "Ton!"),
            ("RIDDLE: What can fill a whole living", "room in TV glow yet takes zero space?", "Light!"),
        ],
    ],
    [
        [
            ("What falls every winter yet never", "gets hurt anywhere in the Cairngorms?", "Snow!"),
            ("Why was the BBC Micro glowing?", "It passed its Mode 7 self-test!"),
            ("What kind of shorts never walk?", "Tiny 5-volt jumper wires on board!"),
        ],
        [
            ("Why did the gardener plant copper?", "She wanted to grow spare coins!"),
            ("What goes up when rain comes down?", "Every umbrella in Manchester!"),
            ("Why are music scales so polite?", "They always start on a good note!"),
        ],
        [
            ("RIDDLE: What breaks the very instant", "you mention its name aloud?", "Silence!"),
            ("RIDDLE: Full of holes yet somehow", "still holds a kettleful of water?", "A kitchen sponge!"),
        ],
    ],
]


def _build_p546_jokes_and_riddles(*, offline: bool = False) -> str:
    """3-subpage Fun Palace Jokes & Riddles with CONCEAL/REVEAL punchlines (daily rotation)."""
    div = _fun_divider(Ctrl.MOSAIC_YELLOW)
    grin_top = bitmap_to_mosaics([
        "..########..",
        "############",
        "##..####..##",
    ])
    grin_bot = bitmap_to_mosaics([
        "############",
        "##..####..##",
        "..########..",
    ])

    set_idx = 0 if offline else (datetime.now(timezone.utc).toordinal() % len(_JOKE_SETS))
    pages_data = _JOKE_SETS[set_idx]

    subs: list[SubpageSpec] = []
    fl = FastextLinks(0x540, 0x560, 0x568, 0x500, 0x8FF, 0x100)

    for idx, items in enumerate(pages_data, start=1):
        rows: dict[int, str] = {
            0: format_header_ol0(0x546),
            1: format_banner_row(
                Ctrl.ALPHA_MAGENTA,
                Ctrl.ALPHA_YELLOW,
                f"FUN PALACE   JOKES & RIDDLES  {idx}/3",
            ),
            3: pad_ol_payload(
                f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}FUN PALACE JOKES & RIDDLES"
            ),
            4: " " * 40,
            5: pad_ol_payload(
                f"{esc(Ctrl.MOSAIC_YELLOW)}{grin_top}"
                f"{esc(Ctrl.ALPHA_CYAN)} Press REVEAL for punchlines!"
            ),
            6: pad_ol_payload(
                f"{esc(Ctrl.MOSAIC_YELLOW)}{grin_bot}"
                f"{esc(Ctrl.MOSAIC_MAGENTA)}{esc(Ctrl.SEPARATED_MOSAICS)}" + ("," * 30)
            ),
        }
        rr = 7
        for entry in items:
            if len(entry) == 2:
                q_txt, ans_txt = entry
                rows[rr] = format_coloured_text_row(Ctrl.ALPHA_WHITE, f"Q: {q_txt}"[:39])
                rows[rr + 1] = pad_ol_payload(
                    f"{esc(Ctrl.ALPHA_GREEN)}A:{esc(Ctrl.CONCEAL)} {ans_txt[:35]}"
                )
                rr += 3
            else:
                q1, q2, ans_txt = entry
                rows[rr] = format_coloured_text_row(Ctrl.ALPHA_WHITE, q1[:39])
                rows[rr + 1] = format_coloured_text_row(Ctrl.ALPHA_WHITE, q2[:39])
                rows[rr + 2] = pad_ol_payload(
                    f"{esc(Ctrl.ALPHA_GREEN)}A:{esc(Ctrl.CONCEAL)} {ans_txt[:35]}"
                )
                rr += 4

        rows[19] = div
        rows[20] = format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "Press REVEAL (or V key) for punchlines!"
        )
        rows[22] = format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "QUIZ 540   GALLERY 560   CHESS 568"
        )
        rows[23] = format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_WHITE, "SEND CLEAN JOKES TO BACKCHAT 506"
        )
        rows[24] = format_fastext_ol24("Quiz 540", "Art 560", "Chess 568", "Ent 500")
        subs.append(SubpageSpec(rows=rows, fastext=fl, cycle_seconds=16))

    return build_tti(
        PageSpec(
            page_number=0x546,
            description="Fun Palace Jokes and Riddles",
            source_path="P546.tti",
            subpages=subs,
        )
    )


_RECIPE_BANK: list[dict[str, object]] = [
    {
        "title": "STICKY GINGER PARKIN (YORKSHIRE)",
        "yield": "INGREDIENTS (SERVES 8 - 20CM TIN):",
        "ing": [
            "200g medium oatmeal   100g plain flour",
            "100g butter           100g dark sugar",
            "200g black treacle    1½ tsp ginger",
            "¾ tsp mixed spice     ¼ pint milk",
            "1 beaten egg          ½ tsp bicarb",
        ],
        "method_hdr": "METHOD (160C / FAN 140C / GAS 3):",
        "method": [
            "1. Melt butter, sugar & treacle gently.",
            "2. Stir oatmeal, flour & ginger in bowl",
            "   then fold in warm syrup, egg & milk",
            "   whisked with ½ tsp bicarbonate.",
            "3. Bake 50 mins; wrap in tin 3 days!",
        ],
        "footer": "BBC FOOD & DRINK   WINTER WARMERS",
    },
    {
        "title": "CLASSIC WELSH RAREBIT ON TOAST",
        "yield": "INGREDIENTS (SERVES 4 - HOT GRILL):",
        "ing": [
            "225g mature Cheddar   25g unsalted btr",
            "1 tbsp plain flour    ¼ pint brown ale",
            "1 tsp Worcs sauce     ½ tsp Engl mustd",
            "4 thick white slices  ¼ tsp black pep",
            "Dash cayenne pepper   Tomatoes option",
        ],
        "method_hdr": "METHOD (HOT GRILL / 5 MINS):",
        "method": [
            "1. Grate cheese. Stir butter & flour in",
            "   pan for 1 min, then whisk in brown",
            "   ale slowly until glossy and thick.",
            "2. Melt cheese off heat with mustard.",
            "3. Spoon over toast & grill 3 mins.",
        ],
        "footer": "BBC FOOD & DRINK   SAVOURY SUPPERS",
    },
    {
        "title": "CULLEN SKINK (SMOKED HADDOCK SOUP)",
        "yield": "INGREDIENTS (SERVES 4 - DEEP PAN):",
        "ing": [
            "400g undyed haddock   ¾ pint whole milk",
            "500g floury potatoes  1 medium onion",
            "25g unsalted butter   ¼ pint water",
            "2 tbsp fresh parsley  ½ tsp white pep",
            "Bay leaf option       Salt to taste",
        ],
        "method_hdr": "METHOD (GENTLE SIMMER / 25 MINS):",
        "method": [
            "1. Poach haddock in milk & water 5m,",
            "   then lift fish and flake carefully.",
            "2. Soften onion in butter, add diced",
            "   potato & poaching liquor; boil 15m.",
            "3. Fold fish back in, crush ½ spuds.",
        ],
        "footer": "BBC FOOD & DRINK   SCOTTISH CLASSICS",
    },
    {
        "title": "CLASSIC VICTORIA SPONGE CAKE",
        "yield": "INGREDIENTS (MAKES ONE 20CM CAKE):",
        "ing": [
            "200g soft butter      200g caster sugr",
            "200g self-rais flour  4 large eggs",
            "1 tsp baking powder   2 tbsp warm milk",
            "1 tsp vanilla ext     ½ jar strawb jam",
            "150ml double cream    Icing sugar dust",
        ],
        "method_hdr": "METHOD (190C / FAN 170C / GAS 5):",
        "method": [
            "1. Beat butter & sugar till pale; beat",
            "   eggs one by one with flour & powder.",
            "2. Divide across two lined 20cm tins.",
            "3. Bake 20 mins until golden & springy.",
            "4. Cool on wire rack; fill jam & cream.",
        ],
        "footer": "BBC FOOD & DRINK   AFTERNOON TEA",
    },
    {
        "title": "LANCASHIRE HOTPOT CASSEROLE",
        "yield": "INGREDIENTS (SERVES 4 - OVEN DISH):",
        "ing": [
            "750g lamb neck chops  900g waxy spuds",
            "2 large onions        2 medium carrots",
            "¾ pint lamb stock     25g melted btr",
            "1½ tbsp plain flour   1 tsp Worcs sc",
            "2 bay leaves          ¼ tsp thyme",
        ],
        "method_hdr": "METHOD (160C / FAN 140C / 2 HRS):",
        "method": [
            "1. Brown lamb in pan; lift to pot with",
            "   sliced onions, carrots, flour & bay.",
            "2. Pour over hot stock & Worcs sauce.",
            "3. Overlap sliced spuds in neat rings",
            "   brushed with butter; bake 2 hrs.",
        ],
        "footer": "BBC FOOD & DRINK   NORTHERN KITCHEN",
    },
    {
        "title": "SOMERSET APPLE & BLACKBERRY CRUMBLE",
        "yield": "INGREDIENTS (SERVES 6 - BAKING DISH):",
        "ing": [
            "600g Bramley apples   200g blackberries",
            "175g plain flour      110g cold butter",
            "100g demerara sugar   ½ tsp cinnamon",
            "2 tbsp caster sugar   ¼ tsp nutmeg",
            "¼ tsp sea salt        Custard to serve",
        ],
        "method_hdr": "METHOD (190C / FAN 170C / 40 MINS):",
        "method": [
            "1. Peel & slice apples; toss in dish",
            "   with blackberries, caster & spice.",
            "2. Rub butter into flour till crumbs",
            "   form, then stir through demerara.",
            "3. Scatter topping; bake 40 mins hot.",
        ],
        "footer": "BBC FOOD & DRINK   COUNTRY PUDDINGS",
    },
    {
        "title": "CORNISH SAFFRON TEA BUNS",
        "yield": "INGREDIENTS (MAKES 12 WARM BUNS):",
        "ing": [
            "450g strong wht flr   100g currants",
            "75g chilled butter    ¼ pint warm milk",
            "75g caster sugar      7g fast yeast",
            "1 good pinch saffron  ¼ tsp nutmeg",
            "50g mixed peel        ½ tsp fine salt",
        ],
        "method_hdr": "METHOD (200C / FAN 180C / 15 MINS):",
        "method": [
            "1. Steep saffron threads in hot milk",
            "   30 mins until bright amber gold.",
            "2. Rub butter into flour; add sugar,",
            "   yeast & saffron milk; knead 8 mins.",
            "3. Prove 1 hr, fold fruit, bake 15m.",
        ],
        "footer": "BBC FOOD & DRINK   WEST COUNTRY BAKE",
    },
]


def _build_p558_recipe(*, offline: bool = False) -> str:
    """Ceefax Kitchen Recipe of the Day using UK G0 fractions (½, ¼, ¾)."""
    div = _fun_divider(Ctrl.MOSAIC_YELLOW)
    r_idx = 0 if offline else (datetime.now(timezone.utc).toordinal() % len(_RECIPE_BANK))
    rec = _RECIPE_BANK[r_idx]
    rows: dict[int, str] = {
        0: format_header_ol0(0x558),
        1: format_banner_row(
            Ctrl.ALPHA_YELLOW, Ctrl.ALPHA_BLACK, "CEEFAX KITCHEN  RECIPE OF THE DAY 558"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}{str(rec['title'])[:37]}"
        ),
        4: " " * 40,
        5: div,
        6: format_coloured_text_row(Ctrl.ALPHA_CYAN, str(rec["yield"])[:39]),
    }
    for i, line in enumerate(rec["ing"]):  # type: ignore[arg-type]
        rows[7 + i] = format_coloured_text_row(Ctrl.ALPHA_WHITE, str(line)[:39])
    rows[13] = format_coloured_text_row(Ctrl.ALPHA_CYAN, str(rec["method_hdr"])[:39])
    for i, line in enumerate(rec["method"]):  # type: ignore[arg-type]
        rows[14 + i] = format_coloured_text_row(Ctrl.ALPHA_WHITE, str(line)[:39])
    rows.update({
        20: div,
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "STARS 550   LOTTERY 555   LETTERS 506"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, str(rec["footer"])[:39]
        ),
        24: format_fastext_ol24("Stars", "Lottery", "Letters", "Ent 500"),
    })
    return build_tti(
        PageSpec(
            page_number=0x558,
            description="Ceefax Kitchen Recipe of the Day",
            source_path="P558.tti",
            subpages=[
                SubpageSpec(
                    rows=rows,
                    fastext=FastextLinks(0x550, 0x555, 0x506, 0x500, 0x8FF, 0x100),
                )
            ],
        )
    )


def _art_rows_from_grid(
    start_row: int,
    colour_per_row: list[Ctrl],
    pixel_lines: list[str],
    *,
    separated: bool = False,
) -> dict[int, str]:
    """Convert `3 * K` ASCII pixel strings (width 72 -> 36 mosaic cells) into `K` OL rows."""
    assert len(pixel_lines) == 3 * len(colour_per_row)
    out: dict[int, str] = {}
    sep_prefix = esc(Ctrl.SEPARATED_MOSAICS) if separated else ""
    for idx, mos_col in enumerate(colour_per_row):
        band = pixel_lines[idx * 3 : (idx + 1) * 3]
        sixels = bitmap_to_mosaics(band)
        out[start_row + idx] = pad_ol_payload(f" {esc(mos_col)}{sep_prefix}{sixels}")
    return out


def _build_p560_mosaic_art_gallery() -> str:
    """4-subpage 2x3 sixel Teletext Art Exhibition."""
    fl = FastextLinks(0x540, 0x546, 0x568, 0x500, 0x8FF, 0x100)
    x28_gallery = build_x28_level25_packet(
        clut2_3_rgb12=[0x102],  # Rich twilight indigo screen frame on Level 2.5
        default_screen_colour=16,
        default_row_colour=16,
        black_bg_substitution=True,
    )

    # --- Artwork 1: Battersea Power Station at Dusk (12 rows = 36 subpixel lines x 72 wide) ---
    bat_grid = [
        "..............######................................######..............",
        "..........########....................................########..........",
        "........######............................................######........",
        "........##..............##....................##..............##........",
        "........##..............##....................##..............##........",
        "........####............##....................##............####........",
        "........####..........####....................####..........####........",
        "........####..........####....................####..........####........",
        "........####..........####....................####..........####........",
        "........####..........####....................####..........####........",
        "........####..........####....................####..........####........",
        "......######........######....................######........######......",
        "......######........######....................######........######......",
        "......######........######..################..######........######......",
        "....##########....####################################....##########....",
        "....################################################################....",
        "....####..####..####..####..################..####..####..####..####....",
        "....####..####..####..####..################..####..####..####..####....",
        "....################################################################....",
        "....####..####..####..####..####..####..####..####..####..####..####....",
        "....################################################################....",
        "..####################################################################..",
        "########################################################################",
        "........................................................................",
        "....########....########........########........########....########....",
        "........############................############........############....",
        "..########........########....########........########........########..",
        "......####............####........####............####....####..........",
        "..############....############....############....############..........",
        "........................................................................",
        "....####....####....####....####....####....####....####....####........",
        "........####....####....####....####....####....####....####....####....",
        "........................................................................",
        "......########........########........########........########..........",
        "........................................................................",
        "........................................................................",
    ]
    bat_cols = [
        Ctrl.MOSAIC_WHITE,   # drift smoke
        Ctrl.MOSAIC_WHITE,   # chimney tops
        Ctrl.MOSAIC_WHITE,   # upper flutes
        Ctrl.MOSAIC_WHITE,   # lower flutes
        Ctrl.MOSAIC_YELLOW,  # wash towers
        Ctrl.MOSAIC_RED,     # upper turbine hall
        Ctrl.MOSAIC_RED,     # lower turbine hall
        Ctrl.MOSAIC_RED,     # river wall
        Ctrl.MOSAIC_CYAN,    # Thames reflection 1
        Ctrl.MOSAIC_CYAN,    # Thames reflection 2
        Ctrl.MOSAIC_CYAN,    # Thames ripples
        Ctrl.MOSAIC_BLUE,    # deep water
    ]
    sub1: dict[int, str] = {
        0: format_header_ol0(0x560),
        1: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "CEEFAX ART GALLERY   SIXEL EXPO  1/4"
        ),
        2: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, '"BATTERSEA DUSK" - 2x3 WST MOSAICS'
        ),
        **_art_rows_from_grid(4, bat_cols, bat_grid),
        17: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Giles Gilbert Scott's four-chimney"
        ),
        18: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Thames silhouette in 72x36 sixels."
        ),
        20: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "Next frame: Concorde Supersonic (2/4)"
        ),
        22: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "QUIZ 540   JOKES 546   CHESS 568"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_WHITE, "TELETEXT BLOCK GRAPHICS EXHIBITION"
        ),
        24: format_fastext_ol24("Quiz 540", "Jokes 546", "Chess 568", "Ent 500"),
    }

    # --- Artwork 2: Concorde Supersonic Delta over the Atlantic ---
    conc_grid = [
        "..............................................................####......",
        "............................................................######......",
        "..........................................................########......",
        "......................................................############......",
        "..................................................################......",
        "..............................................####################......",
        "..........................................########################..##..",
        "....................................##############################....##",
        "............................####################################........",
        "....................##########################################..........",
        "............##############################################..............",
        "....##################################################..................",
        "######################........########################..................",
        "####........................################..########..................",
        "............................############........######..................",
        "........................############..............####..................",
        "....................############........................................",
        "................########................................................",
        "........................................................................",
        "........######..........######..........######..........######..........",
        "....##############..##############..##############..##############......",
        "..##################################################################....",
        "........................................................................",
        "......##########......##########......##########......##########........",
        "....##############..##############..##############..##############......",
        "........................................................................",
        "........................................................................",
        "....####....####....####....####....####....####....####....####........",
        "........####....####....####....####....####....####....####....####....",
        "........................................................................",
    ]
    conc_cols = [
        Ctrl.MOSAIC_WHITE,
        Ctrl.MOSAIC_WHITE,
        Ctrl.MOSAIC_WHITE,
        Ctrl.MOSAIC_WHITE,
        Ctrl.MOSAIC_WHITE,
        Ctrl.MOSAIC_YELLOW,  # Olympus 593 afterburner glow
        Ctrl.MOSAIC_CYAN,
        Ctrl.MOSAIC_CYAN,
        Ctrl.MOSAIC_CYAN,
        Ctrl.MOSAIC_BLUE,
    ]
    sub2: dict[int, str] = {
        0: format_header_ol0(0x560),
        1: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "CEEFAX ART GALLERY   SIXEL EXPO  2/4"
        ),
        2: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, '"MACH 2.02 ATLANTIC" - CONCORDE'
        ),
        **_art_rows_from_grid(4, conc_cols, conc_grid),
        16: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "BA001 climbing through 60,000 ft"
        ),
        17: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "between Heathrow and New York JFK."
        ),
        20: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "Next frame: Crystal Palace Mast (3/4)"
        ),
        22: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "QUIZ 540   JOKES 546   CHESS 568"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_WHITE, "TELETEXT BLOCK GRAPHICS EXHIBITION"
        ),
        24: format_fastext_ol24("Quiz 540", "Jokes 546", "Chess 568", "Ent 500"),
    }

    # --- Artwork 3: Crystal Palace Television Transmitter radiating VBI waves ---
    mast_grid = [
        "..................####............####............####..................",
        "..............####..............########..............####..............",
        "............##........####........####........####........##............",
        "..........##........##............####............##........##..........",
        "....................##............####............##....................",
        "..........##..........####........####........####..........##..........",
        "............####..................####..................####............",
        "................................######..................................",
        "................................##..##..................................",
        "................................######..................................",
        "..............................####..####................................",
        "..............................##########................................",
        "............................####..##..####..............................",
        "............................##############..............................",
        "..........................####....##....####............................",
        "..........................##################............................",
        "........................####......##......####..........................",
        "........................######################..........................",
        "......................####........##........####........................",
        "......................##########################........................",
        "....................####..........##..........####......................",
        "..................######........######........######....................",
        "............##############################################..............",
        "......##########################################################........",
        "..##################################################################....",
        "########################################################################",
        "........................................................................",
        "....##..##..####..##..####..##..##..####..##..##..####..##..####..##....",
        "....######..####..##..####..######..####..######..####..##..####..##....",
        "........................................................................",
    ]
    mast_cols = [
        Ctrl.MOSAIC_CYAN,     # outer VBI carrier rings
        Ctrl.MOSAIC_MAGENTA,  # inner VBI pulse rings
        Ctrl.MOSAIC_YELLOW,   # UHF radiating beacon
        Ctrl.MOSAIC_WHITE,    # steel lattice upper
        Ctrl.MOSAIC_WHITE,    # steel lattice mid-upper
        Ctrl.MOSAIC_WHITE,    # steel lattice mid-lower
        Ctrl.MOSAIC_WHITE,    # steel lattice base legs
        Ctrl.MOSAIC_GREEN,    # Sydenham Hill ridge
        Ctrl.MOSAIC_GREEN,    # Crystal Palace Park
        Ctrl.MOSAIC_YELLOW,   # South London night lights
    ]
    sub3: dict[int, str] = {
        0: format_header_ol0(0x560),
        1: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "CEEFAX ART GALLERY   SIXEL EXPO  3/4"
        ),
        2: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, '"LINES 17 & 18" - CRYSTAL PALACE TX'
        ),
        **_art_rows_from_grid(4, mast_cols, mast_grid),
        16: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "6.9375 Mbit/s NRZ teletext bursts"
        ),
        17: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "beaming across London from SE19."
        ),
        20: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "Next frame: Intel 8085A Silicon (4/4)"
        ),
        22: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "QUIZ 540   JOKES 546   CHESS 568"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_WHITE, "TELETEXT BLOCK GRAPHICS EXHIBITION"
        ),
        24: format_fastext_ol24("Quiz 540", "Jokes 546", "Chess 568", "Ent 500"),
    }

    # --- Artwork 4: Intel 8085A 40-Pin Ceramic/Gold DIP Microprocessor ---
    ic_grid = [
        "........##..##..##..##..##..##..##..##..##..##..##..##..##..##..........",
        "........##..##..##..##..##..##..##..##..##..##..##..##..##..##..........",
        "......##########################################################........",
        "......##########################################################........",
        "......####..................................................####........",
        "......##....##############################################....##........",
        "......##....##..........####....####....####..######....##....##........",
        "......######..........##..##..##..##..##..##..##........##....##........",
        "......######..........####....##..##..####....######....##....##........",
        "......##....##........##..##..##..##..##..##......##....##....##........",
        "......##....##..........####....####....####..######....##....##........",
        "......##....##############################################....##........",
        "......####..................................................####........",
        "......##########################################################........",
        "......##########################################################........",
        "........##..##..##..##..##..##..##..##..##..##..##..##..##..##..........",
        "........##..##..##..##..##..##..##..##..##..##..##..##..##..##..........",
        "........................................................................",
    ]
    ic_cols = [
        Ctrl.MOSAIC_CYAN,    # top DIP pins + package edge
        Ctrl.MOSAIC_WHITE,   # ceramic body bevel
        Ctrl.MOSAIC_YELLOW,  # gold lid + '8085' die legend upper
        Ctrl.MOSAIC_YELLOW,  # gold lid + '8085' die legend lower
        Ctrl.MOSAIC_WHITE,   # ceramic body lower bevel
        Ctrl.MOSAIC_CYAN,    # bottom DIP pins
    ]
    sub4: dict[int, str] = {
        0: format_header_ol0(0x560),
        1: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "CEEFAX ART GALLERY   SIXEL EXPO  4/4"
        ),
        2: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, '"CERAMIC 8085A" - 1980 LAB TRIBUTE'
        ),
        **_art_rows_from_grid(5, ic_cols, ic_grid),
        13: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Dedicated to 1980 home-built Intel"
        ),
        14: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "8080/8085 teletext decoders driving"
        ),
        15: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "960-byte SAA5050 frame buffers."
        ),
        17: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "Inspect live 8085 registers on P888!"
        ),
        20: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Cycle returns to Battersea (1/4)."
        ),
        22: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "8085 LAB 888   MICRO 700   QUIZ 540"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_WHITE, "TELETEXT BLOCK GRAPHICS EXHIBITION"
        ),
        24: format_fastext_ol24("Quiz 540", "Jokes 546", "Chess 568", "Ent 500"),
    }

    return build_tti(
        PageSpec(
            page_number=0x560,
            description="Teletext Sixel Mosaic Art Gallery",
            source_path="P560.tti",
            subpages=[
                SubpageSpec(rows=sub1, fastext=fl, cycle_seconds=16, extra_packets=[x28_gallery]),
                SubpageSpec(rows=sub2, fastext=fl, cycle_seconds=16, extra_packets=[x28_gallery]),
                SubpageSpec(rows=sub3, fastext=fl, cycle_seconds=16, extra_packets=[x28_gallery]),
                SubpageSpec(rows=sub4, fastext=fl, cycle_seconds=16, extra_packets=[x28_gallery]),
            ],
        )
    )


_CHESS_BANK: list[dict[str, object]] = [
    {
        "white_desc": "White: Ke4, Qh4, Rg3, Nf6 (UPPER)",
        "black_desc": "Black: Kh8, Bf8, Pawns e7, h7 (lower)",
        "pieces": {"e4": "K", "h4": "Q", "g3": "R", "f6": "N", "h8": "k", "f8": "b", "e7": "p", "h7": "p"},
        "key_1": "KEY: 1.Qh6! Bxh6 2.Rg8# (1...Bg7",
        "key_2": "2.Qxg7#; 1...exf6 2.Qxf8#; 2.Qxh7#)",
    },
    {
        "white_desc": "White: Kc5, Rh7, Ba6, Pb5 (UPPER)",
        "black_desc": "Black: Ka8, Pawn b7 (lower)",
        "pieces": {"c5": "K", "h7": "R", "a6": "B", "b5": "P", "a8": "k", "b7": "p"},
        "key_1": "KEY: 1.Kb6! (pure Morphy zugzwang:",
        "key_2": "1...Kb8 2.Rh8++; 1...bxa6 2.Rh8++)",
    },
    {
        "white_desc": "White: Kg1, Qe1, Nf4, Nf6 (UPPER)",
        "black_desc": "Black: Kh8, Rg8, Pawns g7, h7 (lower)",
        "pieces": {"g1": "K", "e1": "Q", "f4": "N", "f6": "N", "h8": "k", "g8": "r", "g7": "p", "h7": "p"},
        "key_1": "KEY: 1.Ng6+! hxg6 (only reply:",
        "key_2": "h-file opened!) 2.Qh4++ checkmate!",
    },
    {
        "white_desc": "White: Kf6, Re3, Bd5, Ng5 (UPPER)",
        "black_desc": "Black: Kh8, Bg8, Pawn h7 (lower)",
        "pieces": {"f6": "K", "e3": "R", "d5": "B", "g5": "N", "h8": "k", "g8": "b", "h7": "p"},
        "key_1": "KEY: 1.Re8! (pins bishop on g8:",
        "key_2": "1...h6 or h5 2.Rxg8++ checkmate!)",
    },
    {
        "white_desc": "White: Kd7, Qd4, Nf4, Pf6 (UPPER)",
        "black_desc": "Black: Kf7, Pawn e5 (lower)",
        "pieces": {"d7": "K", "d4": "Q", "f4": "N", "f6": "P", "f7": "k", "e5": "p"},
        "key_1": "KEY: 1.Qg1! (quiet corner wait:",
        "key_2": "1...Kf8/e4 2.Qg7++; Kf6 2.Qg6++)",
    },
    {
        "white_desc": "White: Kd8, Qg4, Rf8, Bd4 (UPPER)",
        "black_desc": "Black: Kh6, Rf6, Pawns d5, e6 (lower)",
        "pieces": {"d8": "K", "g4": "Q", "f8": "R", "d4": "B", "h6": "k", "f6": "r", "d5": "p", "e6": "p"},
        "key_1": "KEY: 1.Bxf6! (decisive rook capture:",
        "key_2": "1...Kh7 2.Qg7++; 1...e5/d4 2.Rh8++)",
    },
    {
        "white_desc": "White: Kd7, Qe8, Rd5, Bg8 (UPPER)",
        "black_desc": "Black: Kh6, Pawns f4, f7 (lower)",
        "pieces": {"d7": "K", "e8": "Q", "d5": "R", "g8": "B", "h6": "k", "f4": "p", "f7": "p"},
        "key_1": "KEY: 1.Qe5! (centralising zugzwang:",
        "key_2": "1...Kg6/f3 2.Qg5++; 1...f6 2.Qxf6++)",
    },
    {
        "white_desc": "White: Kh4, Qe8, Rd5, Be6 (UPPER)",
        "black_desc": "Black: Kf6, Nh5, Pawn f7 (lower)",
        "pieces": {"h4": "K", "e8": "Q", "d5": "R", "e6": "B", "f6": "k", "h5": "n", "f7": "p"},
        "key_1": "KEY: 1.Rg5! (quiet knight pin:",
        "key_2": "1...Nh5 mv 2.Qf7++; fxe6 2.Qf8++)",
    },
]


def _build_p561_animation_flipbook() -> str:
    """P561: 6-frame fast-cycle (CT,2,T) 2x3 sixel rocket & beacon animation."""
    fl = FastextLinks(0x560, 0x568, 0x540, 0x500, 0x8FF, 0x100)
    x28_space = build_x28_level25_packet(
        clut2_3_rgb12=[0x002],
        default_screen_colour=16,
        default_row_colour=16,
        black_bg_substitution=True,
    )
    stars = [
        (3, 8), (5, 58), (8, 16), (11, 64), (14, 10), (17, 52),
        (21, 22), (24, 62), (2, 34), (9, 44), (20, 48), (27, 14),
    ]

    subs: list[SubpageSpec] = []
    for frame_i in range(6):
        w, h = 72, 30
        grid = [["." for _ in range(w)] for _ in range(h)]

        # Twinkling stars rotating brightness/positions across 6 frames
        for s_idx, (sr, sc) in enumerate(stars):
            if (s_idx + frame_i) % 3 != 0:
                grid[sr % h][sc % w] = "#"
                grid[sr % h][(sc + 1) % w] = "#"

        # Crescent Moon at top right drifting subtly
        moon_x = 58
        moon_y = 6
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                if dx * dx + dy * dy <= 16 and not (dx - 2) * (dx - 2) + dy * dy <= 12:
                    if 0 <= moon_y + dy < h and 0 <= moon_x + dx < w:
                        grid[moon_y + dy][moon_x + dx] = "#"

        # Launch pad & Horizon hills at bottom (rows 26..29)
        for col in range(w):
            grid[27][col] = "#" if col % 2 == 0 or col < 24 or col > 48 else "."
            grid[28][col] = "#"
            grid[29][col] = "#"

        # Ascending rocket sliding up rows & pulsing exhaust tail
        base_y = 22 - frame_i * 3
        cx = 26 + frame_i * 2
        rocket_pts = [
            (-4, 0), (-3, -1), (-3, 0), (-3, 1),
            (-2, -1), (-2, 0), (-2, 1),
            (-1, -1), (-1, 0), (-1, 1),
            (0, -2), (0, -1), (0, 0), (0, 1), (0, 2),
            (1, -2), (1, 0), (1, 2),
        ]
        for dr, dc in rocket_pts:
            rr, cc = base_y + dr, cx + dc
            if 0 <= rr < h and 0 <= cc < w:
                grid[rr][cc] = "#"

        # Animated exhaust plume underneath rocket
        plume_len = 2 + (frame_i % 3) * 2
        for p_r in range(2, 2 + plume_len):
            for p_c in (-1, 0, 1) if p_r % 2 == 0 else (0,):
                rr, cc = base_y + p_r, cx + p_c
                if 0 <= rr < 27 and 0 <= cc < w:
                    grid[rr][cc] = "#"

        pixel_lines = ["".join(row) for row in grid]
        row_cols = [
            Ctrl.MOSAIC_CYAN, Ctrl.MOSAIC_YELLOW, Ctrl.MOSAIC_YELLOW,
            Ctrl.MOSAIC_WHITE, Ctrl.MOSAIC_WHITE, Ctrl.MOSAIC_RED,
            Ctrl.MOSAIC_RED, Ctrl.MOSAIC_YELLOW, Ctrl.MOSAIC_GREEN, Ctrl.MOSAIC_GREEN,
        ]
        art = _art_rows_from_grid(6, row_cols, pixel_lines, separated=False)

        rows: dict[int, str] = {
            0: format_header_ol0(0x561),
            1: format_banner_row(
                Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, f"CEEFAX ANIMATION   ROCKET LAUNCH {frame_i + 1}/6"
            ),
            3: pad_ol_payload(
                f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}LIVE TELETEXT FLIPBOOK (2s VBI)"
            ),
            4: " " * 40,
            **art,
            17: format_coloured_text_row(
                Ctrl.ALPHA_YELLOW,
                f" STAGE {frame_i + 1}/6: ORBIT VECTOR T+{frame_i * 2:02d} SEC",
            ),
            19: pad_ol_payload(
                f"{esc(Ctrl.ALPHA_RED)}{esc(Ctrl.FLASH)}* TRANSMITTING CT,2,T LIVE FRAME *"
            ),
            20: format_coloured_text_row(
                Ctrl.ALPHA_CYAN, "Press HOLD (H) to freeze animation."
            ),
            22: format_banner_row(
                Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "GALLERY 560  CHESS 568  8085 LAB 888"
            ),
            23: format_banner_row(
                Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "HARDWARE FLIPBOOK & FLASH DEMO"
            ),
            24: format_fastext_ol24("Art 560", "Chess 568", "Quiz 540", "Ent 500"),
        }
        subs.append(
            SubpageSpec(
                rows=rows,
                fastext=fl,
                cycle_seconds=2,
                cycle_mode="T",
                extra_packets=[x28_space],
            )
        )

    return build_tti(
        PageSpec(
            page_number=0x561,
            description="Animated Teletext Sixel Flipbook",
            source_path="P561.tti",
            subpages=subs,
        )
    )


def _render_chess_board_rows(
    pieces: dict[str, str],
) -> tuple[list[tuple[Ctrl, str]], list[int]]:
    """Render 8 algebraic chess rows plus Level 2.5 X/26 checkerboard & piece colours."""
    out: list[tuple[Ctrl, str]] = []
    triplets: list[int] = []
    for r_offset, rank in enumerate(range(8, 0, -1)):
        row_num = 6 + r_offset
        cells: list[str] = []
        has_upper = False
        triplets.append(x26_set_row(row_num, 0))
        for file_idx, file_ch in enumerate("abcdefgh"):
            p = pieces.get(f"{file_ch}{rank}", ".")
            if p.isupper():
                has_upper = True
            cells.append(p)
            start_col = 6 + file_idx * 3
            is_light = (rank + file_idx) % 2 == 0
            triplets.append(x26_bg_colour(start_col, 18 if is_light else 17))
            if p == ".":
                triplets.append(x26_fg_colour(start_col + 1, 22 if is_light else 21))
            elif p.isupper():
                triplets.append(x26_fg_colour(start_col + 1, 19))
            else:
                triplets.append(x26_fg_colour(start_col + 1, 20))
        triplets.append(x26_bg_colour(30, 0))
        triplets.append(x26_fg_colour(30, 6 if has_upper else 7))
        col = Ctrl.ALPHA_CYAN if has_upper else Ctrl.ALPHA_WHITE
        line = f"  {rank} : " + "  ".join(cells) + " :"
        out.append((col, line))
    return out, triplets


def _build_p568_chess(*, offline: bool = False) -> str:
    """BBC Ceefax 568 Chess Column + Verified Mate-in-Two Diagram (Level 2.5 checkerboard)."""
    c_idx = 0 if offline else (datetime.now(timezone.utc).toordinal() % len(_CHESS_BANK))
    prob = _CHESS_BANK[c_idx]
    pieces: dict[str, str] = prob["pieces"]  # type: ignore[assignment]
    board_rows, x26_board = _render_chess_board_rows(pieces)

    rows: dict[int, str] = {
        0: format_header_ol0(0x568),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   CHESS COLUMN 568"
        ),
        2: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "DAILY PROBLEM: WHITE TO MATE IN TWO"
        ),
        3: format_coloured_text_row(Ctrl.ALPHA_CYAN, str(prob["white_desc"])[:39]),
        4: format_coloured_text_row(Ctrl.ALPHA_WHITE, str(prob["black_desc"])[:39]),
    }
    for i, (col, text_line) in enumerate(board_rows):
        rows[6 + i] = format_coloured_text_row(col, text_line[:39])
    rows.update({
        14: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "      a  b  c  d  e  f  g  h"
        ),
        16: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "Press REVEAL for key move & mates:"
        ),
        17: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_GREEN)}{esc(Ctrl.CONCEAL)}{str(prob['key_1'])[:36]}"
        ),
        18: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_GREEN)}{esc(Ctrl.CONCEAL)}{str(prob['key_2'])[:36]}"
        ),
        20: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Flipbook 561        Art Gallery 560"
        ),
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "QUIZ 540   FLIP 561   GALLERY 560"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "CEEFAX CHESS   BRITISH CHESS FED."
        ),
        24: format_fastext_ol24("Quiz 540", "Jokes 546", "Art 560", "Ent 500"),
    })
    # Level 2.5 CLUT 2: 16=Black, 17=Dark square #354, 18=Light square #786,
    # 19=White piece #FFE, 20=Black piece #F84, 21=Dark dot #687, 22=Light dot #454
    x28_chess = build_x28_level25_packet(
        clut2_3_rgb12=[0x000, 0x354, 0x786, 0xFFE, 0xF84, 0x687, 0x454],
        default_screen_colour=0,
        default_row_colour=0,
        black_bg_substitution=False,
    )
    return build_tti(
        PageSpec(
            page_number=0x568,
            description="Ceefax Chess Column and Mate in Two",
            source_path="P568.tti",
            subpages=[
                SubpageSpec(
                    rows=rows,
                    fastext=FastextLinks(0x540, 0x546, 0x560, 0x500, 0x8FF, 0x100),
                    extra_packets=[x28_chess, *build_x26_packets(x26_board)],
                )
            ],
        )
    )


def _build_p570_newsround() -> str:
    div = _fun_divider(Ctrl.MOSAIC_GREEN)
    sub1: dict[int, str] = {
        0: format_header_ol0(0x570),
        1: format_banner_row(
            Ctrl.ALPHA_GREEN, Ctrl.ALPHA_BLACK, "CBBC CEEFAX   NEWSROUND 570      1/2"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}SCHOOLS LOG WINTER GARDEN BIRDS"
        ),
        4: " " * 40,
        5: div,
        7: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "More than 1,400 primary schools across"
        ),
        8: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Britain are counting robins, starlings,"
        ),
        9: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "and redwings in this month's playground"
        ),
        10: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "wildlife watch."
        ),
        12: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Bird ringers say Scandinavian thrushes"
        ),
        13: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "arrive in UK hedgerows whenever frost"
        ),
        14: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "hardens berry fields across Norway."
        ),
        16: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "FACTFILE: Redwings fly at night using"
        ),
        17: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "starlight and faint high-pitched calls."
        ),
        19: div,
        20: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Space & Geminid meteors on subpage 2/2."
        ),
        22: format_banner_row(
            Ctrl.ALPHA_GREEN, Ctrl.ALPHA_BLACK, "QUIZ 540   GAMES 527   SCI-TECH 154"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "NEWSROUND   BBC1 WEEKDAYS 17:05"
        ),
        24: format_fastext_ol24("Quiz 540", "Games", "Sci-Tech", "Main Idx"),
    }

    sub2: dict[int, str] = {
        0: format_header_ol0(0x570),
        1: format_banner_row(
            Ctrl.ALPHA_GREEN, Ctrl.ALPHA_BLACK, "CBBC CEEFAX   NEWSROUND SPACE    2/2"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}GEMINID METEORS LIGHT DECEMBER SKY"
        ),
        4: " " * 40,
        5: div,
        7: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Skywatchers across dark-sky parks in"
        ),
        8: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Galloway, Exmoor, and Eryri can spot"
        ),
        9: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "up to sixty shooting stars an hour"
        ),
        10: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "during December's Geminid peak."
        ),
        12: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Unlike most meteor showers, the"
        ),
        13: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Geminids come from rocky asteroid"
        ),
        14: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "3200 Phaethon rather than an icy comet."
        ),
        16: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "TIP: Wrap up warm, skip binoculars,"
        ),
        17: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "and let eyes adapt for twenty minutes."
        ),
        19: div,
        20: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Playground Birdwatch on subpage 1/2."
        ),
        22: format_banner_row(
            Ctrl.ALPHA_GREEN, Ctrl.ALPHA_BLACK, "QUIZ 540   GAMES 527   SCI-TECH 154"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "NEWSROUND   BBC1 WEEKDAYS 17:05"
        ),
        24: format_fastext_ol24("Quiz 540", "Games", "Sci-Tech", "Main Idx"),
    }

    fl = FastextLinks(0x540, 0x527, 0x154, 0x100, 0x8FF, 0x100)
    return build_tti(
        PageSpec(
            page_number=0x570,
            description="Newsround Youth News and Space",
            source_path="P570.tti",
            subpages=[SubpageSpec(rows=sub1, fastext=fl), SubpageSpec(rows=sub2, fastext=fl)],
        )
    )


_GARDEN_BY_MONTH: list[dict[str, object]] = [
    {
        "season": "JANUARY - DEEP WINTER PLANNER",
        "jobs": [
            "Wash greenhouse glazing & seed pots.",
            "Prune apple & pear trees in dry spell",
            "Place seed potatoes in trays to chit.",
        ],
        "sow": [
            "Warm bench: sweet peas, chillies.",
            "Check stored Dahlia tubers & apples.",
        ],
        "harvest": [
            "Winter leeks, kale, parsnips.",
            "Force rhubarb crowns under buckets.",
        ],
        "tip": "Spread sharp grit on icy paths.",
    },
    {
        "season": "FEBRUARY - EARLY STIRRINGS",
        "jobs": [
            "Stand seed potatoes in cool light.",
            "Clean compost bins & turn top layer.",
            "Warm outdoor soil early under fleece.",
        ],
        "sow": [
            "Indoor tray: tomatoes, leeks, lettuce",
            "Direct (mild days): broad beans, peas",
        ],
        "harvest": [
            "Purple sprouting broccoli & kale.",
            "Artichokes & hardy winter spinach.",
        ],
        "tip": "Place slug traps inside cloches.",
    },
    {
        "season": "MARCH - SPRING EQUINOX SOWING",
        "jobs": [
            "Plant onion sets, shallots & garlic.",
            "Mow lawns on high cut; edge borders.",
            "Finish pruning bush & climbing roses.",
        ],
        "sow": [
            "Beds: carrots, parsnips, radish, peas",
            "Glasshouse: peppers, sweet basil.",
        ],
        "harvest": [
            "Spring greens, broccoli & rhubarb.",
            "Overwintered salads from cold frames.",
        ],
        "tip": "Guard shoots on frosty nights.",
    },
    {
        "season": "APRIL - MAIN SPRING PLANTING",
        "jobs": [
            "Plant maincrop spuds in 35cm drills.",
            "Stake tall clumps & hoe flower beds.",
            "Top-dress fruit bushes with compost.",
        ],
        "sow": [
            "Beds: beetroot, chard, spinach.",
            "Indoors: courgettes & sweetcorn.",
        ],
        "harvest": [
            "Outdoor rhubarb & asparagus spears.",
            "Spicy rocket & cut herb foliage.",
        ],
        "tip": "Water new fruit trees in drought.",
    },
    {
        "season": "MAY - HARDEN OFF & WATCH FROST",
        "jobs": [
            "Earth up emerging potato foliage.",
            "Erect bamboo canes for runner beans.",
            "Damp down greenhouse paths in warmth.",
        ],
        "sow": [
            "After last frost: French runners.",
            "Outdoors: squash & sweetcorn blocks.",
        ],
        "harvest": [
            "Early lettuce, spring onions, radish.",
            "Gooseberries & new broad beans.",
        ],
        "tip": "Keep fleece handy for May frost.",
    },
    {
        "season": "JUNE - PEAK GROWTH & PINCHING",
        "jobs": [
            "Pinch out tomato side-shoots weekly.",
            "Tie cordon vines & sweet peas up.",
            "Net fruiting strawberries & currants.",
        ],
        "sow": [
            "Successional lettuce, radish & dill.",
            "Direct: Florence fennel & pak choi.",
        ],
        "harvest": [
            "New potatoes, berries & broad beans.",
            "Peas in the pod & young courgettes.",
        ],
        "tip": "Water pot bases at dusk, not leaf.",
    },
    {
        "season": "JULY - SUMMER HARVEST & FEED",
        "jobs": [
            "Feed tomatoes weekly with potash.",
            "Summer-prune plums & espalier fruit.",
            "Hoe dry weeds before seedheads form.",
        ],
        "sow": [
            "Winter greens: cabbage & turnips.",
            "Quick-crop coriander & wild rocket.",
        ],
        "harvest": [
            "Courgettes, runner beans & currants.",
            "Raspberries, shallots & early onions",
        ],
        "tip": "Deadhead roses weekly for blooms.",
    },
    {
        "season": "AUGUST - LATE SUMMER PICKING",
        "jobs": [
            "Lift & dry onions in sunny warm air.",
            "Prune fruited summer raspberry canes.",
            "Save dry poppy & marigold seedheads.",
        ],
        "sow": [
            "Overwintering spinach & lamb lettuce.",
            "Japanese onions & mustard manure.",
        ],
        "harvest": [
            "Sweetcorn, ripe tomatoes & plums.",
            "Maincrop spuds, apples & blackberries",
        ],
        "tip": "Mulch beans well in dry spells.",
    },
    {
        "season": "SEPTEMBER - AUTUMN STORE & BULBS",
        "jobs": [
            "Plant daffodils, crocus & alliums.",
            "Scarify & aerate tired summer lawns.",
            "Lift maincrop spuds into hessian.",
        ],
        "sow": [
            "Cold frame: winter lettuce & parsley.",
            "Plant hardy spring greens outdoors.",
        ],
        "harvest": [
            "Orchard apples, pears, figs & squash.",
            "Late runner beans & sweet peppers.",
        ],
        "tip": "Wash green algae off autumn glass.",
    },
    {
        "season": "OCTOBER - TIDY, COMPOST & GARLIC",
        "jobs": [
            "Plant garlic cloves & autumn onions.",
            "Dig over beds; spread leafmould.",
            "Lift tender cannas & dahlia tubers.",
        ],
        "sow": [
            "Outdoor overwinter peas & broad bean",
            "Divide established rhubarb & chives.",
        ],
        "harvest": [
            "Pumpkins, Bramleys, beetroot, celeric",
            "Walnuts, quince & sweet chestnuts.",
        ],
        "tip": "Lag outdoor taps ahead of frosts.",
    },
    {
        "season": "NOVEMBER - BARE-ROOT & LEAFMOULD",
        "jobs": [
            "Plant bare-root trees, roses & hedge.",
            "Gather fallen oak leaves for compost.",
            "Raise clay & terracotta pots on feet.",
        ],
        "sow": [
            "Early winter broad beans in cloches.",
            "Pot forced hyacinth & paperwhites.",
        ],
        "harvest": [
            "Leeks & frost-sweetened parsnips.",
            "Sprouts, red cabbage & tender swede.",
        ],
        "tip": "Grease-band orchard tree trunks.",
    },
    {
        "season": "DECEMBER - WINTER REST & CHORES",
        "jobs": [
            "Prune outdoor acers, vines & apples.",
            "Clean, oil & sharpen spades & blades",
            "Bubble-wrap cold frames in frost.",
        ],
        "sow": [
            "Microgreens & cress on windowsills;",
            "sketch next spring's crop rotation.",
        ],
        "harvest": [
            "Christmas sprouts, leeks, parsnips",
            "& dark green hardy Cavolo Nero kale.",
        ],
        "tip": "Keep garden bird feeders stocked.",
    },
]


def _build_p559_gardening(*, offline: bool = False) -> str:
    """P559 BBC Ceefax Gardening & Allotment Calendar (monthly UK guide)."""
    div = _fun_divider(Ctrl.MOSAIC_GREEN)
    month_idx = 11 if offline else (datetime.now(timezone.utc).month - 1) % 12
    cal = _GARDEN_BY_MONTH[month_idx]
    rows: dict[int, str] = {
        0: format_header_ol0(0x559),
        1: format_banner_row(
            Ctrl.ALPHA_GREEN, Ctrl.ALPHA_BLACK, "BBC CEEFAX   GARDENERS' GUIDE 559"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}{str(cal['season'])[:37]}"
        ),
        4: " " * 40,
        5: div,
        6: format_coloured_text_row(Ctrl.ALPHA_GREEN, "JOBS THIS MONTH:"),
    }
    rr = 7
    for line in cal["jobs"]:  # type: ignore[attr-defined]
        rows[rr] = format_coloured_text_row(Ctrl.ALPHA_WHITE, f"* {str(line)[:37]}")
        rr += 1
    rows[rr] = format_coloured_text_row(Ctrl.ALPHA_CYAN, "SOW & PLANT:")
    rr += 1
    for line in cal["sow"]:  # type: ignore[attr-defined]
        rows[rr] = format_coloured_text_row(Ctrl.ALPHA_WHITE, f"  {str(line)[:37]}")
        rr += 1
    rows[rr] = format_coloured_text_row(Ctrl.ALPHA_YELLOW, "HARVEST BASKET:")
    rr += 1
    for line in cal["harvest"]:  # type: ignore[attr-defined]
        rows[rr] = format_coloured_text_row(Ctrl.ALPHA_WHITE, f"  {str(line)[:37]}")
        rr += 1
    if rr < 19:
        rows[rr] = " " * 40
    rows.update({
        19: div,
        20: format_coloured_text_row(Ctrl.ALPHA_GREEN, f"TIP: {str(cal['tip'])[:34]}"),
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "RECIPES 558   WEATHER 401   FROST 403"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "BBC GARDENERS' WORLD & RHS CALENDAR"
        ),
        24: format_fastext_ol24("Recipes", "Weather", "5-Day", "Ent 500"),
    })
    return build_tti(
        PageSpec(
            page_number=0x559,
            description="Ceefax Gardening and Allotment Calendar",
            source_path="P559.tti",
            subpages=[
                SubpageSpec(
                    rows=rows,
                    fastext=FastextLinks(0x558, 0x401, 0x403, 0x500, 0x8FF, 0x100),
                )
            ],
        )
    )


def build_feature_pages(*, offline: bool = False) -> dict[str, str]:
    """Build all Magazine 5 Fun Palace, Games, Jokes, Art, Chess, Garden, and Newsround pages."""
    out: dict[str, str] = {
        "P506.tti": _build_p506_backchat(),
        "P527.tti": _build_p527_games_reviews(),
        "P528.tti": _build_p528_top40_charts(offline=offline),
        "P535.tti": _build_p535_ceefax_music(),
        "P546.tti": _build_p546_jokes_and_riddles(offline=offline),
        "P558.tti": _build_p558_recipe(offline=offline),
        "P559.tti": _build_p559_gardening(offline=offline),
        "P560.tti": _build_p560_mosaic_art_gallery(),
        "P561.tti": _build_p561_animation_flipbook(),
        "P568.tti": _build_p568_chess(offline=offline),
        "P570.tti": _build_p570_newsround(),
    }
    out.update(_build_fastext_quiz_pages())
    return out
