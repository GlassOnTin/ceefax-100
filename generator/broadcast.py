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
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   A-Z DIRECTORY (A-F) 1/3"
        ),
        3: divider,
        5: pair("8085 BUS MON", "888", "CHANNEL 4 TV", "604"),
        6: pair("A-Z INDEX", "199", "CHANNEL 5 TV", "605"),
        7: pair("ALMANAC", "190", "CHESS", "568"),
        8: pair("ART GALLERY", "560", "COMMUNITY", "650"),
        9: pair("ARTS & ENT", "500", "CRICKET", "340"),
        10: pair("BACKCHAT MAIL", "506", "ENGLAND NEWS", "160"),
        11: pair("BBC INFO", "695", "FILM REVIEWS", "526"),
        12: pair("BBC1 LISTINGS", "601", "FINANCE INDEX", "200"),
        13: pair("BBC2 LISTINGS", "602", "FIVE-DAY WTHR", "403"),
        14: pair("BRAINBOX QUIZ", "540", "FLIGHTS", "440"),
        15: pair("BUSINESS", "201", "FOOTBALL", "302"),
        16: pair("CEEFAX MUSIC", "535", "FOOTBALL POOLS", "339"),
        17: pair("CHAMPIONSHIP", "324", "FORMULA 1", "360"),
        19: divider,
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "SUBPAGES 2/3 & 3/3 FOR G-Z INDEX"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "KEY ANY 3-DIGIT PAGE ON REMOTE"
        ),
        24: format_fastext_ol24("Main Idx", "News", "Quiz 540", "Art 560"),
    }

    sub2: dict[int, str] = {
        0: format_header_ol0(0x199),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   A-Z DIRECTORY (G-P) 2/3"
        ),
        3: divider,
        5: pair("FX STERLING", "220", "MAIN INDEX", "100"),
        6: pair("GAMES REVIEWS", "527", "MARKETS & GOLD", "205"),
        7: pair("HOME NEWS", "104", "MIX NEWSFLASH", "150"),
        8: pair("HOROSCOPES", "550", "N.IRELAND", "160"),
        9: pair("HORSE RACING", "660", "NEWS HEADLINES", "101"),
        10: pair("ITV1 LISTINGS", "603", "NEWS INDEX", "102"),
        11: pair("JOKES & PUNS", "546", "NEWS SUMMARY", "103"),
        12: pair("KITCHEN RECPE", "558", "NEWSROUND", "570"),
        13: pair("LEAGUE TABLES", "324", "ON THIS DAY", "190"),
        14: pair("LETTERS", "506", "POLITICS", "118"),
        15: pair("LIVE SCORES", "316", "POOLS COUPON", "339"),
        16: pair("LOTTERY", "555", "PREMIER TABLE", "324"),
        17: pair("ITV/C4 TEXT", "571", "PIXEL PRESS", "586"),
        19: divider,
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "SUBPAGE 3/3 FOR Q-Z DIRECTORY"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "CLICK ANY NUMBER ON CRT GLASS"
        ),
        24: format_fastext_ol24("Main Idx", "News", "Quiz 540", "Art 560"),
    }

    sub3: dict[int, str] = {
        0: format_header_ol0(0x199),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   A-Z DIRECTORY (Q-Z) 3/3"
        ),
        3: divider,
        5: pair("QUIZ BRAINBOX", "540", "SUBTITLES/8085", "888"),
        6: pair("RACING CARDS", "660", "TELESOFTWARE", "700"),
        7: pair("RADIO GUIDE", "640", "TEST PAGE R&D", "198"),
        8: pair("READ HEAR", "650", "TOP 40 CHARTS", "528"),
        9: pair("RECIPES", "558", "TRAVEL NEWS", "430"),
        10: pair("REGIONAL WTHR", "402", "TV MAIN GUIDE", "600"),
        11: pair("RIDDLES", "546", "UK REGIONS", "160"),
        12: pair("RUGBY UNION", "370", "WALES NEWS", "160"),
        13: pair("SCI-TECH", "154", "WEATHER INDEX", "400"),
        14: pair("SCOTLAND NEWS", "160", "WEATHER MAP", "401"),
        15: pair("SHIPPING FCST", "404", "WORLD NEWS", "115"),
        16: pair("SPORT INDEX", "300", "YOUTH NEWS", "570"),
        17: pair("SOUND CHECK", "587", "ORACLE & 4-TEL", "588"),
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
    pages.update(build_weather_pages(weather, TEMPLATES_DIR / "P401_uk_weather_map.tti"))
    pages.update(build_horoscope_pages(use_llm=use_llm and not offline))
    # Note: listings.py builds P500 (richer version with BBC Arts RSS), P501..503, P526, P555, P430, P600..640
    pages.update(build_travel_ent_tv_pages(offline=offline))
    pages.update(build_feature_pages())
    pages.update(build_other_channel_pages())
    pages.update(build_heritage_pages(offline=offline))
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
