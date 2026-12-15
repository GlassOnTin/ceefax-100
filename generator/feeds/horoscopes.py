"""Daily 12-sign Horoscopes carousel (P550) & Entertainment index (P500)."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib

from generator.sub_editor import call_llm_json, to_ceefax_ascii
from generator.tti_builder import (
    Ctrl,
    FastextLinks,
    PageSpec,
    SubpageSpec,
    build_tti,
    build_x28_level25_packet,
    esc,
    format_banner_row,
    format_coloured_text_row,
    format_fastext_ol24,
    format_header_ol0,
    pad_ol_payload,
    wrap_ceefax_text,
)

ZODIAC_SIGNS: list[tuple[str, str, int]] = [
    ("ARIES", "Mar 21 - Apr 20", 0x101),
    ("TAURUS", "Apr 21 - May 21", 0x401),
    ("GEMINI", "May 22 - Jun 21", 0x888),
    ("CANCER", "Jun 22 - Jul 23", 0x302),
    ("LEO", "Jul 24 - Aug 23", 0x316),
    ("VIRGO", "Aug 24 - Sep 23", 0x102),
    ("LIBRA", "Sep 24 - Oct 23", 0x402),
    ("SCORPIO", "Oct 24 - Nov 22", 0x339),
    ("SAGITTARIUS", "Nov 23 - Dec 21", 0x324),
    ("CAPRICORN", "Dec 22 - Jan 20", 0x105),
    ("AQUARIUS", "Jan 21 - Feb 19", 0x888),
    ("PISCES", "Feb 20 - Mar 20", 0x100),
]

_OPENINGS = [
    "Practical plans gain quiet momentum when you check the fine print first.",
    "An overdue telephone call clears up a minor mix-up before midday.",
    "Careful budgeting leaves room for a welcome weekend excursion.",
    "Stick to tried-and-tested methods on a technical task at home.",
    "A neighbour or colleague offers steadier advice than expected.",
    "Fresh air and an unhurried walk sharpen your judgement on a purchase.",
]

_CLOSINGS = [
    "Evening hours favour music, books, and unhurried conversation.",
    "Put routine paperwork to bed early so tomorrow starts cleanly.",
    "Avoid hasty promises over travel timings until plans are firm.",
    "A small repair completed today saves needless expense next week.",
    "Keep receipts tidy and trust your first sensible instinct.",
    "Patience around teatime brings a constructive compromise.",
]


def generate_daily_horoscope_entries(
    date_label: str | None = None,
    *,
    use_llm: bool = True,
) -> tuple[str, list[tuple[str, str, str, int]]]:
    now = datetime.now(timezone.utc)
    label = date_label or now.strftime("%a %d %b").upper()

    if use_llm:
        schema = {
            "type": "OBJECT",
            "properties": {
                "predictions": {
                    "type": "ARRAY",
                    "items": {
                        "type": "OBJECT",
                        "properties": {
                            "sign": {"type": "STRING"},
                            "prediction": {"type": "STRING"},
                        },
                        "required": ["sign", "prediction"],
                    },
                }
            },
            "required": ["predictions"],
        }
        prompt = (
            f"Write 12 brief 1980s BBC Ceefax daily horoscopes for {label} "
            "(ARIES through PISCES). Return JSON field `sign` in UPPERCASE and "
            "`prediction` as two complete normal sentence-case English sentences "
            "(120-185 characters total per sign, plain ASCII, zero emojis)."
        )
        res = call_llm_json(prompt, schema)
        if res and isinstance(res.get("predictions"), list) and len(res["predictions"]) == 12:
            by_sign = {
                to_ceefax_ascii(x.get("sign", "")).upper(): to_ceefax_ascii(x.get("prediction", ""))
                for x in res["predictions"]
            }
            if all(sign in by_sign and by_sign[sign] for sign, _, _ in ZODIAC_SIGNS):
                return (
                    label,
                    [
                        (sign, dates, by_sign[sign], lucky)
                        for sign, dates, lucky in ZODIAC_SIGNS
                    ],
                )

    entries: list[tuple[str, str, str, int]] = []
    day_seed = now.strftime("%Y-%m-%d")
    for sign, dates, lucky in ZODIAC_SIGNS:
        digest = hashlib.sha256(f"{day_seed}:{sign}".encode("ascii")).digest()
        o_txt = _OPENINGS[digest[0] % len(_OPENINGS)]
        c_txt = _CLOSINGS[digest[1] % len(_CLOSINGS)]
        entries.append((sign, dates, f"{o_txt} {c_txt}", lucky))
    return label, entries


def build_horoscope_pages(*, use_llm: bool = True) -> dict[str, str]:
    label, entries = generate_daily_horoscope_entries(use_llm=use_llm)
    divider = f"{esc(Ctrl.MOSAIC_MAGENTA)}{esc(Ctrl.SEPARATED_MOSAICS)}" + ("," * 38)

    subpages: list[SubpageSpec] = []
    total = len(entries)
    for idx, (sign, dates, text, lucky) in enumerate(entries, start=1):
        rows: dict[int, str] = {
            0: format_header_ol0(0x550),
            1: format_banner_row(
                Ctrl.ALPHA_MAGENTA,
                Ctrl.ALPHA_YELLOW,
                f"CEEFAX STARGAZER     {label}",
            ),
            2: divider,
            4: pad_ol_payload(
                f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}"
                f"{sign} ({dates})"
            ),
            5: " " * 40,
            6: divider,
        }
        r = 8
        for wline in wrap_ceefax_text(text, width=38):
            if r >= 17:
                break
            rows[r] = format_coloured_text_row(Ctrl.ALPHA_WHITE, wline)
            r += 1

        rows[18] = format_coloured_text_row(
            Ctrl.ALPHA_CYAN, f"Suggested Ceefax page today: {lucky:03X}"
        )
        rows[20] = divider
        rows[21] = pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}12-SIGN CAROUSEL"
            f"{'':17s}{esc(Ctrl.ALPHA_WHITE)}{idx:2d}/{total}"
        )
        rows[23] = format_banner_row(
            Ctrl.ALPHA_MAGENTA,
            Ctrl.ALPHA_WHITE,
            "ENTERTAINMENT 500   DAILY STARS 550",
        )
        rows[24] = format_fastext_ol24("News", "Football", "Weather", "Main Index")
        x28_cosmos = build_x28_level25_packet(
            clut2_3_rgb12=[0x103],
            default_screen_colour=16,
            default_row_colour=16,
            black_bg_substitution=True,
        )
        subpages.append(
            SubpageSpec(
                rows=rows,
                fastext=FastextLinks(0x101, 0x302, 0x401, 0x100, 0x8FF, 0x100),
                cycle_seconds=18,
                cycle_mode="T",
                extra_packets=[x28_cosmos],
            )
        )

    p550_tti = build_tti(
        PageSpec(
            page_number=0x550,
            description="Daily Horoscopes (12-sign carousel)",
            source_path="P550.tti",
            subpages=subpages,
        )
    )

    # P500 Entertainment & Features index
    p500_rows: dict[int, str] = {
        0: format_header_ol0(0x500),
        1: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   FEATURES & LEISURE 500"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}ENTERTAINMENT & FEATURES"
        ),
        4: " " * 40,
        6: divider,
        8: format_coloured_text_row(Ctrl.ALPHA_WHITE, "DAILY HOROSCOPES (12 SIGNS) ... 550"),
        10: format_coloured_text_row(Ctrl.ALPHA_WHITE, "1980 INTEL 8080/85 TRIBUTE .... 888"),
        12: format_coloured_text_row(Ctrl.ALPHA_WHITE, "A-Z PAGE DIRECTORY ............ 199"),
        14: divider,
        16: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Chrome desktop users can regenerate"
        ),
        17: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Page 550 locally via Gemini Nano AI."
        ),
        23: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_WHITE, "STARGAZER 550   8085 LAB 888"
        ),
        24: format_fastext_ol24("Stars", "8085 Lab", "News", "Main Index"),
    }
    p500_tti = build_tti(
        PageSpec(
            page_number=0x500,
            description="Entertainment and Features Index",
            source_path="P500.tti",
            subpages=[
                SubpageSpec(
                    rows=p500_rows,
                    fastext=FastextLinks(0x550, 0x888, 0x101, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )

    # P551 Zodiac Sign Directory & Quick Reference
    p551_rows: dict[int, str] = {
        0: format_header_ol0(0x551),
        1: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, f"CEEFAX STARGAZER   SIGN DIRECTORY 551"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}ZODIAC 12-SIGN DIRECTORY"
        ),
        4: " " * 40,
        5: divider,
        6: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "SUB SIGN        DATES            PICK"
        ),
    }
    for s_idx, (sign, dates, _text, lucky) in enumerate(entries, start=1):
        col = Ctrl.ALPHA_WHITE if s_idx % 2 == 1 else Ctrl.ALPHA_CYAN
        line = f"{s_idx:2d}  {sign:<11s} {dates:<16s} {lucky:03X}"
        p551_rows[6 + s_idx] = format_coloured_text_row(col, line[:39])
    p551_rows.update({
        19: divider,
        20: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, "Dial 550 & click any Sign pill to jump!"
        ),
        22: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_YELLOW, "STARS 550   LOTTERY 555   RECIPES 558"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_MAGENTA, Ctrl.ALPHA_WHITE, "ENTERTAINMENT 500   HOROSCOPES 550"
        ),
        24: format_fastext_ol24("Stars550", "Lottery", "Ent 500", "Main Index"),
    })
    p551_tti = build_tti(
        PageSpec(
            page_number=0x551,
            description="Horoscope Zodiac Sign Directory",
            source_path="P551.tti",
            subpages=[
                SubpageSpec(
                    rows=p551_rows,
                    fastext=FastextLinks(0x550, 0x555, 0x500, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )

    return {"P500.tti": p500_tti, "P550.tti": p550_tti, "P551.tti": p551_tti}
