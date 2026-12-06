"""Open-Meteo UK regional weather fetcher -> P401 Mosaic Map & P402 Text Outlook."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import urllib.error
import urllib.request

from generator.tti_builder import (
    Ctrl,
    FastextLinks,
    PageSpec,
    SubpageSpec,
    build_tti,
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
class CityWeather:
    key: str
    label: str
    temp_c: int
    max_c: int
    min_c: int
    wind_kmh: int
    condition: str


FALLBACK_WEATHER: list[CityWeather] = [
    CityWeather("inverness", "Inverness", 5, 6, -1, 34, "Showers"),
    CityWeather("edinburgh", "Edinburgh", 7, 8, 1, 28, "Sunny ints"),
    CityWeather("belfast", "Belfast", 8, 9, 3, 31, "Showers"),
    CityWeather("manchester", "Manchester", 8, 9, 2, 22, "Mainly dry"),
    CityWeather("cardiff", "Cardiff", 10, 11, 4, 24, "Sunny ints"),
    CityWeather("london", "London", 9, 10, 3, 19, "Mainly dry"),
]


def fetch_uk_weather(*, offline: bool = False) -> list[CityWeather]:
    """Query Open-Meteo (zero API key, CORS-friendly) for all 6 UK map regions."""
    if offline:
        return list(FALLBACK_WEATHER)

    keys = list(UK_CITIES.keys())
    lats = ",".join(f"{UK_CITIES[k][1]:.4f}" for k in keys)
    lons = ",".join(f"{UK_CITIES[k][2]:.4f}" for k in keys)
    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lats}&longitude={lons}"
        "&current=temperature_2m,weather_code,wind_speed_10m"
        "&daily=temperature_2m_max,temperature_2m_min"
        "&timezone=Europe%2FLondon&forecast_days=1"
    )
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Ceefax100-Weather/1.0"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10.0) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
        if not isinstance(payload, list) or len(payload) != len(keys):
            return list(FALLBACK_WEATHER)

        results: list[CityWeather] = []
        for k, entry in zip(keys, payload):
            cur = entry.get("current", {})
            daily = entry.get("daily", {})
            t_now = round(float(cur.get("temperature_2m", 8.0)))
            w_code = int(cur.get("weather_code", 2))
            wind = round(float(cur.get("wind_speed_10m", 18.0)))
            t_max = round(float((daily.get("temperature_2m_max") or [t_now])[0]))
            t_min = round(float((daily.get("temperature_2m_min") or [t_now - 4])[0]))
            results.append(
                CityWeather(
                    key=k,
                    label=UK_CITIES[k][0],
                    temp_c=max(-9, min(99, t_now)),
                    max_c=max(-9, min(99, t_max)),
                    min_c=max(-9, min(99, t_min)),
                    wind_kmh=max(0, min(199, wind)),
                    condition=WMO_CONDITIONS.get(w_code, "Variable"),
                )
            )
        return results
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError):
        return list(FALLBACK_WEATHER)


def build_weather_pages(
    cities: list[CityWeather],
    p401_template_path: Path,
) -> dict[str, str]:
    """Build P400 (Weather Index), P401 (UK Map), and P402 (Regional Text Table)."""
    by_key = {c.key: c for c in cities}
    temps = {k: by_key[k].temp_c for k in UK_CITIES}
    raw_tpl = p401_template_path.read_text(encoding="ascii")
    p401_tti = inject_p401_temperatures(raw_tpl, temps)

    # Patch the 8-char condition labels on the left of P401 + summary row 21!
    label_rows = {
        3: by_key["inverness"].condition[:8],
        9: by_key["edinburgh"].condition[:8],
        12: by_key["belfast"].condition[:8],
        15: by_key["manchester"].condition[:8],
        18: by_key["cardiff"].condition[:8],
        20: by_key["london"].condition[:8],
    }
    avg_wind = sum(c.wind_kmh for c in cities) // max(1, len(cities))
    min_all = min(c.min_c for c in cities)
    max_all = max(c.max_c for c in cities)
    summary_line = f"UK range {min_all}C to {max_all}C; mean wind {avg_wind} km/h."

    patched_lines: list[str] = []
    for line in p401_tti.splitlines():
        if line.startswith("OL,"):
            _, r_str, payload = line.split(",", 2)
            r_num = int(r_str)
            if r_num in label_rows:
                cells = decode_tti_ol(payload, pad=True)
                lbl = label_rows[r_num].ljust(8)
                cells[0] = int(Ctrl.ALPHA_WHITE)
                for i, ch in enumerate(lbl[:8]):
                    cells[1 + i] = ord(ch)
                line = f"OL,{r_num},{encode_cells_to_ol(cells)}"
            elif r_num == 21:
                line = f"OL,21,{format_coloured_text_row(Ctrl.ALPHA_CYAN, summary_line[:38])}"
        patched_lines.append(line)
    p401_final = "\n".join(patched_lines) + "\n"
    parse_and_validate_tti(p401_final, source_name="P401.tti")

    # Build P402 Regional Weather Summary & Outlook
    divider = f"{esc(Ctrl.MOSAIC_CYAN)}{esc(Ctrl.SEPARATED_MOSAICS)}" + ("," * 38)
    p402_rows: dict[int, str] = {
        0: format_header_ol0(0x402),
        1: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "BBC WEATHER   UK REGIONAL SUMMARY"
        ),
        2: divider,
        3: pad_ol_payload(
            f"{esc(Ctrl.ALPHA_YELLOW)}CITY        NOW MAX MIN  CONDITIONS"
        ),
        4: divider,
    }
    r = 5
    for c in cities:
        line_txt = (
            f"{c.label:<11s} {c.temp_c:2d}C {c.max_c:2d}C {c.min_c:2d}C  {c.condition:<11s}"
        )
        p402_rows[r] = format_coloured_text_row(Ctrl.ALPHA_WHITE, line_txt[:39])
        r += 2

    p402_rows[18] = divider
    p402_rows[19] = format_coloured_text_row(
        Ctrl.ALPHA_CYAN, "OUTLOOK: Atlantic fronts cross north;"
    )
    p402_rows[20] = format_coloured_text_row(
        Ctrl.ALPHA_CYAN, "drier bright spells across southern UK."
    )
    p402_rows[22] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_YELLOW, "UK WEATHER MAP ON PAGE 401"
    )
    p402_rows[23] = format_banner_row(
        Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "SOURCE: OPEN-METEO LIVE TELEMETRY"
    )
    p402_rows[24] = format_fastext_ol24("UK Map", "News", "Football", "Main Index")

    p402_tti = build_tti(
        PageSpec(
            page_number=0x402,
            description="UK Regional Weather Summary",
            source_path="P402.tti",
            subpages=[
                SubpageSpec(
                    rows=p402_rows,
                    fastext=FastextLinks(0x401, 0x101, 0x302, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )

    # Also provide P400 Weather & Travel section index redirecting cleanly to 401/402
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
        8: format_coloured_text_row(Ctrl.ALPHA_WHITE, "UK WEATHER MAP (6 REGIONS) ..... 401"),
        10: format_coloured_text_row(Ctrl.ALPHA_WHITE, "UK REGIONAL TEMPS & OUTLOOK .... 402"),
        12: format_coloured_text_row(Ctrl.ALPHA_CYAN, "LIVE BROWSER REFRESH: CLICK LIVE AI"),
        13: format_coloured_text_row(Ctrl.ALPHA_CYAN, "ON BEZEL FOR ON-DEMAND OPEN-METEO."),
        16: divider,
        18: format_coloured_text_row(Ctrl.ALPHA_YELLOW, summary_line[:38]),
        23: format_banner_row(
            Ctrl.ALPHA_BLUE, Ctrl.ALPHA_WHITE, "CEEFAX WEATHER   MET OFFICE / LIVE"
        ),
        24: format_fastext_ol24("UK Map", "Outlook", "News", "Main Index"),
    }
    p400_tti = build_tti(
        PageSpec(
            page_number=0x400,
            description="Weather and Travel Index",
            source_path="P400.tti",
            subpages=[
                SubpageSpec(
                    rows=p400_rows,
                    fastext=FastextLinks(0x401, 0x402, 0x101, 0x100, 0x8FF, 0x100),
                )
            ],
        )
    )

    return {
        "P400.tti": p400_tti,
        "P401.tti": p401_final,
        "P402.tti": p402_tti,
    }
