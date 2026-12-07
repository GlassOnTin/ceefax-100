"""Ceefax 200s Finance Magazine: BBC Business stories (200-203) & Live Sterling FX (220)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from generator.feeds.news import build_story_page
from generator.sub_editor import USER_AGENT, WireArticle, fetch_bbc_rss_articles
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

BBC_BUSINESS_RSS = "https://feeds.bbci.co.uk/news/business/rss.xml"
FRANKFURTER_GBP_URL = (
    "https://api.frankfurter.dev/v1/latest"
    "?base=GBP&symbols=USD,EUR,JPY,CHF,AUD,CAD,SEK,NOK,NZD,PLN"
)

FALLBACK_FX: dict[str, float] = {
    "USD": 1.2745,
    "EUR": 1.2038,
    "JPY": 191.40,
    "CHF": 1.1215,
    "AUD": 1.9820,
    "CAD": 1.7965,
    "SEK": 13.88,
    "NOK": 14.12,
    "NZD": 2.1740,
    "PLN": 5.1420,
}

FALLBACK_BIZ: list[WireArticle] = [
    WireArticle(
        title="Sterling steady ahead of Bank rate vote",
        headline_35="STERLING STEADY BEFORE RATE VOTE",
        short_index_35="Sterling steady before rate vote",
        category="FINANCE",
        paragraphs=[
            "Currency dealers kept sterling in a narrow range against the dollar and euro in London trading.",
            "Gilt yields edged slightly lower following calmer European wholesale gas prices.",
            "Attention turns to Thursday's Bank of England minutes.",
        ],
    ),
    WireArticle(
        title="High-street retailers gear up for late rush",
        headline_35="RETAILERS GEAR UP FOR DECEMBER RUSH",
        short_index_35="Retailers gear up for December rush",
        category="BUSINESS",
        paragraphs=[
            "Department stores and grocers reported brisk weekend footfall across regional shopping centres.",
            "Click-and-collect orders rose twelve per cent compared with the first week of December last year.",
            "Warehouse operators added extra overnight trunking shifts.",
        ],
    ),
    WireArticle(
        title="UK engineering exports rise in third quarter",
        headline_35="ENGINEERING EXPORTS RISE IN Q3",
        short_index_35="Engineering exports rise in Q3",
        category="INDUSTRY",
        paragraphs=[
            "Precision aerospace and grid-equipment manufacturers posted stronger European order books.",
            "Trade bodies credited easing component lead times across Midlands supply chains.",
            "Capital investment intentions ticked higher for the new year.",
        ],
    ),
]


def _finance_masthead() -> dict[int, str]:
    # BBC [B][B][C] + Cyan/Blue CITY FINANCE mosaic masthead
    return {
        1: (
            f"{esc(Ctrl.MOSAIC_WHITE)}j#3kj#3kj#3k"
            f"{esc(Ctrl.MOSAIC_BLUE)}{esc(Ctrl.NEW_BACKGROUND)}{esc(Ctrl.MOSAIC_CYAN)}"
            "h<$|0|h4|h<$|h4|h<$|h<$ "
        ),
        2: (
            f"{esc(Ctrl.MOSAIC_WHITE)}j $kj $kj 'k"
            f"{esc(Ctrl.MOSAIC_BLUE)}{esc(Ctrl.NEW_BACKGROUND)}{esc(Ctrl.MOSAIC_CYAN)}"
            "jw\x7f)\x7fj55\x7fjw1\x7fj55\x7fjw\x7fjw1 "
        ),
        3: (
            f'{esc(Ctrl.MOSAIC_WHITE)}"###"###"###'
            f"{esc(Ctrl.MOSAIC_BLUE)}///-.,/,-.,-.,-.,-.,-.,///"
        ),
    }


def fetch_gbp_rates(*, offline: bool = False) -> tuple[str, dict[str, float]]:
    if offline:
        return ("ECB REF", dict(FALLBACK_FX))
    req = urllib.request.Request(FRANKFURTER_GBP_URL, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=8.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        rates = {k: float(v) for k, v in (data.get("rates") or {}).items()}
        date_str = str(data.get("date") or "LATEST")
        if "USD" in rates and "EUR" in rates:
            merged = dict(FALLBACK_FX)
            merged.update(rates)
            return (date_str, merged)
    except (urllib.error.URLError, TimeoutError, ValueError):
        pass
    return ("ECB REF", dict(FALLBACK_FX))


def build_finance_pages(*, offline: bool = False) -> dict[str, str]:
    mast = _finance_masthead()
    divider = f"{esc(Ctrl.MOSAIC_CYAN)}{esc(Ctrl.SEPARATED_MOSAICS)}" + ("," * 38)

    biz = (
        list(FALLBACK_BIZ)
        if offline
        else fetch_bbc_rss_articles([BBC_BUSINESS_RSS], "FINANCE", limit=4)
    )
    while len(biz) < 3:
        biz.append(FALLBACK_BIZ[len(biz)])

    fx_date, rates = fetch_gbp_rates(offline=offline)
    out: dict[str, str] = {}

    # --- P200 Finance Main Index + Live £ Rates Snapshot ---
    p200_rows: dict[int, str] = {
        0: format_header_ol0(0x200),
        **mast,
        4: pad_ol_payload(
            f"{esc(Ctrl.DOUBLE_HEIGHT)}{biz[0].headline_35:<35s}{esc(Ctrl.ALPHA_YELLOW)}201"
        ),
        5: " " * 40,
        6: divider,
        7: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_WHITE)}{biz[1].short_index_35:<35s}{esc(Ctrl.ALPHA_YELLOW)}202"
        ),
        8: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_WHITE)}{biz[2].short_index_35:<35s}{esc(Ctrl.ALPHA_YELLOW)}203"
        ),
        10: divider,
        11: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, f"STERLING TOURIST/INTERBANK ({fx_date})"
        ),
        13: format_coloured_text_row(
            Ctrl.ALPHA_CYAN,
            f"£1 = US Dollar {rates['USD']:6.4f}  Euro    {rates['EUR']:6.4f}",
        ),
        15: format_coloured_text_row(
            Ctrl.ALPHA_CYAN,
            f"£1 = Japan Yen {rates['JPY']:6.2f}  Swiss F {rates['CHF']:6.4f}",
        ),
        17: format_coloured_text_row(
            Ctrl.ALPHA_CYAN,
            f"£1 = Aus Dol   {rates['AUD']:6.4f}  Can Dol {rates['CAD']:6.4f}",
        ),
        19: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{'MARKETS & GOLD':<15s}{esc(Ctrl.ALPHA_WHITE)}205 "
            f"{esc(Ctrl.ALPHA_YELLOW)}{'FULL # TABLE':<14s}{esc(Ctrl.ALPHA_WHITE)}220"
        ),
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "MARKETS 205   £ RATES 220   NEWS 101"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "BBC CEEFAX CITY & BUSINESS SECTION"
        ),
        24: format_fastext_ol24("Lead Biz", "£ Rates", "News", "Main Index"),
    }
    out["P200.tti"] = build_tti(
        PageSpec(
            page_number=0x200,
            description="Finance and Business Index",
            source_path="P200.tti",
            subpages=[
                SubpageSpec(
                    rows=p200_rows,
                    fastext=FastextLinks(0x201, 0x220, 0x101, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )

    # --- P201..P203 Business Story Pages ---
    for i, st in enumerate(biz[:3]):
        p_dec = 201 + i
        nxt = 201 + ((i + 1) % 3)
        out[f"P{p_dec}.tti"] = build_story_page(p_dec, st, nxt)

    # --- P220 Full Sterling Currency Table ---
    fx_names = [
        ("USD", "US Dollar     "),
        ("EUR", "Euro          "),
        ("JPY", "Japanese Yen  "),
        ("CHF", "Swiss Franc   "),
        ("AUD", "Australian Dol"),
        ("CAD", "Canadian Dol  "),
        ("SEK", "Swedish Krona "),
        ("NOK", "Norwegian Krn "),
        ("NZD", "NZ Dollar     "),
        ("PLN", "Polish Zloty  "),
    ]
    p220_rows: dict[int, str] = {
        0: format_header_ol0(0x220),
        **mast,
        4: format_coloured_text_row(
            Ctrl.ALPHA_YELLOW, f"STERLING EXCHANGE RATES ({fx_date})"
        ),
        5: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "CURRENCY         CODE   PER £1 STERLING"
        ),
        6: divider,
    }
    for idx, (code, label) in enumerate(fx_names):
        val = rates.get(code, 1.0)
        col = Ctrl.ALPHA_WHITE if idx % 2 == 0 else Ctrl.ALPHA_CYAN
        fmt_val = f"{val:9.2f}" if val >= 20 else f"{val:9.4f}"
        p220_rows[7 + idx] = format_coloured_text_row(
            col, f"{label}   {code}        {fmt_val}"
        )
    p220_rows[18] = divider
    p220_rows[19] = format_coloured_text_row(
        Ctrl.ALPHA_YELLOW, "ECB reference mid-market rates via live"
    )
    p220_rows[20] = format_coloured_text_row(
        Ctrl.ALPHA_YELLOW, "Frankfurter feed; refreshed in browser."
    )
    p220_rows[22] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "FINANCE INDEX 200   TRAVEL 430"
    )
    p220_rows[23] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "HEADLINES 101   MAIN INDEX 100"
    )
    p220_rows[24] = format_fastext_ol24("Finance", "Biz News", "Travel", "Main Index")
    out["P220.tti"] = build_tti(
        PageSpec(
            page_number=0x220,
            description="Sterling Exchange Rates",
            source_path="P220.tti",
            subpages=[
                SubpageSpec(
                    rows=p220_rows,
                    fastext=FastextLinks(0x200, 0x201, 0x430, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )

    return out
