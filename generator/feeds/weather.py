"""Open-Meteo UK weather -> 2-subpage colour-grouped P401 Map, P402 Summary, & P403 5-Day."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import urllib.error
import urllib.request

from generator.tti_builder import (
    P401_TEMP_SLOTS,
    Ctrl,
    FastextLinks,
    PageSpec,
    SubpageSpec,
    build_tti,
    build_x26_packets,
    build_x28_level25_packet,
    decode_tti_ol,
    encode_cells_to_ol,
    esc,
    format_banner_row,
    format_coloured_text_row,
    format_fastext_ol24,
    format_header_ol0,
    inject_p401_temperatures,
    pad_ol_payload,
    parse_and_validate_tti,
    x26_g2_char,
    x26_set_row,
)

UK_CITIES: dict[str, tuple[str, float, float]] = {
    "inverness": ("Inverness", 57.4778, -4.2247),
    "edinburgh": ("Edinburgh", 55.9533, -3.1883),
    "belfast": ("Belfast", 54.5973, -5.9301),
    "manchester": ("Manchester", 53.4808, -2.2426),
    "cardiff": ("Cardiff", 51.4816, -3.1791),
    "london": ("London", 51.5074, -0.1278),
}

WMO_CONDITIONS: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly dry",
    2: "Sunny ints",
    3: "Overcast",
    45: "Mist/fog",
    48: "Freezing fg",
    51: "Light driz",
    53: "Drizzle",
    55: "Thick driz",
    61: "Light rain",
    63: "Rain",
    65: "Heavy rain",
    71: "Light snow",
    73: "Snow",
    75: "Heavy snow",
    80: "Showers",
    81: "Heavy shwr",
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
    tonight_cond: str = "Clear ints"
    five_day: list[DayForecast] = field(default_factory=list)


FALLBACK_FIVE_DAY: list[DayForecast] = [
    DayForecast("MON", 8, 2, "Sunny ints"),
    DayForecast("TUE", 7, 1, "Showers"),
    DayForecast("WED", 6, 0, "Mainly dry"),
    DayForecast("THU", 9, 4, "Rain"),
    DayForecast("FRI", 10, 5, "Showers"),
]

FALLBACK_WEATHER: list[CityWeather] = [
    CityWeather("inverness", "Inverness", 5, 6, -1, 34, "Showers", "Frost/shwr", list(FALLBACK_FIVE_DAY)),
    CityWeather("edinburgh", "Edinburgh", 7, 8, 1, 28, "Sunny ints", "Clear/cold", list(FALLBACK_FIVE_DAY)),
    CityWeather("belfast", "Belfast", 8, 9, 3, 31, "Showers", "Breezy", list(FALLBACK_FIVE_DAY)),
    CityWeather("manchester", "Manchester", 8, 9, 2, 22, "Mainly dry", "Patchy fog", list(FALLBACK_FIVE_DAY)),
    CityWeather("cardiff", "Cardiff", 10, 11, 4, 24, "Sunny ints", "Mostly dry", list(FALLBACK_FIVE_DAY)),
    CityWeather("london", "London", 9, 10, 3, 19, "Mainly dry", "Chilly", list(FALLBACK_FIVE_DAY)),
]


def fetch_uk_weather(*, offline: bool = False) -> list[CityWeather]:
    """Query Open-Meteo for current + 5-day forecast across all 6 UK map regions."""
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
    req = urllib.request.Request(url, headers={"User-Agent": "Ceefax100-Weather/1.1"})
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
            tonight_c = "Frost risk" if t_min0 <= 1 else WMO_CONDITIONS.get(w_code, "Variable")
            results.append(
                CityWeather(
                    key=k,
                    label=UK_CITIES[k][0],
                    temp_c=max(-9, min(99, t_now)),
                    max_c=max(-9, min(99, round(float(maxs[0])))),
                    min_c=t_min0,
                    wind_kmh=max(0, min(199, wind)),
                    condition=WMO_CONDITIONS.get(w_code, "Variable"),
                    tonight_cond=tonight_c,
                    five_day=five or list(FALLBACK_FIVE_DAY),
                )
            )
        return results
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
        return list(FALLBACK_WEATHER)


# Palette of (Mosaic Colour, Matching Alpha Text Colour) used for NMS-style
# weather condition grouping on the separated-mosaic UK map:
_WEATHER_GROUP_PALETTE: list[tuple[Ctrl, Ctrl]] = [
    (Ctrl.MOSAIC_CYAN, Ctrl.ALPHA_CYAN),
    (Ctrl.MOSAIC_YELLOW, Ctrl.ALPHA_YELLOW),
    (Ctrl.MOSAIC_GREEN, Ctrl.ALPHA_GREEN),
    (Ctrl.MOSAIC_MAGENTA, Ctrl.ALPHA_MAGENTA),
    (Ctrl.MOSAIC_WHITE, Ctrl.ALPHA_WHITE),
]

# Map row -> primary UK city region controlling that latitude band's colour
_ROW_REGION: dict[int, str] = {
    2: "inverness",
    3: "inverness",
    4: "inverness",
    5: "inverness",
    6: "inverness",
    7: "edinburgh",
    8: "edinburgh",
    9: "edinburgh",
    10: "edinburgh",
    11: "belfast",
    12: "belfast",
    13: "manchester",
    14: "manchester",
    15: "manchester",
    16: "manchester",
    17: "cardiff",
    18: "cardiff",
    19: "london",
    20: "london",
}


def _build_coloured_map_subpage(
    base_p401_tti: str,
    by_key: dict[str, CityWeather],
    *,
    night_mode: bool,
    sub_idx: int,
) -> SubpageSpec:
    temps = {
        k: (by_key[k].min_c if night_mode else by_key[k].temp_c)
        for k in UK_CITIES
    }
    injected = inject_p401_temperatures(base_p401_tti, temps)
    parsed = parse_and_validate_tti(injected, source_name="P401_base")
    src_rows = parsed.subpages[0].rows

    # Group cities sharing identical weather description -> shared Mosaic/Alpha colour!
    cond_to_colour: dict[str, tuple[Ctrl, Ctrl]] = {}
    region_colours: dict[str, tuple[Ctrl, Ctrl]] = {}
    for k in UK_CITIES:
        cond = by_key[k].tonight_cond if night_mode else by_key[k].condition
        if cond not in cond_to_colour:
            palette_idx = len(cond_to_colour) % len(_WEATHER_GROUP_PALETTE)
            cond_to_colour[cond] = _WEATHER_GROUP_PALETTE[palette_idx]
        region_colours[k] = cond_to_colour[cond]

    label_rows = {
        3: ("inverness", (by_key["inverness"].tonight_cond if night_mode else by_key["inverness"].condition)[:8]),
        9: ("edinburgh", (by_key["edinburgh"].tonight_cond if night_mode else by_key["edinburgh"].condition)[:8]),
        12: ("belfast", (by_key["belfast"].tonight_cond if night_mode else by_key["belfast"].condition)[:8]),
        15: ("manchester", (by_key["manchester"].tonight_cond if night_mode else by_key["manchester"].condition)[:8]),
        18: ("cardiff", (by_key["cardiff"].tonight_cond if night_mode else by_key["cardiff"].condition)[:8]),
        20: ("london", (by_key["london"].tonight_cond if night_mode else by_key["london"].condition)[:8]),
    }

    slot_row_lookup = {r: (reg, c) for reg, (r, c) in P401_TEMP_SLOTS.items()}
    out_rows: dict[int, str] = {}

    for r_num, orig_cells in src_rows.items():
        cells = list(orig_cells)
        if r_num == 1:
            banner_txt = (
                "BBC WEATHER   TONIGHT MIN C   2/2"
                if night_mode
                else "BBC WEATHER   UK LIVE TEMP C  1/2"
            )
            out_rows[1] = format_banner_row(Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, banner_txt)
            continue

        if 2 <= r_num <= 20:
            reg = _ROW_REGION[r_num]
            mos_col, _ = region_colours[reg]
            cells[9] = int(mos_col)
            if r_num in slot_row_lookup:
                s_reg, s_col = slot_row_lookup[r_num]
                s_mos, _ = region_colours[s_reg]
                cells[s_col + 2] = int(s_mos)

            if r_num in label_rows:
                l_reg, lbl = label_rows[r_num]
                _, alpha_col = region_colours[l_reg]
                cells[0] = int(alpha_col)
                padded_lbl = lbl.ljust(8)
                for idx_c, ch in enumerate(padded_lbl[:8]):
                    cells[1 + idx_c] = ord(ch)

            if r_num == 2:
                mode_tag = "NIGHT" if night_mode else "LIVE "
                cells[33] = int(Ctrl.ALPHA_YELLOW)
                for k_i, ch in enumerate(mode_tag):
                    cells[34 + k_i] = ord(ch)
            elif r_num == 3:
                unit_tag = "MIN C" if night_mode else "NOW C"
                cells[33] = int(Ctrl.ALPHA_WHITE)
                for k_i, ch in enumerate(unit_tag):
                    cells[34 + k_i] = ord(ch)

        out_rows[r_num] = encode_cells_to_ol(cells)

    avg_wind = sum(c.wind_kmh for c in by_key.values()) // max(1, len(by_key))
    lo = min(temps.values())
    hi = max(temps.values())
    period_word = "Overnight min" if night_mode else "Current UK"
    out_rows[21] = format_coloured_text_row(
        Ctrl.ALPHA_CYAN, f"{period_word} {lo}C to {hi}C; wind {avg_wind} km/h."[:38]
    )
    out_rows[22] = format_coloured_text_row(
        Ctrl.ALPHA_WHITE, f"Summary 402   5-Day Outlook 403    {sub_idx}/2"
    )
    out_rows[23] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "MET OFFICE / OPEN-METEO   TRAVEL 430"
    )
    out_rows[24] = format_fastext_ol24("Summary", "5-Day", "Travel", "Main Index")

    # Level 2.5 X/28/0: CLUT 16 = deep Atlantic sea-navy 0x013 (17=night 0x002),
    # with Black Background Colour Substitution so Level 2.5 renders Britain in
    # Atlantic navy while Level 1 SAA5050 stays pure black!
    sea_rgb = 0x002 if night_mode else 0x013
    x28_sea = build_x28_level25_packet(
        clut2_3_rgb12=[sea_rgb],
        default_screen_colour=16,
        default_row_colour=16,
        black_bg_substitution=True,
    )

    return SubpageSpec(
        rows=out_rows,
        fastext=FastextLinks(0x402, 0x403, 0x430, 0x100, 0x8FF, 0x100),
        cycle_seconds=15,
        extra_packets=[x28_sea],
    )


def build_weather_pages(
    cities: list[CityWeather],
    p401_template_path: Path,
) -> dict[str, str]:
    """Build P400 (Index), P401 (2-subpage colour-grouped Map), P402 (Summary), P403 (5-Day)."""
    by_key = {c.key: c for c in cities}
    raw_tpl = p401_template_path.read_text(encoding="ascii")

    p401_tti = build_tti(
        PageSpec(
            page_number=0x401,
            description="UK Weather Map (Day & Night)",
            source_path="P401.tti",
            subpages=[
                _build_coloured_map_subpage(raw_tpl, by_key, night_mode=False, sub_idx=1),
                _build_coloured_map_subpage(raw_tpl, by_key, night_mode=True, sub_idx=2),
            ],
        )
    )

    divider = f"{esc(Ctrl.MOSAIC_CYAN)}{esc(Ctrl.SEPARATED_MOSAICS)}" + ("," * 38)

    # --- P402 UK Regional Weather Summary ---
    p402_rows: dict[int, str] = {
        0: format_header_ol0(0x402),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC WEATHER   UK REGIONAL SUMMARY"
        ),
        2: divider,
        3: pad_ol_payload(f"{esc(Ctrl.ALPHA_YELLOW)}CITY        NOW MAX MIN  CONDITIONS"),
        4: divider,
    }
    r = 5
    x26_deg_triplets: list[int] = []
    for c in cities:
        # Columns: 0=White, 1..11=label, 12=' ', 13..14=temp, 15=' ', 16='C' ...
        # Let's place ' ' before 'C' and overlay G2 0x30 ('°') on Level 2.5!
        line_txt = f"{c.label:<11s} {c.temp_c:2d} C {c.max_c:2d} C {c.min_c:2d} C {c.condition:<10s}"
        p402_rows[r] = format_coloured_text_row(Ctrl.ALPHA_WHITE, line_txt[:39])
        x26_deg_triplets.extend(
            [
                x26_set_row(r, 0),
                x26_g2_char(15, 0x30),  # '°' before first C
                x26_g2_char(20, 0x30),  # '°' before second C
                x26_g2_char(25, 0x30),  # '°' before third C
            ]
        )
        r += 2
    p402_rows[18] = divider
    p402_rows[19] = format_coloured_text_row(
        Ctrl.ALPHA_CYAN, "5-DAY CITY OUTLOOK ON PAGE 403"
    )
    p402_rows[20] = format_coloured_text_row(
        Ctrl.ALPHA_WHITE, "UK RAIL, ROADS & FERRIES ON PAGE 430"
    )
    p402_rows[22] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "UK MAP 401   5-DAY 403   TRAVEL 430"
    )
    p402_rows[23] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "SOURCE: OPEN-METEO LIVE TELEMETRY"
    )
    p402_rows[24] = format_fastext_ol24("UK Map", "5-Day", "Travel", "Main Index")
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
                    fastext=FastextLinks(0x401, 0x403, 0x430, 0x100, 0x8FF, 0x100),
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
                    f" {df.day_name:<4s} Max {df.max_c:2d}C  Min {df.min_c:2d}C  {df.condition:<11s}"[:39],
                )
                rr += 1
            if rr < 21:
                f_rows[rr] = " " * 40
                rr += 1
        f_rows[22] = format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "UK MAP 401   SUMMARY 402   TRAVEL 430"
        )
        f_rows[23] = format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "CEEFAX 5-DAY METEOROLOGICAL OUTLOOK"
        )
        f_rows[24] = format_fastext_ol24("UK Map", "Summary", "Travel", "Main Index")
        p403_subs.append(
            SubpageSpec(
                rows=f_rows,
                fastext=FastextLinks(0x401, 0x402, 0x430, 0x100, 0x8FF, 0x100),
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
        9: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "UK REGIONAL TEMPS TABLE ....... 402"),
        11: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "5-DAY CITY FORECASTS .......... 403"),
        13: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "MET OFFICE SHIPPING FORECAST .. 404"),
        15: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "UK RAIL, ROADS & FERRIES ...... 430"),
        17: format_coloured_text_row(Ctrl.ALPHA_YELLOW, "UK AIRPORT FLIGHT CHECK ....... 440"),
        19: divider,
        20: format_coloured_text_row(
            Ctrl.ALPHA_CYAN, "Live Open-Meteo UK temps + Met Office"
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
