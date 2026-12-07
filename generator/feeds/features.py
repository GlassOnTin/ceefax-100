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

from generator.tti_builder import (
    Ctrl,
    FastextLinks,
    PageSpec,
    SubpageSpec,
    bitmap_to_mosaics,
    build_tti,
    build_x28_level25_packet,
    esc,
    format_banner_row,
    format_coloured_text_row,
    format_fastext_ol24,
    format_header_ol0,
    pad_ol_payload,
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


def _build_p528_top40_charts() -> str:
    div = _fun_divider(Ctrl.MOSAIC_CYAN)
    singles = [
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
    sub1: dict[int, str] = {
        0: format_header_ol0(0x528),
        1: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "BBC RADIO 1   UK TOP SINGLES 528 1/2"
        ),
        2: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "TW  LW   ARTIST / TITLE"
        ),
        3: div,
    }
    for idx, (tw, lw, move, artist, song) in enumerate(singles):
        col = Ctrl.ALPHA_YELLOW if idx < 3 else (Ctrl.ALPHA_WHITE if idx % 2 == 0 else Ctrl.ALPHA_CYAN)
        # Note: '^' maps to UK G0 up-arrow (0x5E) on SAA5050!
        entry = f"{tw} {lw}{move} {artist[:15]:<15s} {song[:13]:<13s}"
        sub1[4 + idx] = format_coloured_text_row(col, entry[:39])
    sub1[17] = div
    sub1[18] = format_coloured_text_row(
        Ctrl.ALPHA_YELLOW, "^ Climber   * New Entry in Top 40"
    )
    sub1[20] = format_coloured_text_row(
        Ctrl.ALPHA_WHITE, "UK Official Top Albums on subpage 2/2."
    )
    sub1[22] = format_banner_row(
        Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "CEEFAX MUSIC 535  RADIO 640  ENT 500"
    )
    sub1[23] = format_banner_row(
        Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_WHITE, "COMPILED BY OFFICIAL CHARTS COMPANY"
    )
    sub1[24] = format_fastext_ol24("CfxMusic", "Radio", "Films", "Ent 500")

    albums = [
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
    sub2: dict[int, str] = {
        0: format_header_ol0(0x528),
        1: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "BBC RADIO 1   UK TOP ALBUMS 528  2/2"
        ),
        2: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "TW  LW   ARTIST / ALBUM"
        ),
        3: div,
    }
    for idx, (tw, lw, move, artist, album) in enumerate(albums):
        col = Ctrl.ALPHA_YELLOW if idx < 3 else (Ctrl.ALPHA_WHITE if idx % 2 == 0 else Ctrl.ALPHA_CYAN)
        entry = f"{tw} {lw}{move} {artist[:15]:<15s} {album[:13]:<13s}"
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
        Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_WHITE, "COMPILED BY OFFICIAL CHARTS COMPANY"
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


def _build_p546_jokes_and_riddles() -> str:
    """3-subpage Fun Palace Jokes & Riddles with CONCEAL/REVEAL punchlines."""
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

    pages_data = [
        [
            (
                "Why did the scarecrow win a BAFTA?",
                "He was outstanding in his field!",
            ),
            (
                "Why do teletext editors hate stairs?",
                "They prefer 24 flat rows on one level!",
            ),
            (
                "What do you call a sheep in Dover?",
                "A woolly jumper waiting for a ferry!",
            ),
        ],
        [
            (
                "Why did the capacitor kiss the diode?",
                "He just could not resistor!",
            ),
            (
                "What is an astronaut's favourite key?",
                "The space bar (column 0x20)!",
            ),
            (
                "Why was six afraid of seven on BBC1?",
                "Because 700 ate 800's telesoftware!",
            ),
        ],
        [
            (
                "RIDDLE: What has cities, no houses;",
                "forests, no trees; sea, no fish?",
                "Page 401 - a map!",
            ),
            (
                "RIDDLE: The more of me you take,",
                "the more you leave behind. What am I?",
                "Footsteps!",
            ),
        ],
    ]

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


def _build_p558_recipe() -> str:
    """Ceefax Kitchen Recipe of the Day using UK G0 fractions (½, ¼, ¾)."""
    div = _fun_divider(Ctrl.MOSAIC_YELLOW)
    rows: dict[int, str] = {
        0: format_header_ol0(0x558),
        1: format_banner_row(
            Ctrl.ALPHA_YELLOW, Ctrl.ALPHA_BLACK, "CEEFAX KITCHEN  RECIPE OF THE DAY 558"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}STICKY GINGER PARKIN (YORKSHIRE)"
        ),
        4: " " * 40,
        5: div,
        6: format_coloured_text_row(Ctrl.ALPHA_CYAN, "INGREDIENTS (SERVES 8 - 20CM TIN):"),
        7: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "200g medium oatmeal   100g plain flour"
        ),
        8: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "100g butter           100g dark sugar"
        ),
        9: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "200g black treacle    1½ tsp ginger"
        ),
        10: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "¾ tsp mixed spice     ¼ pint milk"
        ),
        11: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "1 beaten egg          ½ tsp bicarb"
        ),
        13: format_coloured_text_row(Ctrl.ALPHA_CYAN, "METHOD (160C / FAN 140C / GAS 3):"),
        14: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "1. Melt butter, sugar & treacle gently."
        ),
        15: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "2. Stir oatmeal, flour & ginger in bowl"
        ),
        16: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "   then fold in warm syrup, egg & milk"
        ),
        17: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "   whisked with ½ tsp bicarbonate."
        ),
        18: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "3. Bake 50 mins; wrap in tin 3 days!"
        ),
        20: div,
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "STARS 550   LOTTERY 555   LETTERS 506"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "BBC FOOD & DRINK   WINTER WARMERS"
        ),
        24: format_fastext_ol24("Stars", "Lottery", "Letters", "Ent 500"),
    }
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


def _build_p568_chess() -> str:
    """BBC Ceefax 568 Chess Column + Mate-in-Two Diagram (1.Qh6! Queen sacrifice)."""
    rows: dict[int, str] = {
        0: format_header_ol0(0x568),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   CHESS COLUMN 568"
        ),
        2: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "DAILY PROBLEM: WHITE TO MATE IN TWO"
        ),
        3: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "White: Ke4, Qh4, Rg3, Nf6 (UPPER)"
        ),
        4: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "Black: Kh8, Bf8, Pawns e7, h7 (lower)"
        ),
        6: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "  8 | .  .  .  .  .  b  .  k |"
        ),
        7: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "  7 | .  .  .  .  p  .  .  p |"
        ),
        8: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "  6 | .  .  .  .  .  N  .  . |"
        ),
        9: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "  5 | .  .  .  .  .  .  .  . |"
        ),
        10: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "  4 | .  .  .  .  K  .  .  Q |"
        ),
        11: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "  3 | .  .  .  .  .  .  R  . |"
        ),
        12: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "  2 | .  .  .  .  .  .  .  . |"
        ),
        13: format_coloured_text_row(
            Ctrl.ALPHA_WHITE, "  1 | .  .  .  .  .  .  .  . |"
        ),
        14: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "      a  b  c  d  e  f  g  h"
        ),
        16: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "Press REVEAL for key move & mates:"
        ),
        17: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_GREEN)}{esc(Ctrl.CONCEAL)}"
            "KEY: 1.Qh6! Bxh6 2.Rg8# (1...Bg7"
        ),
        18: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_GREEN)}{esc(Ctrl.CONCEAL)}"
            "2.Qxg7#; 1...exf6 2.Qxf8#; 2.Qxh7#)"
        ),
        20: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Brainbox Quiz 540   Art Gallery 560"
        ),
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "QUIZ 540   JOKES 546   GALLERY 560"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "CEEFAX CHESS   BRITISH CHESS FED."
        ),
        24: format_fastext_ol24("Quiz 540", "Jokes 546", "Art 560", "Ent 500"),
    }
    return build_tti(
        PageSpec(
            page_number=0x568,
            description="Ceefax Chess Column and Mate in Two",
            source_path="P568.tti",
            subpages=[
                SubpageSpec(
                    rows=rows,
                    fastext=FastextLinks(0x540, 0x546, 0x560, 0x500, 0x8FF, 0x100),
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


def build_feature_pages() -> dict[str, str]:
    """Build all Magazine 5 Fun Palace, Games, Jokes, Art, Chess, and Newsround pages."""
    out: dict[str, str] = {
        "P506.tti": _build_p506_backchat(),
        "P527.tti": _build_p527_games_reviews(),
        "P528.tti": _build_p528_top40_charts(),
        "P535.tti": _build_p535_ceefax_music(),
        "P546.tti": _build_p546_jokes_and_riddles(),
        "P558.tti": _build_p558_recipe(),
        "P560.tti": _build_p560_mosaic_art_gallery(),
        "P568.tti": _build_p568_chess(),
        "P570.tti": _build_p570_newsround(),
    }
    out.update(_build_fastext_quiz_pages())
    return out
