"""Broadcast pipeline orchestrator: regenerates `/pages/*.tti` and `manifest.json`.

Generates the full ~50-page BBC Ceefax magazine lineup (100-888) with zero dead
directory links.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from generator.feeds.finance import build_finance_pages
from generator.feeds.football import build_football_pages
from generator.feeds.horoscopes import build_horoscope_pages
from generator.feeds.listings import build_travel_ent_tv_pages
from generator.feeds.news import build_news_pages, fetch_news_bundle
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
        10: pair("NEWS INDEX", "102", "NEWS SUMMARY", "103"),
        11: pair("WORLD NEWS", "115", "UK REGIONS", "160"),
        12: pair("POLITICS", "118", "NEWSFLASH", "150"),
        13: pair("FINANCE", "200", "STERLING £ FX", "220"),
        14: " " * 40,
        15: pair("SPORT INDEX", "300", "FOOTBALL", "302"),
        16: pair("LIVE SCORES", "316", "LEAGUE TABLES", "324"),
        17: pair("FOOTBALL POOLS", "339", "WEATHER MAP", "401"),
        18: pair("TRAVEL NEWS", "430", "TV LISTINGS", "600"),
        19: pair("ENTERTAINMENT", "500", "HOROSCOPES", "550"),
        20: pair("LOTTERY", "555", "RADIO", "640"),
        21: pair("SCI-TECH", "154", "8085 TRIBUTE", "888"),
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
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   A-Z DIRECTORY (A-M) 1/2"
        ),
        3: divider,
        5: pair("8085 BUS MON", "888", "FOOTBALL", "302"),
        6: pair("A-Z INDEX", "199", "FOOTBALL POOLS", "339"),
        7: pair("ARTS & ENT", "500", "FX STERLING", "220"),
        8: pair("BBC1 LISTINGS", "601", "HOME NEWS", "104"),
        9: pair("BBC2 LISTINGS", "602", "HOROSCOPES", "550"),
        10: pair("BUSINESS", "201", "ITV1 LISTINGS", "603"),
        11: pair("CHANNEL 4 TV", "604", "LEAGUE TABLES", "324"),
        12: pair("ENGLAND NEWS", "160", "LIVE SCORES", "316"),
        13: pair("FILM REVIEWS", "526", "LOTTERY", "555"),
        14: pair("FINANCE INDEX", "200", "MAIN INDEX", "100"),
        15: pair("FIVE-DAY WTHR", "403", "MIX NEWSFLASH", "150"),
        17: divider,
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "SUBPAGE 2 FOR N-Z DIRECTORY"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "KEY ANY 3-DIGIT PAGE ON REMOTE"
        ),
        24: format_fastext_ol24("Main Idx", "News", "Football", "Weather"),
    }

    sub2: dict[int, str] = {
        0: format_header_ol0(0x199),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   A-Z DIRECTORY (N-Z) 2/2"
        ),
        3: divider,
        5: pair("N.IRELAND", "160", "SPORT STORIES", "303"),
        6: pair("NEWS HEADLINES", "101", "SUBTITLES/8085", "888"),
        7: pair("NEWS INDEX", "102", "SUMMARY NEWS", "103"),
        8: pair("NEWSFLASH BOX", "150", "TABLES (EFL)", "324"),
        9: pair("POLITICS", "118", "TRAVEL NEWS", "430"),
        10: pair("POOLS COUPON", "339", "TV MAIN GUIDE", "600"),
        11: pair("PREMIER TABLE", "324", "UK REGIONS", "160"),
        12: pair("RADIO GUIDE", "640", "WALES NEWS", "160"),
        13: pair("REGIONAL WTHR", "402", "WEATHER INDEX", "400"),
        14: pair("SCI-TECH", "154", "WEATHER MAP", "401"),
        15: pair("SCOTLAND NEWS", "160", "WORLD NEWS", "115"),
        17: divider,
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "ALL LISTED PAGES LIVE IN CAROUSEL"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "CLICK ANY NUMBER ON CRT GLASS"
        ),
        24: format_fastext_ol24("Main Idx", "News", "Football", "Weather"),
    }

    return build_tti(
        PageSpec(
            page_number=0x199,
            description="A-Z Page Directory",
            source_path="P199.tti",
            subpages=[
                SubpageSpec(
                    rows=sub1,
                    fastext=FastextLinks(0x100, 0x101, 0x302, 0x401, 0x8FF, 0x100),
                ),
                SubpageSpec(
                    rows=sub2,
                    fastext=FastextLinks(0x100, 0x101, 0x302, 0x401, 0x8FF, 0x100),
                ),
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
