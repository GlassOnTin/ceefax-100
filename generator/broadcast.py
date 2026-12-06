"""Broadcast pipeline orchestrator: regenerates `/pages/*.tti` and `manifest.json`.

Usage:
  python3 -m generator.broadcast                # Live RSS + Open-Meteo (+ Gemini if GEMINI_API_KEY set)
  python3 -m generator.broadcast --offline      # Deterministic offline build (CI test / airgapped)
  python3 -m generator.broadcast --dry-run      # Validate all pages in memory without writing disk
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from generator.feeds.football import build_football_pages
from generator.feeds.horoscopes import build_horoscope_pages
from generator.feeds.news import build_news_pages, fetch_news_stories
from generator.feeds.weather import build_weather_pages, fetch_uk_weather
from generator.tti_builder import (
    Ctrl,
    FastextLinks,
    PageSpec,
    SubpageSpec,
    build_tti,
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


def _patch_p100_headline(p100_template: str, headline_35: str) -> str:
    row6 = pad_ol_payload(
        f"{esc(Ctrl.DOUBLE_HEIGHT)}{headline_35[:35]:<35s}{esc(Ctrl.ALPHA_YELLOW)}102"
    )
    out = []
    for line in p100_template.splitlines():
        if line.startswith("OL,6,"):
            out.append(f"OL,6,{row6}")
        else:
            out.append(line)
    rendered = "\n".join(out) + "\n"
    parse_and_validate_tti(rendered, source_name="P100.tti")
    return rendered


def _build_p199_az_index() -> str:
    divider = f"{esc(Ctrl.MOSAIC_BLUE)}{esc(Ctrl.SEPARATED_MOSAICS)}" + ("," * 38)

    def pair(l_txt: str, l_pg: str, r_txt: str, r_pg: str) -> str:
        return pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{l_txt:<14s}{esc(Ctrl.ALPHA_WHITE)}{l_pg:>3s}"
            f"{esc(Ctrl.ALPHA_YELLOW)}{r_txt:<16s}{esc(Ctrl.ALPHA_WHITE)}{r_pg:>3s}"
        )

    rows: dict[int, str] = {
        0: format_header_ol0(0x199),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   A-Z PAGE DIRECTORY 199"
        ),
        3: divider,
        5: pair("8085 BUS MON", "888", "MAIN INDEX", "100"),
        6: pair("A-Z INDEX", "199", "NEWS HEADLINES", "101"),
        7: pair("CHAMPIONSHIP", "324", "NEWS STORIES", "102"),
        8: pair("ENTERTAINMENT", "500", "POOLS COUPON", "339"),
        9: pair("FOOTBALL", "302", "PREMIER TABLE", "324"),
        10: pair("HOROSCOPES", "550", "REGIONAL WTHR", "402"),
        11: pair("LATEST SCORES", "316", "SPORT INDEX", "300"),
        12: pair("LIVE AI MODE", "401", "TRIBUTE 1980", "888"),
        13: pair("LONDON TEMP", "401", "UK WEATHER MAP", "401"),
        15: divider,
        17: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_CYAN)}Every page listed above is live in the"
        ),
        18: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_CYAN)}carousel and VBIT2 broadcast directory."
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "KEY ANY 3-DIGIT PAGE ON REMOTE"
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
                    rows=rows,
                    fastext=FastextLinks(0x100, 0x101, 0x302, 0x401, 0x8FF, 0x100),
                )
            ],
        )
    )


def generate_full_carousel(
    *,
    offline: bool = False,
    use_llm: bool = True,
) -> dict[str, str]:
    """Generate and validate the entire Ceefax `.tti` carousel in memory."""
    stories = fetch_news_stories(offline=offline, use_llm=use_llm)
    weather = fetch_uk_weather(offline=offline)

    pages: dict[str, str] = {}
    p100_tpl = (TEMPLATES_DIR / "P100_index.tti").read_text(encoding="ascii")
    pages["P100.tti"] = _patch_p100_headline(p100_tpl, stories[0].headline_35)
    pages.update(build_news_pages(stories))
    pages["P199.tti"] = _build_p199_az_index()
    pages.update(build_football_pages(offline=offline))
    pages.update(build_weather_pages(weather, TEMPLATES_DIR / "P401_uk_weather_map.tti"))
    pages.update(build_horoscope_pages(use_llm=use_llm and not offline))
    pages["P888.tti"] = (TEMPLATES_DIR / "P888_tribute.tti").read_text(encoding="ascii")

    # Validate every generated file before returning
    for fname, content in sorted(pages.items()):
        parse_and_validate_tti(content, source_name=fname)
    return pages


def write_carousel_to_disk(pages: dict[str, str], out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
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
