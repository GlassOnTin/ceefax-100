"""Open-Meteo 11-city UK weather -> BBC/NMS 11-region P401 Map, P402 Table, & P403 5-Day.

P401 11-region UK separated-mosaic coastline & HOLD_MOSAICS seam geometry adapted from
`weathermap.php` (Copyright (c) 2016 Peter Kwan, 2018 Nathan J. Dane, MIT License).
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import textwrap
import urllib.error
import urllib.request

from generator.tti_builder import (
    Ctrl,
    FastextLinks,
    PageSpec,
    SubpageSpec,
    build_tti,
    build_x26_packets,
    build_x28_level25_packet,
    esc,
    format_banner_row,
    format_coloured_text_row,
    format_fastext_ol24,
    format_header_ol0,
    pad_ol_payload,
    x26_g2_char,
    x26_set_row,
)

# Canonical 11 UK Met Office regions in BBC Ceefax grouping order
UK_CITIES: dict[str, tuple[str, float, float]] = {
    "inverness": ("Inverness", 57.4778, -4.2247),
    "aberdeen": ("Aberdeen", 57.1497, -2.0943),
    "edinburgh": ("Edinburgh", 55.9533, -3.1883),
    "newcastle": ("Newcastle", 54.9783, -1.6178),
    "manchester": ("Manchester", 53.4808, -2.2426),
    "cardiff": ("Cardiff", 51.4816, -3.1791),
    "cambridge": ("Cambridge", 52.2053, 0.1218),
    "stafford": ("Stafford", 52.8066, -2.1169),
    "london": ("London", 51.5074, -0.1278),
    "exeter": ("Exeter", 50.7184, -3.5339),
    "belfast": ("Belfast", 54.5973, -5.9301),
}

# Short whole-word phrases (every word <= 7 chars so even narrow coastal slots wrap cleanly)
WMO_CONDITIONS: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly dry",
    2: "Sunny spells",
    3: "Cloudy",
    45: "Mist or fog",
    48: "Rime fog",
    51: "Light drizzle",
    53: "Drizzle",
    55: "Thick drizzle",
    61: "Light rain",
    63: "Rain",
    65: "Heavy rain",
    71: "Light snow",
    73: "Snow",
    75: "Heavy snow",
    80: "Showers",
    81: "Heavy showers",
    82: "Squalls",
    95: "Thunder",
}


@dataclass
class DayForecast:
    day_name: str
    max_c: int
    min_c: int
    condition: str


@dataclass
class CityWeather:
    key: str
    label: str
    temp_c: int
    max_c: int
    min_c: int
    wind_kmh: int
    condition: str
    tonight_cond: str = "Clear sky"
    five_day: list[DayForecast] = field(default_factory=list)


FALLBACK_FIVE_DAY: list[DayForecast] = [
    DayForecast("MON", 8, 2, "Sunny spells"),
    DayForecast("TUE", 7, 1, "Showers"),
    DayForecast("WED", 6, 0, "Mainly dry"),
    DayForecast("THU", 9, 4, "Rain"),
    DayForecast("FRI", 10, 5, "Showers"),
]

FALLBACK_WEATHER: list[CityWeather] = [
    CityWeather("inverness", "Inverness", 5, 6, -1, 34, "Showers", "Frost risk", list(FALLBACK_FIVE_DAY)),
    CityWeather("aberdeen", "Aberdeen", 6, 7, 0, 30, "Showers", "Frost risk", list(FALLBACK_FIVE_DAY)),
    CityWeather("edinburgh", "Edinburgh", 7, 8, 1, 28, "Sunny spells", "Frost risk", list(FALLBACK_FIVE_DAY)),
    CityWeather("newcastle", "Newcastle", 7, 8, 2, 26, "Sunny spells", "Clear sky", list(FALLBACK_FIVE_DAY)),
    CityWeather("manchester", "Manchester", 8, 9, 2, 22, "Mainly dry", "Mist or fog", list(FALLBACK_FIVE_DAY)),
    CityWeather("cardiff", "Cardiff", 10, 11, 4, 24, "Sunny spells", "Mainly dry", list(FALLBACK_FIVE_DAY)),
    CityWeather("cambridge", "Cambridge", 9, 10, 3, 20, "Mainly dry", "Clear sky", list(FALLBACK_FIVE_DAY)),
    CityWeather("stafford", "Stafford", 8, 9, 2, 21, "Mainly dry", "Mist or fog", list(FALLBACK_FIVE_DAY)),
    CityWeather("london", "London", 10, 11, 4, 19, "Mainly dry", "Clear sky", list(FALLBACK_FIVE_DAY)),
    CityWeather("exeter", "Exeter", 11, 12, 5, 25, "Sunny spells", "Mainly dry", list(FALLBACK_FIVE_DAY)),
    CityWeather("belfast", "Belfast", 8, 9, 3, 31, "Showers", "Cloudy", list(FALLBACK_FIVE_DAY)),
]

# Compact <=9-char labels for the 11-city P402 summary table so nothing clips mid-word
_TABLE_SHORT_COND: dict[str, str] = {
    "Light drizzle": "Lt drizzl",
    "Thick drizzle": "Thk driz",
    "Sunny spells": "Sun spell",
    "Mist or fog": "Mist/fog",
    "Light rain": "Lt rain",
    "Heavy rain": "Hvy rain",
    "Light snow": "Lt snow",
    "Heavy snow": "Hvy snow",
    "Heavy showers": "Hvy shwrs",
    "Frost risk": "Frost rsk",
}
# High-contrast WST palette (avoids dark MOSAIC_BLUE so regions pop against both black & navy sea)
_WEATHER_GROUP_PALETTE: list[tuple[Ctrl, Ctrl]] = [
    (Ctrl.MOSAIC_CYAN, Ctrl.ALPHA_CYAN),
    (Ctrl.MOSAIC_YELLOW, Ctrl.ALPHA_YELLOW),
    (Ctrl.MOSAIC_GREEN, Ctrl.ALPHA_GREEN),
    (Ctrl.MOSAIC_MAGENTA, Ctrl.ALPHA_MAGENTA),
    (Ctrl.MOSAIC_WHITE, Ctrl.ALPHA_WHITE),
    (Ctrl.MOSAIC_RED, Ctrl.ALPHA_RED),
]

# Coastal text-slot geometry for each of the 11 Met Office map regions: (text_width, right_align)
_COASTAL_SLOT_SPECS: dict[str, tuple[int, bool]] = {
    "inverness": (15, True),
    "aberdeen": (15, True),
    "edinburgh": (14, True),
    "newcastle": (13, True),
    "manchester": (10, True),
    "cardiff": (12, False),
    "cambridge": (7, True),
    "stafford": (12, False),
    "london": (9, True),
    "exeter": (12, False),
    "belfast": (10, False),
}


def fetch_uk_weather(*, offline: bool = False) -> list[CityWeather]:
    """Query Open-Meteo for current + 5-day forecast across all 11 UK map regions."""
    if offline:
        return list(FALLBACK_WEATHER)

    keys = list(UK_CITIES.keys())
    lats = ",".join(f"{UK_CITIES[k][1]:.4f}" for k in keys)
    lons = ",".join(f"{UK_CITIES[k][2]:.4f}" for k in keys)
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lats}&longitude={lons}"
        "&current=temperature_2m,weather_code,wind_speed_10m"
        "&daily=weather_code,temperature_2m_max,temperature_2m_min"
        "&timezone=Europe%2FLondon&forecast_days=5"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Ceefax100-Weather/1.2"})
    try:
        with urllib.request.urlopen(req, timeout=10.0) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        if not isinstance(payload, list) or len(payload) != len(keys):
            return list(FALLBACK_WEATHER)

        from datetime import datetime

        results: list[CityWeather] = []
        for k, entry in zip(keys, payload):
            cur = entry.get("current", {})
            daily = entry.get("daily", {})
            t_now = round(float(cur.get("temperature_2m", 8.0)))
            w_code = int(cur.get("weather_code", 2))
            wind = round(float(cur.get("wind_speed_10m", 18.0)))

            maxs = daily.get("temperature_2m_max") or [t_now]
            mins = daily.get("temperature_2m_min") or [t_now - 4]
            d_codes = daily.get("weather_code") or [w_code]
            dates = daily.get("time") or []

            five: list[DayForecast] = []
            for d_i in range(min(5, len(maxs), len(mins))):
                d_label = "DAY"
                if d_i < len(dates):
                    try:
                        d_label = datetime.strptime(dates[d_i], "%Y-%m-%d").strftime("%a").upper()
                    except ValueError:
                        d_label = f"D+{d_i}"
                c_code = int(d_codes[d_i]) if d_i < len(d_codes) else w_code
                five.append(
                    DayForecast(
                        day_name=d_label,
                        max_c=max(-9, min(99, round(float(maxs[d_i])))),
                        min_c=max(-9, min(99, round(float(mins[d_i])))),
                        condition=WMO_CONDITIONS.get(c_code, "Variable"),
                    )
                )

            t_min0 = max(-9, min(99, round(float(mins[0]))))
            tonight_c = "Frost risk" if t_min0 <= 1 else WMO_CONDITIONS.get(w_code, "Clear sky")
            results.append(
                CityWeather(
                    key=k,
                    label=UK_CITIES[k][0],
                    temp_c=max(-9, min(99, t_now)),
                    max_c=max(-9, min(99, round(float(maxs[0])))),
                    min_c=t_min0,
                    wind_kmh=max(0, min(199, wind)),
                    condition=WMO_CONDITIONS.get(w_code, "Cloudy"),
                    tonight_cond=tonight_c,
                    five_day=five or list(FALLBACK_FIVE_DAY),
                )
            )
        return results
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
        return list(FALLBACK_WEATHER)


def render_uk_map_rows(
    by_key: dict[str, CityWeather],
    *,
    night_mode: bool,
    sub_idx: int,
    total_subs: int = 2,
) -> dict[int, str]:
    """Render rows 0..24 for the 11-region BBC/NMS UK Weather Map + North Atlantic telemetry."""
    ordered_keys = list(UK_CITIES.keys())
    temps = {
        k: max(-9, min(99, by_key[k].min_c if night_mode else by_key[k].temp_c))
        for k in ordered_keys
    }

    # Group regions sharing the same condition -> shared colour + single coastal label!
    cond_groups: dict[str, list[str]] = {}
    for k in ordered_keys:
        cond = by_key[k].tonight_cond if night_mode else by_key[k].condition
        cond_groups.setdefault(cond, []).append(k)

    # Sort largest groups first so dominant UK weather gets Cyan / Yellow / Green
    sorted_groups = sorted(cond_groups.items(), key=lambda kv: (-len(kv[1]), ordered_keys.index(kv[1][0])))

    mos_by_key: dict[str, str] = {}
    coastal_lines: dict[str, tuple[str, str]] = {}

    for k in ordered_keys:
        width, _ = _COASTAL_SLOT_SPECS[k]
        blank = " " * (width + 1)
        coastal_lines[k] = (blank, blank)

    for g_idx, (cond_text, members) in enumerate(sorted_groups):
        mos_ctrl, alpha_ctrl = _WEATHER_GROUP_PALETTE[g_idx % len(_WEATHER_GROUP_PALETTE)]
        for m in members:
            mos_by_key[m] = esc(mos_ctrl)

        # Pick the member in this group with the widest coastal label slot if lead is narrow,
        # preferring the northernmost/canonical member when wide enough to fit cleanly.
        leader = members[0]
        if _COASTAL_SLOT_SPECS[leader][0] < 9:
            wider = [m for m in members if _COASTAL_SLOT_SPECS[m][0] >= 10]
            if wider:
                leader = wider[0]

        width, right_align = _COASTAL_SLOT_SPECS[leader]
        wrapped = textwrap.wrap(cond_text, width=width, break_long_words=True) or [cond_text[:width]]
        l1_raw = wrapped[0][:width]
        l2_raw = wrapped[1][:width] if len(wrapped) > 1 else ""

        def _fmt_slot(txt: str) -> str:
            if not txt:
                return " " * (width + 1)
            aligned = txt.rjust(width) if right_align else txt.ljust(width)
            return f"{esc(alpha_ctrl)}{aligned}"

        coastal_lines[leader] = (_fmt_slot(l1_raw), _fmt_slot(l2_raw))

    a1 = mos_by_key["inverness"]
    a2 = mos_by_key["aberdeen"]
    a3 = mos_by_key["edinburgh"]
    a4 = mos_by_key["newcastle"]
    a5 = mos_by_key["manchester"]
    a6 = mos_by_key["cardiff"]
    a7 = mos_by_key["stafford"]
    a8 = mos_by_key["cambridge"]
    a9 = mos_by_key["london"]
    a10 = mos_by_key["exeter"]
    a11 = mos_by_key["belfast"]

    in1, in2 = coastal_lines["inverness"]
    ab1, ab2 = coastal_lines["aberdeen"]
    ed1, ed2 = coastal_lines["edinburgh"]
    ne1, ne2 = coastal_lines["newcastle"]
    ma1, ma2 = coastal_lines["manchester"]
    cr1, cr2 = coastal_lines["cardiff"]
    ca1, ca2 = coastal_lines["cambridge"]
    st1, st2 = coastal_lines["stafford"]
    lo1, lo2 = coastal_lines["london"]
    ex1, ex2 = coastal_lines["exeter"]
    be1, be2 = coastal_lines["belfast"]

    G = esc(Ctrl.ALPHA_WHITE)
    Z = esc(Ctrl.SEPARATED_MOSAICS)
    H = esc(Ctrl.HOLD_MOSAICS)

    lo_t = min(temps.values())
    hi_t = max(temps.values())
    avg_wind = sum(by_key[k].wind_kmh for k in ordered_keys) // len(ordered_keys)

    # Top-left North Atlantic telemetry key (cols 0..10 on rows 2..4, 11 cells wide)
    mode_lbl = "MIN  DEG C" if night_mode else "NOW  DEG C"
    span_lbl = f"{lo_t}C TO {hi_t}C"
    wind_lbl = f"WIND {avg_wind}KMH"
    r2_left = f"{esc(Ctrl.ALPHA_YELLOW)}{mode_lbl:<10s}"
    r3_left = f"{esc(Ctrl.ALPHA_WHITE)}{span_lbl[:10]:<10s}"
    r4_left = f"{esc(Ctrl.ALPHA_CYAN)}{wind_lbl[:10]:<10s}"
    sub_tag = f" {sub_idx}/{total_subs} " if total_subs > 1 else " MAP "

    banner_txt = (
        "BBC WEATHER   TONIGHT MIN C    2/2"
        if night_mode
        else (
            "BBC WEATHER   UK LIVE TEMP C   1/2"
            if total_subs > 1
            else "BBC WEATHER   UK LIVE TEMP C"
        )
    )

    raw_rows: dict[int, str] = {
        0: format_header_ol0(0x401),
        1: format_banner_row(Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, banner_txt),
        2: f"{r2_left}{H}{Z}{a1} 4`~\x7f|\x7f}}            {G}{sub_tag}",
        3: f"{r3_left}{Z}{a1}`?0~{G}{temps['inverness']:2d}{a1}%  {in1}",
        4: f"{r4_left}{a1}{Z}j**\x7f\x7f\x7fgppp {in2}",
        5: f"           {H}{Z}{a2}({{\x7f\x7f\x7f\x7f\x7f\x7f\x7f5                ",
        6: f"            {Z}{a2}!'~\x7f{G}{temps['aberdeen']:2d}{a2}\x7f!{ab1}",
        7: f"           {H}{Z}{a2} ~o\x7f\x7f\x7f\x7fw1 {ab2}",
        8: f"{be1}{H}{Z}{a3}*y?\x7f\x7f\x7f\x7fsp  {ed1}",
        9: f"{be2}{H}{Z}{a3}j)\"\x7f{G} {temps['edinburgh']:2d}{a3}}} {ed2}",
        10: f"       {H}{Z}{a11}p|\x7ft {a3}x\x7f{a4}g\x7f\x7f\x7f\x7f0 {ne1}",
        11: f"       {Z}{a11}n{G}{temps['belfast']:2d}{a11}t{a3}+\"{a4}\x7f{G}{temps['newcastle']:2d}{a4}\x7f {ne2}",
        12: f"       {Z}{a11}+\x7f\x7f\x7f\x7f\x7f{a4}`4{a4}+\x7f\x7f\x7f\x7f\x7f|0             ",
        13: f"        {Z}{a11}+%*o!{a4}\" {a5} *\x7f\x7f\x7f\x7f\x7fu  {ma1}",
        14: f"             {H}{Z}{a6}`  {a5}*\x7f{G} {temps['manchester']:2d}{a5}}} {ma2}",
        15: f"{st1}{H}{Z}{a6}k|\x7f\x7f{a7}\x7f\x7f\x7f\x7f\x7f\x7f\x7f            ",
        16: f"{st2}{H}{Z}{a6}'o\x7f\x7f{G} {temps['stafford']:2d}{a8}\x7f\x7f}}z\x7ft {ca1}",
        17: f"{cr1}  {Z}{a6}j\x7f{H}\x7f{a7}\x7f\x7f\x7f{G} {temps['cambridge']:2d}{a8}\x7f {ca2}",
        18: f"{cr2}{Z}{a6}x|\x7f{H}{G} {temps['cardiff']:2d}{a8}\x7f\x7f\x7f\x7f\x7f\x7f'         ",
        19: f"             {H}{Z}{a6}! +/'i\x7f{a9}\x7f\x7f\x7f\x7f\x7fqp0        ",
        20: f"{ex1}{H}{Z}{a10}  t\x7f\x7f\x7f\x7f\x7f{G} {temps['london']:2d}{a9}\x7f/!        ",
        21: f"{ex2}{Z}{a10} z{G}{temps['exeter']:2d}{a10}\x7f{H}/s/{a9}/? {lo1}",
        22: f"            {Z}{a10}8?' \"'    \"    {lo2}",
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "402 SUMMARY  403 5-DAY  404 SHIPPING"
        ),
        24: format_fastext_ol24("Summary", "5-Day", "Shipping", "Main Index"),
    }
    return {r: pad_ol_payload(line) for r, line in raw_rows.items()}


def _build_coloured_map_subpage(
    by_key: dict[str, CityWeather],
    *,
    night_mode: bool,
    sub_idx: int,
) -> SubpageSpec:
    out_rows = render_uk_map_rows(by_key, night_mode=night_mode, sub_idx=sub_idx, total_subs=2)

    # Level 2.5 X/28/0: CLUT 16 = deep Atlantic sea-navy 0x013 (night 0x002),
    # plus X/26 G2 degree symbol ('°') on Row 2 ("NOW   °C  " / "MIN   °C  ")!
    sea_rgb = 0x002 if night_mode else 0x013
    x28_sea = build_x28_level25_packet(
        clut2_3_rgb12=[sea_rgb],
        default_screen_colour=16,
        default_row_colour=16,
        black_bg_substitution=True,
    )
    x26_deg = build_x26_packets(
        [
            x26_set_row(2, 0),
            x26_g2_char(6, ord(" ")),
            x26_g2_char(7, ord(" ")),
            x26_g2_char(8, 0x30),  # '°' right before 'C' at col 9 ("NOW    °C ")
        ]
    )

    return SubpageSpec(
        rows=out_rows,
        fastext=FastextLinks(0x402, 0x403, 0x404, 0x100, 0x8FF, 0x100),
        cycle_seconds=15,
        extra_packets=[x28_sea, *x26_deg],
    )


def build_weather_pages(
    cities: list[CityWeather],
    p401_template_path: Path | None = None,
) -> dict[str, str]:
    """Build P400 (Index), P401 (2-subpage 11-region Map), P402 (11-City Table), P403 (5-Day)."""
    del p401_template_path  # Map geometry is generated directly with full 11-region grouping
    by_key = {c.key: c for c in FALLBACK_WEATHER}
    for c in cities:
        by_key[c.key] = c
    ordered_cities = [by_key[k] for k in UK_CITIES]

    p401_tti = build_tti(
        PageSpec(
            page_number=0x401,
            description="UK Weather Map (Day & Night)",
            source_path="P401.tti",
            subpages=[
                _build_coloured_map_subpage(by_key, night_mode=False, sub_idx=1),
                _build_coloured_map_subpage(by_key, night_mode=True, sub_idx=2),
            ],
        )
    )

    divider = f"{esc(Ctrl.MOSAIC_CYAN)}{esc(Ctrl.SEPARATED_MOSAICS)}" + ("," * 38)

    # --- P402 UK 11-City Regional Weather & Wind Summary ---
    p402_rows: dict[int, str] = {
        0: format_header_ol0(0x402),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC WEATHER   11-CITY UK TELEMETRY"
        ),
        2: divider,
        3: pad_ol_payload(f"{esc(Ctrl.ALPHA_YELLOW)}CITY       NOW  MAX  MIN  WND WEATHER"),
        4: divider,
    }
    x26_deg_triplets: list[int] = []
    for idx, c in enumerate(ordered_cities):
        r = 5 + idx  # Rows 5..15 (all 11 UK cities!)
        row_col = Ctrl.ALPHA_WHITE if idx % 2 == 0 else Ctrl.ALPHA_CYAN
        # Col 0=colour, 1..10=label(10), 11=' ', 12..13=now, 14=' ', 15='C',
        # 16=' ', 17..18=max, 19=' ', 20='C', 21=' ', 22..23=min, 24=' ', 25='C',
        # 26=' ', 27..28=wind, 29='k', 30=' ', 31..39=condition(9) -> 39 chars!
        short_cond = _TABLE_SHORT_COND.get(c.condition, c.condition)[:9]
        line_txt = (
            f"{c.label:<10s} {c.temp_c:2d} C {c.max_c:2d} C {c.min_c:2d} C "
            f"{c.wind_kmh:2d}k {short_cond:<9s}"
        )
        p402_rows[r] = format_coloured_text_row(row_col, line_txt[:39])
        x26_deg_triplets.extend(
            [
                x26_set_row(r, 0),
                x26_g2_char(14, 0x30),  # '°' before NOW C
                x26_g2_char(19, 0x30),  # '°' before MAX C
                x26_g2_char(24, 0x30),  # '°' before MIN C
            ]
        )
    p402_rows[17] = divider
    p402_rows[18] = format_coloured_text_row(
        Ctrl.ALPHA_YELLOW, "WND = 10m wind speed (km/h, Open-Meteo)"
    )
    p402_rows[19] = format_coloured_text_row(
        Ctrl.ALPHA_CYAN, "5-Day Outlook 403   Shipping Fcst 404"
    )
    p402_rows[20] = format_coloured_text_row(
        Ctrl.ALPHA_WHITE, "UK Rail, Roads & Ferries on page 430"
    )
    p402_rows[22] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "UK MAP 401   5-DAY 403   SHIPPING 404"
    )
    p402_rows[23] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "SOURCE: OPEN-METEO 11-STATION LIVE"
    )
    p402_rows[24] = format_fastext_ol24("UK Map", "5-Day", "Shipping", "Main Index")
    p402_l25 = [
        build_x28_level25_packet(
            clut2_3_rgb12=[0x013],
            default_screen_colour=16,
            default_row_colour=16,
            black_bg_substitution=True,
        ),
        *build_x26_packets(x26_deg_triplets),
    ]
    p402_tti = build_tti(
        PageSpec(
            page_number=0x402,
            description="UK Regional Weather Summary",
            source_path="P402.tti",
            subpages=[
                SubpageSpec(
                    rows=p402_rows,
                    fastext=FastextLinks(0x401, 0x403, 0x404, 0x100, 0x8FF, 0x100),
                    extra_packets=p402_l25,
                )
            ],
        )
    )

    # --- P403 5-Day UK City Outlook (2-subpage carousel: North & South!) ---
    p403_subs: list[SubpageSpec] = []
    groups = [
        ("SCOTLAND, N.IRE & NORTH", [by_key["inverness"], by_key["edinburgh"], by_key["belfast"]]),
        ("MIDLANDS, WALES & SOUTH", [by_key["manchester"], by_key["cardiff"], by_key["london"]]),
    ]
    for s_idx, (g_title, g_cities) in enumerate(groups, start=1):
        f_rows: dict[int, str] = {
            0: format_header_ol0(0x403),
            1: format_banner_row(
                Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, f"5-DAY UK OUTLOOK ({s_idx}/2)"
            ),
            2: format_coloured_text_row(Ctrl.ALPHA_CYAN, g_title),
            3: divider,
        }
        rr = 4
        for city in g_cities:
            f_rows[rr] = format_coloured_text_row(Ctrl.ALPHA_YELLOW, city.label.upper())
            rr += 1
            for df in city.five_day[:4]:
                f_rows[rr] = format_coloured_text_row(
                    Ctrl.ALPHA_WHITE,
                    f" {df.day_name:<4s} Max {df.max_c:2d}C  Min {df.min_c:2d}C  {df.condition[:11]:<11s}"[:39],
                )
                rr += 1
            if rr < 21:
                f_rows[rr] = " " * 40
                rr += 1
        f_rows[22] = format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "UK MAP 401   SUMMARY 402   SHIP 404"
        )
        f_rows[23] = format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "CEEFAX 5-DAY METEOROLOGICAL OUTLOOK"
        )
        f_rows[24] = format_fastext_ol24("UK Map", "Summary", "Shipping", "Main Index")
        p403_subs.append(
            SubpageSpec(
                rows=f_rows,
                fastext=FastextLinks(0x401, 0x402, 0x404, 0x100, 0x8FF, 0x100),
                cycle_seconds=16,
            )
        )
    p403_tti = build_tti(
        PageSpec(
            page_number=0x403,
            description="Five-Day UK Weather Outlook",
            source_path="P403.tti",
            subpages=p403_subs,
        )
    )

    # --- P400 Weather & Travel Main Index ---
    p400_rows: dict[int, str] = {
        0: format_header_ol0(0x400),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC CEEFAX   WEATHER & TRAVEL 400"
        ),
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}{esc(Ctrl.DOUBLE_HEIGHT)}WEATHER & TRAVEL INDEX"
        ),
        4: " " * 40,
        6: divider,
        7: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "UK WEATHER MAP (DAY & NIGHT) .. 401"),
        9: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "11-CITY UK TEMPS & WIND ....... 402"),
        11: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "5-DAY CITY FORECASTS .......... 403"),
        13: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "MET OFFICE SHIPPING FORECAST .. 404"),
        15: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "UK RAIL, ROADS & FERRIES ...... 430"),
        17: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "UK AIRPORT FLIGHT CHECK ....... 440"),
        19: divider,
        20: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Live Open-Meteo 11-station UK data"
        ),
        22: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "MAP 401  SHIPPING 404  FLIGHTS 440"
        ),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "CEEFAX WEATHER   MET OFFICE / LIVE"
        ),
        24: format_fastext_ol24("UK Map", "Summary", "5-Day", "Travel"),
    }
    p400_tti = build_tti(
        PageSpec(
            page_number=0x400,
            description="Weather and Travel Index",
            source_path="P400.tti",
            subpages=[
                SubpageSpec(
                    rows=p400_rows,
                    fastext=FastextLinks(0x401, 0x402, 0x403, 0x430, 0x8FF, 0x100),
                )
            ],
        )
    )

    return {
        "P400.tti": p400_tti,
        "P401.tti": p401_tti,
        "P402.tti": p402_tti,
        "P403.tti": p403_tti,
    }
