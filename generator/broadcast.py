"""Broadcast pipeline orchestrator: regenerates `/pages/*.tti` and `manifest.json`.

Generates the full BBC Ceefax magazine lineup (100-888) plus the other-channel
teletext tribute pages (571-588), with zero dead directory links.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from generator.feeds.features import build_feature_pages
from generator.feeds.finance import build_finance_pages
from generator.feeds.football import build_football_pages
from generator.feeds.heritage import build_heritage_pages
from generator.feeds.horoscopes import build_horoscope_pages
from generator.feeds.listings import build_travel_ent_tv_pages
from generator.feeds.news import build_news_pages, fetch_news_bundle
from generator.feeds.other_channels import build_other_channel_pages
from generator.feeds.weather import build_weather_pages, fetch_uk_weather
from generator.sub_editor import WireArticle
from generator.tti_builder import (
    Ctrl,
    FastextLinks,
    PageSpec,
    SubpageSpec,
    build_tti,
    build_x28_level25_packet,
    decode_tti_ol,
    encode_cells_to_ol,
    esc,
    format_banner_row,
    format_fastext_ol24,
    format_header_ol0,
    pad_ol_payload,
    parse_and_validate_tti,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
TEMPLATES_DIR = REPO_ROOT / "templates"
DEFAULT_PAGES_DIR = REPO_ROOT / "pages"


def _build_p100_carousel(p100_template: str, top_stories: list[WireArticle]) -> str:
    """Build NMS-style 6-subpage Page 100 carousel rotating the top 6 headlines."""
    parsed = parse_and_validate_tti(p100_template, source_name="P100_template")
    base_rows = parsed.subpages[0].rows

    # Update directory rows on P100 so every single listed page number is live!
    def pair(l_txt: str, l_pg: str, r_txt: str, r_pg: str) -> str:
        from generator.tti_builder import sanitize_teletext_text

        lt = sanitize_teletext_text(l_txt)
        rt = sanitize_teletext_text(r_txt)
        return pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{lt:<14s}{esc(Ctrl.ALPHA_WHITE)}{l_pg:>3s}"
            f"{esc(Ctrl.ALPHA_YELLOW)}{rt:<16s}{esc(Ctrl.ALPHA_WHITE)}{r_pg:>3s}"
        )

    dir_overrides: dict[int, str] = {
        9: pair("A-Z INDEX", "199", "NEWS HEADLINES", "101"),
        10: pair("WORLD NEWS", "115", "UK REGIONS", "160"),
        11: pair("POLITICS", "118", "ON THIS DAY", "190"),
        12: pair("FINANCE", "200", "STERLING £ FX", "220"),
        13: pair("SPORT INDEX", "300", "FOOTBALL", "302"),
        14: pair("LIVE SCORES", "316", "CRICKET / F1", "340"),
        15: pair("WEATHER MAP", "401", "SHIPPING FCST", "404"),
        16: pair("TRAVEL NEWS", "430", "FLIGHTS", "440"),
        17: pair("ENTERTAINMENT", "500", "TOP 40 CHARTS", "528"),
        18: pair("QUIZ GAME", "540", "JOKES & PUNS", "546"),
        19: pair("HOROSCOPES", "550", "ART GALLERY", "560"),
        20: pair("OTHER CHANNELS", "571", "TV LISTINGS", "600"),
        21: pair("TELESOFTWARE", "700", "8085 TRIBUTE", "888"),
    }

    subs: list[SubpageSpec] = []
    items = top_stories[:6]
    tot = len(items)
    for idx, st in enumerate(items, start=1):
        story_pg = 103 + idx  # 104..109
        rows: dict[int, str] = {}
        for r_num, cells in base_rows.items():
            rows[r_num] = encode_cells_to_ol(cells)
        rows.update(dir_overrides)
        rows[5] = pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{st.category:<20s}"
            f"{'':14s}{esc(Ctrl.ALPHA_CYAN)}{idx}/{tot}"
        )
        rows[6] = pad_ol_payload(
            f"{esc(Ctrl.DOUBLE_HEIGHT)}{st.headline_35[:35]:<35s}"
            f"{esc(Ctrl.ALPHA_YELLOW)}{story_pg:3d}"
        )
        rows[7] = " " * 40
        x28_studio = build_x28_level25_packet(
            clut2_3_rgb12=[0x002],
            default_screen_colour=16,
            default_row_colour=0,
            black_bg_substitution=False,
        )
        subs.append(
            SubpageSpec(
                rows=rows,
                fastext=FastextLinks(0x101, 0x302, 0x401, 0x550, 0x8FF, 0x100),
                cycle_seconds=12,
                cycle_mode="T",
                extra_packets=[x28_studio],
            )
        )

    return build_tti(
        PageSpec(
            page_number=0x100,
            description="Ceefax Main Index Carousel",
            source_path="P100.tti",
            subpages=subs,
        )
    )


def _build_p199_az_index() -> str:
    divider = f"{esc(Ctrl.MOSAIC_BLUE)}{esc(Ctrl.SEPARATED_MOSAICS)}" + ("," * 38)

    def pair(l_txt: str, l_pg: str, r_txt: str, r_pg: str) -> str:
        from generator.tti_builder import sanitize_teletext_text

        lt = sanitize_teletext_text(l_txt)
        rt = sanitize_teletext_text(r_txt)
        return pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{lt:<14s}{esc(Ctrl.ALPHA_WHITE)}{l_pg:>3s}"
            f"{esc(Ctrl.ALPHA_YELLOW)}{rt:<16s}{esc(Ctrl.ALPHA_WHITE)}{r_pg:>3s}"
        )

    sub1: dict[int, str] = {
        0: format_header_ol0(0x199),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   A-Z DIRECTORY (A-E) 1/4"
        ),
        3: divider,
        5: pair("8085 BUS MON", "888", "CHANNEL 4 TV", "604"),
        6: pair("A-Z INDEX", "199", "CHANNEL 5 TV", "605"),
        7: pair("ALLOTMENT CAL", "559", "CHESS L2.5", "568"),
        8: pair("ALMANAC", "190", "COMMUNITY", "650"),
        9: pair("ANIMATION", "561", "CRICKET", "340"),
        10: pair("ART GALLERY", "560", "ENGLAND NEWS", "160"),
        11: pair("ARTS & ENT", "500", "FILM REVIEWS", "526"),
        12: pair("BACKCHAT MAIL", "506", "FINANCE INDEX", "200"),
        13: pair("BBC INFO", "695", "FIVE-DAY WTHR", "403"),
        14: pair("BBC1 LISTINGS", "601", "FLIGHTS", "440"),
        15: pair("BBC2 LISTINGS", "602", "FLIPBOOK ANIM", "561"),
        16: pair("BRAINBOX QUIZ", "540", "FOOTBALL", "302"),
        17: pair("BUSINESS", "201", "FOOTBALL POOLS", "339"),
        19: divider,
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "SUBPAGES 2/4 - 4/4 FOR F-Z INDEX"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "KEY ANY 3-DIGIT PAGE ON REMOTE"
        ),
        24: format_fastext_ol24("Main Idx", "News", "Quiz 540", "Art 560"),
    }

    sub2: dict[int, str] = {
        0: format_header_ol0(0x199),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   A-Z DIRECTORY (F-L) 2/4"
        ),
        3: divider,
        5: pair("FORMULA 1", "360", "IN DEPTH WRLD", "142"),
        6: pair("FX STERLING", "220", "ITV1 LISTINGS", "603"),
        7: pair("GAMES REVIEWS", "527", "JOKES & PUNS", "546"),
        8: pair("GARDENING CAL", "559", "KITCHEN RECPE", "558"),
        9: pair("HOLIDAY SUN", "420", "LEAGUE TABLES", "324"),
        10: pair("HOME IN DEPTH", "141", "LETTERS", "506"),
        11: pair("HOME NEWS", "104", "LIVE SCORES", "316"),
        12: pair("HOROSCOPES", "550", "LOTTERY", "555"),
        13: pair("HORSE RACING", "660", "MAIN INDEX", "100"),
        14: pair("IN DEPTH HOME", "141", "MARKETS & GOLD", "205"),
        15: pair("MEGA-ZINE C4", "589", "MIX NEWSFLASH", "150"),
        16: pair("CEEFAX MUSIC", "535", "CHAMPIONSHIP", "324"),
        17: pair("ITV/C4 TEXT", "571", "PIXEL PRESS", "586"),
        19: divider,
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "SUBPAGE 3/4 FOR M-Q DIRECTORY"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "CLICK ANY NUMBER ON CRT GLASS"
        ),
        24: format_fastext_ol24("Main Idx", "News", "Quiz 540", "Art 560"),
    }

    sub3: dict[int, str] = {
        0: format_header_ol0(0x199),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   A-Z DIRECTORY (M-R) 3/4"
        ),
        3: divider,
        5: pair("N.IRELAND", "160", "QUIZ BRAINBOX", "540"),
        6: pair("NEWS HEADLINE", "101", "RACING CARDS", "660"),
        7: pair("NEWS INDEX", "102", "RADIO GUIDE", "640"),
        8: pair("NEWS SUMMARY", "103", "READ HEAR", "650"),
        9: pair("NEWSROUND", "570", "RECIPES", "558"),
        10: pair("NOW & NEXT TV", "606", "REGIONAL WTHR", "402"),
        11: pair("ON THIS DAY", "190", "RIDDLES", "546"),
        12: pair("ORACLE & 4TEL", "588", "RUGBY UNION", "370"),
        13: pair("PARK AVE SOAP", "590", "SCI-TECH", "154"),
        14: pair("POLITICS", "118", "SCOTLAND NEWS", "160"),
        15: pair("POOLS COUPON", "339", "SHIPPING FCST", "404"),
        16: pair("PREMIER TABLE", "324", "SKIFAX SNOW", "420"),
        17: pair("SIGN DIRECTORY", "551", "SOUND CHECK", "587"),
        19: divider,
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "SUBPAGE 4/4 FOR S-Z DIRECTORY"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "CLICK ANY NUMBER ON CRT GLASS"
        ),
        24: format_fastext_ol24("Main Idx", "News", "Quiz 540", "Art 560"),
    }

    sub4: dict[int, str] = {
        0: format_header_ol0(0x199),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   A-Z DIRECTORY (S-Z) 4/4"
        ),
        3: divider,
        5: pair("SPORT INDEX", "300", "TV PICK OF DY", "606"),
        6: pair("STARS 12-SIGN", "550", "UK REGIONS", "160"),
        7: pair("STARS INDEX", "551", "WALES NEWS", "160"),
        8: pair("SUBTITLES", "888", "WEATHER INDEX", "400"),
        9: pair("TELESOFTWARE", "700", "WEATHER MAP", "401"),
        10: pair("TEST PAGE R&D", "198", "WORLD DEPTH", "142"),
        11: pair("TOP 40 CHARTS", "528", "WORLD NEWS", "115"),
        12: pair("TRAVEL & FLOOD", "430", "YOUTH NEWS", "570"),
        13: pair("TV MAIN GUIDE", "600", "ZODIAC SIGNS", "550"),
        19: divider,
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "ALL 8 MAGAZINES (100-888) ON AIR"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "CLICK ANY NUMBER ON CRT GLASS"
        ),
        24: format_fastext_ol24("Main Idx", "News", "Quiz 540", "Art 560"),
    }

    fl_az = FastextLinks(0x100, 0x101, 0x540, 0x560, 0x8FF, 0x100)
    return build_tti(
        PageSpec(
            page_number=0x199,
            description="A-Z Page Directory",
            source_path="P199.tti",
            subpages=[
                SubpageSpec(rows=sub1, fastext=fl_az),
                SubpageSpec(rows=sub2, fastext=fl_az),
                SubpageSpec(rows=sub3, fastext=fl_az),
                SubpageSpec(rows=sub4, fastext=fl_az),
            ],
        )
    )


def generate_full_carousel(
    *,
    offline: bool = False,
    use_llm: bool = True,
) -> dict[str, str]:
    """Generate and validate the complete BBC Ceefax `.tti` carousel."""
    news_bundle = fetch_news_bundle(offline=offline, use_llm=use_llm)
    weather = fetch_uk_weather(offline=offline)

    pages: dict[str, str] = {}
    p100_tpl = (TEMPLATES_DIR / "P100_index.tti").read_text(encoding="ascii")
    pages["P100.tti"] = _build_p100_carousel(p100_tpl, news_bundle["uk"])
    pages.update(build_news_pages(news_bundle))
    pages["P199.tti"] = _build_p199_az_index()
    pages.update(build_finance_pages(offline=offline))
    pages.update(build_football_pages(offline=offline))
    pages.update(
        build_weather_pages(
            weather,
            TEMPLATES_DIR / "P401_uk_weather_map.tti",
            offline=offline,
        )
    )
    pages.update(build_horoscope_pages(use_llm=use_llm and not offline))
    # Note: listings.py builds P500 (richer version with BBC Arts RSS), P501..503, P526, P555, P430, P600..640
    pages.update(build_travel_ent_tv_pages(offline=offline))
    pages.update(build_feature_pages(offline=offline))
    pages.update(build_other_channel_pages(offline=offline))
    pages.update(
        build_heritage_pages(
            offline=offline,
            weather_by_city={c.key: c for c in weather},
        )
    )
    pages["P888.tti"] = (TEMPLATES_DIR / "P888_tribute.tti").read_text(encoding="ascii")

    for fname, content in sorted(pages.items()):
        parse_and_validate_tti(content, source_name=fname)
    return pages


def write_carousel_to_disk(pages: dict[str, str], out_dir: Path) -> dict:
    # Remove any stale P*.tti files before writing the current carousel
    out_dir.mkdir(parents=True, exist_ok=True)
    for old_tti in out_dir.glob("P*.tti"):
        if old_tti.name not in pages:
            old_tti.unlink()

    manifest_entries = []
    for fname in sorted(pages):
        content = pages[fname]
        parsed = parse_and_validate_tti(content, source_name=fname)
        (out_dir / fname).write_bytes(content.encode("ascii"))
        manifest_entries.append(
            {
                "page": f"{parsed.page_number:03X}",
                "file": fname,
                "description": parsed.description,
                "subpages": len(parsed.subpages),
                "fastext": [f"{x:03X}" for x in parsed.subpages[0].fastext[:4]],
            }
        )

    manifest = {
        "service": "CEEFAX 1",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "page_count": len(manifest_entries),
        "pages": manifest_entries,
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Ceefax VBIT2 .tti carousel")
    parser.add_argument("--offline", action="store_true", help="Use deterministic offline fixtures")
    parser.add_argument("--no-llm", action="store_true", help="Skip Gemini API even if key is set")
    parser.add_argument("--dry-run", action="store_true", help="Validate all pages without writing")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_PAGES_DIR)
    args = parser.parse_args()

    pages = generate_full_carousel(
        offline=args.offline,
        use_llm=not args.no_llm,
    )
    if args.dry_run:
        print(f"Dry-run OK: validated {len(pages)} .tti pages in memory.")
        return 0

    manifest = write_carousel_to_disk(pages, args.output_dir)
    print(
        f"Wrote {manifest['page_count']} validated .tti pages + manifest.json to {args.output_dir}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
