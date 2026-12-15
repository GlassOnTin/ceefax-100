"""Tribute pages for the teletext services the other channels carried.

Before 2010 ITV, Channel 4 and S4C carried commercial teletext: ORACLE
(1975-1992), then Teletext Ltd (1993-2009), and Channel 4's own 4-Tel service.
These are original pages in the spirit of the features people still talk about,
with our own questions, copy and artwork:

- P571: index to the tribute pages
- P572-P585: a twelve-question colour-button quiz, one question per page, after
  the Channel 4 quiz Bamboozle! (page 152). A wrong colour sends you back to the
  first question; a score table waits on the last page. A new set is picked daily.
- P586: Pixel Press, a games page in the spirit of Digitiser
- P587: Sound Check, reviews and a letters page in the spirit of Planet Sound
- P588: how ORACLE, Teletext Ltd and 4-Tel worked (3 subpages)
"""

from __future__ import annotations

from datetime import date, datetime, timezone
import random

from generator.tti_builder import (
    Ctrl,
    FastextLinks,
    PageSpec,
    SubpageSpec,
    bitmap_to_mosaics,
    build_tti,
    esc,
    format_banner_row,
    format_coloured_text_row,
    format_fastext_ol24,
    format_header_ol0,
    pad_ol_payload,
    wrap_ceefax_text,
)

QUIZ_QUESTION_COUNT = 12


def _pg(dialled: int) -> int:
    """Turn a dialled page number such as 572 into its .tti value 0x572."""
    return int(str(dialled), 16)


TRIBUTE_INDEX = _pg(571)
QUIZ_FIRST = _pg(572)  # questions run on 572..583, one page each
QUIZ_WRONG = _pg(584)
QUIZ_SCORE = _pg(585)
PIXEL_PRESS = _pg(586)
SOUND_CHECK = _pg(587)
TELETEXT_HISTORY = _pg(588)
MEGA_ZINE = _pg(589)
PARK_AVENUE = _pg(590)

_TRIBUTE_FL = FastextLinks(QUIZ_FIRST, PIXEL_PRESS, SOUND_CHECK, TELETEXT_HISTORY, 0x8FF, 0x100)
_TRIBUTE_LABELS = ("Quiz 572", "Pixel 586", "Sound 587", "Story 588")


def _pair(left: str, left_page: int, right: str, right_page: int) -> str:
    """Two-column directory row: Yellow label, White page number, twice.

    Page numbers are given as hex values (0x586) and printed as dialled (586).
    """
    left_num, right_num = int(f"{left_page:03X}"), int(f"{right_page:03X}")
    return pad_ol_payload(
        f"{esc(Ctrl.ALPHA_YELLOW)}{left[:14]:<14s}{esc(Ctrl.ALPHA_WHITE)}{left_num:3d}"
        f"{esc(Ctrl.ALPHA_YELLOW)}{right[:16]:<16s}{esc(Ctrl.ALPHA_WHITE)}{right_num:3d}"
    )


def _divider(colour: Ctrl = Ctrl.MOSAIC_MAGENTA) -> str:
    return f"{esc(colour)}{esc(Ctrl.SEPARATED_MOSAICS)}" + ("," * 38)


def _copy(rows: dict[int, str], start: int, colour: Ctrl, text: str, *, max_lines: int = 9) -> int:
    """Wrap `text` into consecutive 39-column rows from `start`; returns the next free row.

    A newline in `text` starts a new row without wrapping.
    """
    r = start
    for segment in text.split("\n"):
        for line in wrap_ceefax_text(segment, width=39)[:max_lines]:
            rows[r] = format_coloured_text_row(colour, line)
            r += 1
    return r


def _concealed(rows: dict[int, str], start: int, text: str) -> int:
    """Hidden copy, shown only when the viewer presses REVEAL."""
    r = start
    for line in wrap_ceefax_text(text, width=37):
        rows[r] = pad_ol_payload(f"{esc(Ctrl.ALPHA_CYAN)}{esc(Ctrl.CONCEAL)}{line}")
        r += 1
    return r


def _subpage_shell(
    page: int, title: str, index: int, total: int, rows: dict[int, str] | None = None
) -> dict[int, str]:
    """Header, banner and footer shared by the multi-subpage tribute pages."""
    out: dict[int, str] = dict(rows or {})
    out[0] = format_header_ol0(page)
    out[1] = format_banner_row(Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, f"{title} {index}/{total}")
    out[22] = format_banner_row(
        Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "TRIBUTE TO ITV & CHANNEL 4 TELETEXT"
    )
    out[23] = format_banner_row(
        Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_WHITE, "TRIBUTE INDEX 571   ENTERTAINMENT 500"
    )
    out[24] = format_fastext_ol24(*_TRIBUTE_LABELS)
    return out


# (question, four options, index of the correct option). Options stay short so the
# Fastext bar can show them. First teletext history, then general knowledge.
QUIZ_POOL: list[tuple[str, tuple[str, str, str, str], int]] = [
    (
        "Which channel carried the teletext quiz Bamboozle!?",
        ("ITV", "Channel 4", "BBC2", "Sky One"),
        1,
    ),
    (
        "In which year did BBC Ceefax begin regular broadcasts?",
        ("1968", "1974", "1982", "1985"),
        1,
    ),
    (
        "Which organisation developed the ORACLE teletext service?",
        ("The BBC", "The IBA", "Post Office", "The ITV"),
        1,
    ),
    (
        "How many columns wide is a teletext row?",
        ("32 cols", "40 cols", "48 cols", "80 cols"),
        1,
    ),
    (
        "Which sea area follows Dogger in the Shipping Forecast?",
        ("Fisher", "German Bight", "Humber", "Forties"),
        0,
    ),
    (
        "Which company ran ITV teletext from 1993?",
        ("Teletext Ltd", "Sky Text", "4-Tel", "Ceefax"),
        0,
    ),
    (
        "Bamber Boozler hosted which teletext quiz?",
        ("Bamboozle!", "Ten to One", "Knightmare", "Planet Sound"),
        0,
    ),
    (
        "On which ITV page did Digitiser launch in 1993?",
        ("Page 370", "Page 480", "Page 152", "Page 175"),
        0,
    ),
    (
        "Which was Teletext Ltd's music magazine, launched in 1997?",
        ("Planet Sound", "Blue Suede Views", "Digitiser", "Mega-Zine"),
        0,
    ),
    (
        "Which Teletext Ltd magazine printed readers' own letters?",
        ("Mega-Zine", "Digitiser", "Planet Sound", "Bamboozle!"),
        0,
    ),
    (
        "What was Channel 4's own teletext service in the 400s called?",
        ("4-Tel", "ORACLE", "Ceefax", "Fasttext"),
        0,
    ),
    (
        "In which year did Teletext Ltd stop broadcasting?",
        ("2005", "2009", "2012", "1998"),
        1,
    ),
    (
        "Which metal is liquid at room temperature?",
        ("Mercury", "Sodium", "Gallium", "Lead"),
        0,
    ),
    (
        "How many strings does a standard violin have?",
        ("Four", "Five", "Six", "Seven"),
        0,
    ),
    (
        "Which planet is closest to the Sun?",
        ("Mercury", "Venus", "Mars", "Earth"),
        0,
    ),
    (
        "What is the capital of New Zealand?",
        ("Wellington", "Auckland", "Hamilton", "Dunedin"),
        0,
    ),
    (
        "In which year did the Channel Tunnel open?",
        ("1990", "1994", "1998", "2002"),
        1,
    ),
    (
        "Who wrote Nineteen Eighty-Four?",
        ("Orwell", "Huxley", "Wells", "Waugh"),
        0,
    ),
    (
        "Which English city stands on the River Lune?",
        ("Lancaster", "Leeds", "Lincoln", "Leicester"),
        0,
    ),
    (
        "How many legs does a crab have, claws included?",
        ("Eight", "Ten", "Twelve", "Six"),
        1,
    ),
    (
        "Which sign of the zodiac covers 21 March to 19 April?",
        ("Aries", "Pisces", "Taurus", "Gemini"),
        0,
    ),
    (
        "What does a barometer measure?",
        ("Pressure", "Humidity", "Wind speed", "Heat"),
        0,
    ),
    (
        "Which of these island groups lies farthest north?",
        ("Shetland", "Orkney", "Lewis", "Skye"),
        0,
    ),
    (
        "Which chess piece can only move diagonally?",
        ("Bishop", "Knight", "Rook", "Pawn"),
        0,
    ),
    (
        "What is 15% of 200 pounds?",
        ("15", "30", "45", "60"),
        1,
    ),
    (
        "Which vitamin does skin make in sunlight?",
        ("Vitamin C", "Vitamin D", "B12", "Vitamin K"),
        1,
    ),
    (
        "Who was the first person to walk on the Moon?",
        ("Gagarin", "Armstrong", "Aldrin", "Collins"),
        1,
    ),
    (
        "Which language has the most native speakers?",
        ("Mandarin", "English", "Spanish", "Hindi"),
        0,
    ),
    (
        "What is the chemical symbol for gold?",
        ("Go", "Au", "Ag", "Gd"),
        1,
    ),
    (
        "Which sport uses the field position silly mid-off?",
        ("Cricket", "Football", "Rugby", "Hockey"),
        0,
    ),
    (
        "How many pints are in a gallon?",
        ("Four", "Six", "Eight", "Ten"),
        2,
    ),
    (
        "What colour is an aircraft's flight recorder?",
        ("Black", "Orange", "Grey", "Blue"),
        1,
    ),
    (
        "Which UK city has the postcode EH?",
        ("Edinburgh", "Exeter", "Hull", "Ely"),
        0,
    ),
    (
        "What name is given to a group of lions?",
        ("Pride", "Pack", "Herd", "Flock"),
        0,
    ),
    (
        "Which is the longest river in the United Kingdom?",
        ("Severn", "Thames", "Trent", "Clyde"),
        0,
    ),
    (
        "How many players are in a rugby league team?",
        ("11", "13", "15", "20"),
        1,
    ),
]


def daily_quiz(today: date) -> list[tuple[str, list[str], int]]:
    """Pick the day's twelve questions and move each answer to a different colour.

    The same date always yields the same quiz; on a new date the questions, their
    order and the colour of each right answer all change.
    """
    rng = random.Random(today.toordinal())
    picked = rng.sample(QUIZ_POOL, QUIZ_QUESTION_COUNT)
    out: list[tuple[str, list[str], int]] = []
    for q_index, (question, options, correct) in enumerate(picked):
        target = (today.toordinal() + q_index) % 4  # colour the right answer lands on
        shift = (correct - target) % 4
        shown = list(options[shift:] + options[:shift])
        out.append((question, shown, (correct - shift) % 4))
    return out


# Original mascots drawn as 16 x 9 pixel grids, packed three pixel rows per
# mosaic row (8 mosaic cells wide, 3 rows tall).
_OWL = [
    bitmap_to_mosaics(["..###......###..", ".#####....#####.", "..###..##..###.."]),
    bitmap_to_mosaics([".......##.......", "..############..", ".###.######.###."]),
    bitmap_to_mosaics([".###.######.###.", "..############..", "....########...."]),
]
_CROSS = [
    bitmap_to_mosaics(["##............##", ".##..........##.", "..##........##.."]),
    bitmap_to_mosaics(["...##......##...", ".....######.....", "...##......##..."]),
    bitmap_to_mosaics(["..##........##..", ".##..........##.", "##............##"]),
]
_SHIELD = [
    bitmap_to_mosaics(["################", "##....####....##", "##....####....##"]),
    bitmap_to_mosaics(["################", ".##############.", "..############.."]),
    bitmap_to_mosaics(["...##########...", "....########....", ".....######....."]),
]

_OPTION_ROWS = (
    (Ctrl.ALPHA_RED, "[RED]    "),
    (Ctrl.ALPHA_GREEN, "[GREEN]  "),
    (Ctrl.ALPHA_YELLOW, "[YELLOW] "),
    (Ctrl.ALPHA_CYAN, "[CYAN]   "),
)


def _mosaic_text_row(art: str, colour: Ctrl, text: str) -> str:
    """Mosaic art in columns 0-7, then one colour cell and up to 31 characters."""
    if len(text) > 31:
        raise ValueError(f"Text beside mosaic art too long: {text!r}")
    return pad_ol_payload(f"{esc(colour)}{art}{esc(Ctrl.ALPHA_WHITE)}{text}")


def _fastext_label(text: str, width: int) -> str:
    """Cut an answer for the Fastext bar on a whole word where one fits."""
    if len(text) <= width:
        return text
    head = text[:width].rsplit(" ", 1)[0]
    return head or text[:width]


def _build_question_page(page: int, number: int, question: str, options: list[str], correct: int) -> str:
    next_page = _pg(572 + number) if number < QUIZ_QUESTION_COUNT else QUIZ_SCORE
    links = [next_page if i == correct else QUIZ_WRONG for i in range(4)]
    rows: dict[int, str] = {
        0: format_header_ol0(page),
        1: format_banner_row(
            Ctrl.ALPHA_YELLOW, Ctrl.ALPHA_BLACK, f"COLOUR BUTTON QUIZ  QUESTION {number}/12"
        ),
    }
    notes = (
        "Twelve questions. On every",
        "page press the COLOUR button",
        "that matches your answer.",
    )
    for i in range(3):
        rows[3 + i] = _mosaic_text_row(_OWL[i], Ctrl.MOSAIC_YELLOW, notes[i])
    _copy(rows, 7, Ctrl.ALPHA_WHITE, question, max_lines=3)
    for i, (colour, tag) in enumerate(_OPTION_ROWS):
        option = options[i]
        if len(tag) + len(option) + 2 > 40:
            raise ValueError(f"Quiz option too long for its colour row: {option!r}")
        rows[10 + i * 2] = pad_ol_payload(f"{esc(colour)}{tag}{esc(Ctrl.ALPHA_WHITE)}{option}")
    rows[19] = format_coloured_text_row(
        Ctrl.ALPHA_YELLOW, "A wrong colour sends you back to Q1."
    )
    rows[22] = format_banner_row(
        Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "CHANNEL 4'S DAILY COLOUR QUIZ WAS 152"
    )
    rows[23] = format_banner_row(
        Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_WHITE, "TRIBUTE INDEX 571   BRAINBOX QUIZ 540"
    )
    rows[24] = format_fastext_ol24(
        _fastext_label(options[0], 8),
        _fastext_label(options[1], 9),
        _fastext_label(options[2], 9),
        _fastext_label(options[3], 10),
    )
    return build_tti(
        PageSpec(
            page_number=page,
            description=f"Colour Button Quiz question {number} of 12",
            source_path=f"P{page:03X}.tti",
            subpages=[SubpageSpec(rows=rows, fastext=FastextLinks(*links, 0x8FF, 0x100))],
        )
    )


def _quiz_end_page(page: int, bg: Ctrl, fg: Ctrl, title: str) -> dict[int, str]:
    """Header and title banner for the two pages a finished question can lead to."""
    return {
        0: format_header_ol0(page),
        1: format_banner_row(bg, fg, title),
    }


def _build_wrong_page() -> str:
    rows = _quiz_end_page(
        QUIZ_WRONG, Ctrl.ALPHA_RED, Ctrl.ALPHA_WHITE, "COLOUR BUTTON QUIZ   WRONG COLOUR!"
    )
    art = (
        "Bad luck. That was not the",
        "colour of the right answer.",
        "",
    )
    for i in range(3):
        rows[3 + i] = _mosaic_text_row(_CROSS[i], Ctrl.MOSAIC_RED, art[i])
    r = _copy(
        rows,
        7,
        Ctrl.ALPHA_WHITE,
        "On the Channel 4 quiz a wrong answer first sent you all the way back to "
        "question one, and so does this one.",
    )
    r += 1
    rows[r] = format_coloured_text_row(Ctrl.ALPHA_YELLOW, "A consolation fact: press REVEAL.")
    r = _concealed(rows, r + 1, "Channel 4 began broadcasting on 2 November 1982.")
    rows[r + 1] = format_coloured_text_row(
        Ctrl.ALPHA_WHITE, "A new set of twelve questions each day."
    )
    rows[22] = format_banner_row(
        Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "RED: START AGAIN FROM QUESTION 1"
    )
    rows[23] = format_banner_row(
        Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_WHITE, "TRIBUTE INDEX 571   BRAINBOX QUIZ 540"
    )
    rows[24] = format_fastext_ol24("Restart", "Index 571", "Jokes 546", "Quiz 540")
    return build_tti(
        PageSpec(
            page_number=QUIZ_WRONG,
            description="Colour Button Quiz wrong colour page",
            source_path=f"P{QUIZ_WRONG:03X}.tti",
            subpages=[
                SubpageSpec(
                    rows=rows,
                    fastext=FastextLinks(QUIZ_FIRST, TRIBUTE_INDEX, 0x546, 0x540, 0x8FF, 0x100),
                )
            ],
        )
    )


def _build_score_page() -> str:
    rows = _quiz_end_page(
        QUIZ_SCORE, Ctrl.ALPHA_GREEN, Ctrl.ALPHA_BLACK, "COLOUR BUTTON QUIZ   YOUR SCORE"
    )
    art = (
        "Twelve colours pressed.",
        "How many were right the",
        "first time? Read the table.",
    )
    for i in range(3):
        rows[3 + i] = _mosaic_text_row(_SHIELD[i], Ctrl.MOSAIC_GREEN, art[i])
    table = (
        ("12", "Perfect pitch."),
        ("10-11", "Sharp work."),
        ("7-9", "Nearly there."),
        ("4-6", "Halfway there."),
        ("1-3", "A shaky start."),
        ("0", "Not your day."),
    )
    r = 7
    for score, verdict in table:
        rows[r] = pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}Right first time: {score:<4}"
            f"{esc(Ctrl.ALPHA_WHITE)}{verdict}"
        )
        r += 1
    rows[r + 1] = format_coloured_text_row(
        Ctrl.ALPHA_CYAN, "A new set of twelve questions each day."
    )
    rows[22] = format_banner_row(
        Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "RED: PLAY AGAIN FROM QUESTION 1"
    )
    rows[23] = format_banner_row(
        Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_WHITE, "TRIBUTE INDEX 571   BRAINBOX QUIZ 540"
    )
    rows[24] = format_fastext_ol24("Restart", "Index 571", "Jokes 546", "Quiz 540")
    return build_tti(
        PageSpec(
            page_number=QUIZ_SCORE,
            description="Colour Button Quiz score table",
            source_path=f"P{QUIZ_SCORE:03X}.tti",
            subpages=[
                SubpageSpec(
                    rows=rows,
                    fastext=FastextLinks(QUIZ_FIRST, TRIBUTE_INDEX, 0x546, 0x540, 0x8FF, 0x100),
                )
            ],
        )
    )


def _build_tribute_index() -> str:
    rows: dict[int, str] = {
        0: format_header_ol0(TRIBUTE_INDEX),
        1: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "ITV & CHANNEL 4 TELETEXT  TRIBUTE 571"
        ),
        3: pad_ol_payload(f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}OTHER CHANNELS"),
        4: " " * 40,
        5: _divider(),
    }
    r = _copy(
        rows,
        7,
        Ctrl.ALPHA_WHITE,
        "BBC1 and BBC2 had Ceefax. ITV and Channel 4 had ORACLE, then Teletext "
        "Ltd, and 4-Tel. These pages are our nod to the ones people still miss.",
    )
    rows[r] = _pair("COLOUR QUIZ", QUIZ_FIRST, "PIXEL PRESS", PIXEL_PRESS)
    rows[r + 1] = _pair("SOUND CHECK", SOUND_CHECK, "ORACLE & 4-TEL", TELETEXT_HISTORY)
    rows[r + 2] = _pair("MEGA-ZINE", MEGA_ZINE, "PARK AVENUE", PARK_AVENUE)
    rows[r + 4] = format_coloured_text_row(
        Ctrl.ALPHA_CYAN, "Bamboozle! started on Channel 4 page"
    )
    rows[r + 5] = format_coloured_text_row(
        Ctrl.ALPHA_CYAN, "152 in 1994 (later 452 and 390)."
    )
    rows[r + 7] = _divider()
    rows[r + 9] = format_coloured_text_row(
        Ctrl.ALPHA_YELLOW, "How all three worked: see page 588."
    )
    if r + 9 > 21:
        raise ValueError("Tribute index copy overruns row 21")
    rows[22] = format_banner_row(
        Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "ORACLE 1975-92 TELETEXT LTD TO 2009"
    )
    rows[23] = format_banner_row(
        Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_WHITE, "BBC CEEFAX FUN PALACE 500  QUIZ 540"
    )
    rows[24] = format_fastext_ol24(*_TRIBUTE_LABELS)
    return build_tti(
        PageSpec(
            page_number=TRIBUTE_INDEX,
            description="Other Channels teletext tribute index",
            source_path="P571.tti",
            subpages=[SubpageSpec(rows=rows, fastext=_TRIBUTE_FL)],
        )
    )


def _review_rows(rows: dict[int, str], start: int, heading: str, reviews: list[tuple[str, str]], colour: Ctrl) -> int:
    rows[start] = format_coloured_text_row(Ctrl.ALPHA_YELLOW, heading)
    r = start + 1
    for title, text in reviews:
        rows[r] = format_coloured_text_row(Ctrl.ALPHA_YELLOW, title)
        r = _copy(rows, r + 1, colour, text) + 1
    return r


def _letters_rows(rows: dict[int, str], start: int, letters: list[tuple[str, str]]) -> int:
    r = start
    for letter, reply in letters:
        r = _copy(rows, r, Ctrl.ALPHA_WHITE, letter)
        r = _copy(rows, r, Ctrl.ALPHA_YELLOW, reply) + 1
    return r


def _build_pixel_press() -> str:
    sub1: dict[int, str] = {}
    r = _copy(
        sub1,
        3,
        Ctrl.ALPHA_WHITE,
        "A games page in the spirit of Digitiser, the daily games magazine that "
        "Teletext Ltd ran from 1993 to 2003.",
    )
    _review_rows(
        sub1,
        r + 1,
        "REVIEWS",
        [
            ("ELITE (1984) .............. 9/10", "Wireframe trading across a galaxy that fitted in 32K."),
            ("MANIC MINER (1983) ........ 8/10", "Twenty caverns, one jump at a time, and a tune you never forget."),
            ("TETRIS (GAME BOY, 1989) ... 10/10", "Falling blocks that outlasted every console they landed on."),
        ],
        Ctrl.ALPHA_CYAN,
    )

    sub2: dict[int, str] = {}
    r = _copy(
        sub2,
        3,
        Ctrl.ALPHA_WHITE,
        "A letters page was half the fun of a daily teletext magazine. Here are two "
        "we made up for the occasion.",
    )
    _letters_rows(
        sub2,
        r + 1,
        [
            ("R.T., Leeds: Which console should a beginner buy?", "PP: A second-hand handheld and a list of 8-bit classics."),
            ("M.O., Cardiff: Why do reviews give scores out of ten?", "PP: So you can argue with them on the bus."),
        ],
    )

    sub3: dict[int, str] = {}
    r = _copy(
        sub3,
        3,
        Ctrl.ALPHA_WHITE,
        "Digitiser hid jokes and asides behind the REVEAL button. Press REVEAL on the "
        "remote to read ours.",
    )
    r += 2
    for line_text in (
        "Our reviewer has finished every game ever made. He started in 1982.",
        "The high score table on page 540 is still unbeaten. Nobody has told it.",
    ):
        r = _concealed(sub3, r, line_text) + 1

    subs = [
        SubpageSpec(rows=_subpage_shell(PIXEL_PRESS, "PIXEL PRESS  NEWS & REVIEWS", 1, 3, sub1), fastext=_TRIBUTE_FL, cycle_seconds=12),
        SubpageSpec(rows=_subpage_shell(PIXEL_PRESS, "PIXEL PRESS  READER MAIL", 2, 3, sub2), fastext=_TRIBUTE_FL, cycle_seconds=12),
        SubpageSpec(rows=_subpage_shell(PIXEL_PRESS, "PIXEL PRESS  HIDDEN TEXT", 3, 3, sub3), fastext=_TRIBUTE_FL, cycle_seconds=12),
    ]
    return build_tti(
        PageSpec(
            page_number=PIXEL_PRESS,
            description="Pixel Press games page (Digitiser tribute)",
            source_path="P586.tti",
            subpages=subs,
        )
    )


def _build_sound_check() -> str:
    sub1: dict[int, str] = {}
    r = _copy(
        sub1,
        3,
        Ctrl.ALPHA_WHITE,
        "Reviews in the spirit of Planet Sound, Teletext Ltd's music magazine from 1997 to 2009.",
    )
    _review_rows(
        sub1,
        r + 1,
        "SINGLES",
        [
            ("BLUE MONDAY - NEW ORDER .. 9/10", "A drum machine and a synthesiser that sounded like a factory learning to dance."),
            ("COMMON PEOPLE - PULP ...... 9/10", "A song about class that everyone sang as if it were about them."),
            ("JAMES BOND THEME .......... 10/10", "Guitar, brass and twanging danger: the big bang that starts every film."),
        ],
        Ctrl.ALPHA_CYAN,
    )

    sub2: dict[int, str] = {}
    r = _copy(
        sub2,
        3,
        Ctrl.ALPHA_WHITE,
        "Planet Sound reviewed albums out of ten. These are ours, marked the same way.",
    )
    _review_rows(
        sub2,
        r + 1,
        "ALBUMS",
        [
            ("LOW - DAVID BOWIE ........ 10/10", "Side one is pop songs. Side two is what the future sounded like in 1977."),
            ("BLUE LINES - MASSIVE ATTACK  9/10", "Bristol at midnight: slow bass, smoke and no hurry at all."),
        ],
        Ctrl.ALPHA_CYAN,
    )

    sub3: dict[int, str] = {}
    r = _copy(
        sub3,
        3,
        Ctrl.ALPHA_WHITE,
        "Planet Sound's letters page was called The Void. Ours borrows the idea of "
        "readers who write in every day.",
    )
    _letters_rows(
        sub3,
        r + 1,
        [
            ("S.J., Glasgow: Why is side two of Low better than side one?", "Because it was recorded after the songs ran out."),
            ("L.D., Norwich: What one album should every teenager own?", "The first one they bought with their own money."),
        ],
    )

    subs = [
        SubpageSpec(rows=_subpage_shell(SOUND_CHECK, "SOUND CHECK  SINGLES", 1, 3, sub1), fastext=_TRIBUTE_FL, cycle_seconds=12),
        SubpageSpec(rows=_subpage_shell(SOUND_CHECK, "SOUND CHECK  ALBUMS", 2, 3, sub2), fastext=_TRIBUTE_FL, cycle_seconds=12),
        SubpageSpec(rows=_subpage_shell(SOUND_CHECK, "SOUND CHECK  LETTERS", 3, 3, sub3), fastext=_TRIBUTE_FL, cycle_seconds=12),
    ]
    return build_tti(
        PageSpec(
            page_number=SOUND_CHECK,
            description="Sound Check music page (Planet Sound tribute)",
            source_path="P587.tti",
            subpages=subs,
        )
    )


_HISTORY: list[tuple[str, list[tuple[Ctrl, str]]]] = [
    (
        "ORACLE 1975-1992",
        [
            (Ctrl.ALPHA_WHITE, "ORACLE began as an experiment by the IBA, the body that regulated ITV. A 50-page test was shown from the Crystal Palace transmitter on 9 April 1973, and regular broadcasts on ITV followed from 30 June 1975."),
            (Ctrl.ALPHA_WHITE, "From 1982 ORACLE also appeared on Channel 4 and S4C. ITV carried the world's first telesoftware broadcast over its pages in February 1977."),
            (Ctrl.ALPHA_WHITE, "The service closed at the end of 31 December 1992."),
        ],
    ),
    (
        "TELETEXT LTD 1993-2009",
        [
            (Ctrl.ALPHA_WHITE, "Teletext Ltd took over at midnight on 1 January 1993 on ITV, and on 3 January on Channel 4 and S4C."),
            (Ctrl.ALPHA_WHITE, "Its best-remembered pages kept the same numbers for years:"),
            (
                Ctrl.ALPHA_CYAN,
                "152  The Bamboozle! quiz, from 1994\n"
                "370  Digitiser at its launch in 1993\n"
                "480  Digitiser from 1999 to 2002\n"
                "341-350 Planet Sound, The Void on 347\n"
                "140  Mega-Zine in the Club 140 years",
            ),
            (Ctrl.ALPHA_WHITE, "Teletext Ltd stopped broadcasting on 15 December 2009."),
        ],
    ),
    (
        "4-TEL & THE END",
        [
            (Ctrl.ALPHA_WHITE, "Channel 4 also licensed its own teletext service. 4-Tel was run for the channel by Intelfax and carried programme information in the 400s pages beside ORACLE."),
            (Ctrl.ALPHA_WHITE, "4-Tel on View showed those pages on screen before programmes began, from 1983 until January 1997."),
            (Ctrl.ALPHA_WHITE, "After 1993 the service moved to the 300s. It was renamed FourText in 2002, and Teletext on 4 took its place from 2003 to 2008."),
            (Ctrl.ALPHA_WHITE, "ORACLE and Teletext Ltd gave ITV and Channel 4 teletext for 34 years."),
        ],
    ),
]


def _build_teletext_history() -> str:
    subs: list[SubpageSpec] = []
    for index, (title, paragraphs) in enumerate(_HISTORY, start=1):
        rows: dict[int, str] = {}
        r = 3
        for colour, text in paragraphs:
            r = _copy(rows, r, colour, text) + 1
        if r > 22:
            raise ValueError(f"History subpage {index} overruns the footer")
        subs.append(
            SubpageSpec(
                rows=_subpage_shell(TELETEXT_HISTORY, title, index, 3, rows),
                fastext=_TRIBUTE_FL,
                cycle_seconds=15,
            )
        )
    return build_tti(
        PageSpec(
            page_number=TELETEXT_HISTORY,
            description="ORACLE, Teletext Ltd and 4-Tel history",
            source_path="P588.tti",
            subpages=subs,
        )
    )


_ZINE_ISSUES: list[tuple[tuple[str, str], tuple[str, str], str]] = [
    (
        (
            "Sid: Dear WLW, why did my old VCR only catch three frames of Club 140?",
            "WLW: Patience builds character in 40-col rooms. Write again in dark ink.",
        ),
        (
            "BADGER OF SLOUGH: Spotted a three-headed pigeon outside the biscuit factory!",
            "WLW: The biscuit factory denies all three beaks and asks readers to stay calm.",
        ),
        "WLW NOTE: The biscuit factory keeps secret wafers inside the vending chute.",
    ),
    (
        (
            "Bert: Dear Fairyland, can I borrow 40 cols to advertise my brass kettle?",
            "WLW: Only if the kettle hums a B-flat and pledges loyalty to Pixel Press.",
        ),
        (
            "CHEDDAR GNOME: Have tea leaves replaced biscuits as Club 140 currency?",
            "WLW: Chocolate digestives remain legal tender across Club 140 until Friday.",
        ),
        "WLW NOTE: All biscuits remain legal tender across Club 140 until Thursday.",
    ),
]


def _build_p589_megazine(today: date, *, offline: bool = False) -> str:
    """Tribute to Channel 4 Teletext Mega-Zine (Club 140, 1993-2009)."""
    issue_idx = 0 if offline else (today.toordinal() % len(_ZINE_ISSUES))
    letter_a, letter_b, hidden_note = _ZINE_ISSUES[issue_idx]
    fl = FastextLinks(TRIBUTE_INDEX, PARK_AVENUE, PIXEL_PRESS, QUIZ_FIRST, 0x8FF, 0x100)

    sub1: dict[int, str] = {
        3: format_coloured_text_row(Ctrl.ALPHA_CYAN, "FAIRYLAND / CLUB 140 DISPATCHES"),
    }
    r = _copy(
        sub1,
        5,
        Ctrl.ALPHA_WHITE,
        "Launched on Channel 4 page 142 (later 140) in 1993, Mega-Zine published "
        "anonymous reader letters edited by WLW with eccentric handles and running gags.",
    )
    _letters_rows(sub1, r + 1, [letter_a])

    sub2: dict[int, str] = {
        3: format_coloured_text_row(Ctrl.ALPHA_CYAN, "ZINESTER LETTERS & HANDLES"),
    }
    _letters_rows(sub2, 5, [letter_b])
    _copy(
        sub2,
        14,
        Ctrl.ALPHA_CYAN,
        "WLW RULES OF CLUB 140:\n"
        "1. Pick an unforgettable pseudonym.\n"
        "2. Keep views short for 39 columns.\n"
        "3. Never upset the Badger of Slough.",
    )

    sub3: dict[int, str] = {}
    r3 = _copy(
        sub3,
        3,
        Ctrl.ALPHA_WHITE,
        "Wait with Page Hold paused or come back after tea: Mega-Zine's daily "
        "editorial footnote sits quietly behind Conceal.",
    )
    sub3[r3 + 1] = format_coloured_text_row(
        Ctrl.ALPHA_YELLOW, "PRESS REVEAL FOR WLW'S SECRET NOTE:"
    )
    _concealed(sub3, r3 + 3, hidden_note)
    _copy(
        sub3,
        r3 + 7,
        Ctrl.ALPHA_CYAN,
        "Turn to page 590 for Park Avenue, Channel 4's long-running teletext soap.",
    )

    subs = []
    for i, s_rows in enumerate((sub1, sub2, sub3), start=1):
        shell = _subpage_shell(MEGA_ZINE, "MEGA-ZINE (CH4 140 TRIBUTE)", i, 3, s_rows)
        shell[24] = format_fastext_ol24("Idx 571", "Park 590", "Pixel586", "Quiz 572")
        subs.append(SubpageSpec(rows=shell, fastext=fl, cycle_seconds=16))

    return build_tti(
        PageSpec(
            page_number=MEGA_ZINE,
            description="Mega-Zine Channel 4 teletext letters tribute",
            source_path="P589.tti",
            subpages=subs,
        )
    )


_PARK_AVENUE_EPISODES: list[tuple[str, str, str]] = [
    (
        "EPISODE 412: GARETH'S GARAGE KEYS",
        "Dawn confronts Gareth in the Raindrop Cafe over a grease-stained envelope "
        "left beside the jukebox, while Councillor Hollis inspects No. 14.",
        "REVEAL: The envelope holds the lease for the old corner shop at No. 19!",
    ),
    (
        "EPISODE 413: NO. 14 WATER MAIN",
        "Water bubbles outside Mrs Patel's florist just before Friday's parish ribbon "
        "cutting, forcing Barry to redirect delivery vans past Park Square.",
        "REVEAL: Mayor Wilkins hid the shutoff valve under the ornamental sundial!",
    ),
    (
        "EPISODE 414: MYSTERY CARAVAN",
        "A cream caravan arrives by the bowling green at 06:15 as Arthur recognises "
        "the scratched registration plate from summer 1984.",
        "REVEAL: It belongs to Vera's long-lost brother Eddie from Scarborough!",
    ),
]


def _build_p590_park_avenue(today: date, *, offline: bool = False) -> str:
    """Tribute to Park Avenue, Channel 4's teletext soap opera (page 566)."""
    ep_idx = 0 if offline else (today.toordinal() % len(_PARK_AVENUE_EPISODES))
    ep_title, ep_plot, ep_spoiler = _PARK_AVENUE_EPISODES[ep_idx]
    fl = FastextLinks(TRIBUTE_INDEX, MEGA_ZINE, SOUND_CHECK, TELETEXT_HISTORY, 0x8FF, 0x100)

    from generator.tti_builder import bitmap_to_mosaics

    terrace_top = bitmap_to_mosaics([
        "..##....####......##....####....",
        ".####..######....####..######...",
        "##############..##############..",
    ])
    terrace_bot = bitmap_to_mosaics([
        "##..######..##..##..######..##..",
        "##..##..##..##..##..##..##..##..",
        "##############..##############..",
    ])

    sub1: dict[int, str] = {
        3: pad_ol_payload(
            f"{esc(Ctrl.MOSAIC_YELLOW)}{terrace_top}"
            f"{esc(Ctrl.ALPHA_CYAN)} CH4 p.566 SOAP"
        ),
        4: pad_ol_payload(
            f"{esc(Ctrl.MOSAIC_CYAN)}{terrace_bot}"
            f"{esc(Ctrl.ALPHA_WHITE)} PARK AVENUE"
        ),
        6: format_coloured_text_row(Ctrl.ALPHA_YELLOW, ep_title[:39]),
    }
    r = _copy(sub1, 8, Ctrl.ALPHA_WHITE, ep_plot)
    _copy(
        sub1,
        r + 1,
        Ctrl.ALPHA_CYAN,
        "CAST TODAY: Dawn (Cafe), Gareth (Mechanics), Mrs Patel (Florist), "
        "Councillor Hollis & Arthur at No. 14.",
    )

    sub2: dict[int, str] = {
        3: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "NEXT ON PARK AVENUE (SPOILERS)"),
    }
    r2 = _copy(
        sub2,
        5,
        Ctrl.ALPHA_WHITE,
        "Park Avenue aired daily bite-sized episodes on Channel 4 p.566 with two "
        "weekly instalments and reader polls deciding storylines.",
    )
    sub2[r2 + 1] = format_coloured_text_row(
        Ctrl.ALPHA_YELLOW, "PRESS REVEAL FOR FRIDAY'S CLIFFHANGER:"
    )
    _concealed(sub2, r2 + 3, ep_spoiler)
    _copy(
        sub2,
        r2 + 6,
        Ctrl.ALPHA_CYAN,
        "Vote on tomorrow's storyline via Mega-Zine letters on page 589.",
    )

    subs = []
    for i, s_rows in enumerate((sub1, sub2), start=1):
        shell = _subpage_shell(PARK_AVENUE, "PARK AVENUE (CH4 566 SOAP)", i, 2, s_rows)
        shell[24] = format_fastext_ol24("Idx 571", "Zine 589", "Sound587", "Story588")
        subs.append(SubpageSpec(rows=shell, fastext=fl, cycle_seconds=16))

    return build_tti(
        PageSpec(
            page_number=PARK_AVENUE,
            description="Park Avenue teletext soap opera tribute",
            source_path="P590.tti",
            subpages=subs,
        )
    )


def build_other_channel_pages(
    today: date | None = None, *, offline: bool = False
) -> dict[str, str]:
    """Build P571-P590. `today` selects the daily quiz; it defaults to today's UTC date."""
    if today is None:
        today = datetime.now(timezone.utc).date()
    pages: dict[str, str] = {
        "P571.tti": _build_tribute_index(),
        "P584.tti": _build_wrong_page(),
        "P585.tti": _build_score_page(),
        "P586.tti": _build_pixel_press(),
        "P587.tti": _build_sound_check(),
        "P588.tti": _build_teletext_history(),
        "P589.tti": _build_p589_megazine(today, offline=offline),
        "P590.tti": _build_p590_park_avenue(today, offline=offline),
    }
    for number, (question, options, correct) in enumerate(daily_quiz(today), start=1):
        page = _pg(571 + number)
        pages[f"P{page:03X}.tti"] = _build_question_page(page, number, question, options, correct)
    return pages
