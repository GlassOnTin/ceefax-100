/**
 * Progressive-enhancement client-side live layer:
 * 1. Zero-key CORS live UK weather (Open-Meteo) & live UK football scoreboard (ESPN)
 *    refreshed automatically on startup and compiled into `.tti` via Rust/WASM.
 * 2. Feature-detected Chrome Built-in AI (`LanguageModel` / Gemini Nano) with strict
 *    JSON Schema `responseConstraint` -> WASM `.tti` compiler (zero cloud API keys).
 */

export type AiAvailability = "available" | "downloadable" | "downloading" | "unavailable";

interface LanguageModelSession {
  prompt(
    input: string,
    options?: { responseConstraint?: Record<string, unknown> },
  ): Promise<string>;
  destroy?(): void;
}

interface LanguageModelStatic {
  availability(): Promise<string>;
  create(options?: {
    systemPrompt?: string;
    monitor?: (m: EventTarget) => void;
  }): Promise<LanguageModelSession>;
}

function getLanguageModelApi(): LanguageModelStatic | null {
  const g = globalThis as unknown as {
    LanguageModel?: LanguageModelStatic;
    ai?: { languageModel?: LanguageModelStatic };
  };
  if (g.LanguageModel && typeof g.LanguageModel.availability === "function") {
    return g.LanguageModel;
  }
  if (g.ai?.languageModel && typeof g.ai.languageModel.availability === "function") {
    return g.ai.languageModel;
  }
  return null;
}

export async function detectChromeLocalAi(): Promise<AiAvailability> {
  const api = getLanguageModelApi();
  if (!api) {
    return "unavailable";
  }
  try {
    const status = await api.availability();
    if (status === "available" || status === "readily") {
      return "available";
    }
    if (status === "downloadable" || status === "after-download") {
      return "downloadable";
    }
    if (status === "downloading") {
      return "downloading";
    }
    return "unavailable";
  } catch {
    return "unavailable";
  }
}

/** Fetch live current + overnight min Celsius across all 11 P401 UK cities from Open-Meteo. */
export async function fetchLiveUkWeatherJson(): Promise<string> {
  const cities = [
    { key: "inverness", lat: 57.4778, lon: -4.2247 },
    { key: "aberdeen", lat: 57.1497, lon: -2.0943 },
    { key: "edinburgh", lat: 55.9533, lon: -3.1883 },
    { key: "belfast", lat: 54.5973, lon: -5.9301 },
    { key: "newcastle", lat: 54.9783, lon: -1.6178 },
    { key: "manchester", lat: 53.4808, lon: -2.2426 },
    { key: "stafford", lat: 52.8066, lon: -2.1169 },
    { key: "cambridge", lat: 52.2053, lon: 0.1218 },
    { key: "cardiff", lat: 51.4816, lon: -3.1791 },
    { key: "london", lat: 51.5074, lon: -0.1278 },
    { key: "exeter", lat: 50.7184, lon: -3.5339 },
  ] as const;

  const lats = cities.map((c) => c.lat).join(",");
  const lons = cities.map((c) => c.lon).join(",");
  const url =
    `https://api.open-meteo.com/v1/forecast?latitude=${lats}&longitude=${lons}` +
    `&current=temperature_2m,wind_speed_10m&daily=temperature_2m_min` +
    `&timezone=Europe%2FLondon&forecast_days=1`;

  const resp = await fetch(url, { cache: "no-store" });
  if (!resp.ok) {
    throw new Error(`Open-Meteo HTTP ${resp.status}`);
  }
  const data = (await resp.json()) as Array<{
    current?: { temperature_2m?: number; wind_speed_10m?: number };
    daily?: { temperature_2m_min?: number[] };
  }>;

  const temps: Record<string, number> = {};
  const mins: Record<string, number> = {};
  let totalWind = 0;

  cities.forEach((city, idx) => {
    const cur = data[idx]?.current;
    const t = Math.round(cur?.temperature_2m ?? 8);
    const tMin = Math.round(data[idx]?.daily?.temperature_2m_min?.[0] ?? t - 3);
    const w = Math.round(cur?.wind_speed_10m ?? 18);
    temps[city.key] = t;
    mins[city.key] = tMin;
    totalWind += w;
  });

  const meanWind = Math.round(totalWind / cities.length);
  const nowStr = new Date().toLocaleTimeString("en-GB", {
    timeZone: "Europe/London",
    hour: "2-digit",
    minute: "2-digit",
  });

  return JSON.stringify({
    inverness: temps.inverness,
    aberdeen: temps.aberdeen,
    edinburgh: temps.edinburgh,
    belfast: temps.belfast,
    newcastle: temps.newcastle,
    manchester: temps.manchester,
    stafford: temps.stafford,
    cambridge: temps.cambridge,
    cardiff: temps.cardiff,
    london: temps.london,
    exeter: temps.exeter,
    min_inverness: mins.inverness,
    min_aberdeen: mins.aberdeen,
    min_edinburgh: mins.edinburgh,
    min_belfast: mins.belfast,
    min_newcastle: mins.newcastle,
    min_manchester: mins.manchester,
    min_stafford: mins.stafford,
    min_cambridge: mins.cambridge,
    min_cardiff: mins.cardiff,
    min_london: mins.london,
    min_exeter: mins.exeter,
    wind_kmh: meanWind,
    summary: `BBC WEATHER  LIVE ${nowStr}  TEMP C  1/2`,
  });
}

/** Fetch live Premier League & Championship match scores directly via CORS from ESPN. */
export async function fetchLiveEspnScoresJson(): Promise<string | null> {
  const endpoints = [
    {
      comp: "PREMIER LEAGUE",
      url: "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.1/scoreboard",
    },
    {
      comp: "CHAMPIONSHIP",
      url: "https://site.api.espn.com/apis/site/v2/sports/soccer/eng.2/scoreboard",
    },
  ];

  const items: Array<{
    competition: string;
    home: string;
    away: string;
    score: string;
    status: string;
    scorers: string;
  }> = [];

  for (const ep of endpoints) {
    try {
      const resp = await fetch(ep.url, { cache: "no-store" });
      if (!resp.ok) {
        continue;
      }
      const data = (await resp.json()) as {
        events?: Array<{
          competitions?: Array<{
            status?: { type?: { state?: string; shortDetail?: string } };
            competitors?: Array<{
              homeAway?: string;
              score?: string;
              team?: { id?: string; shortDisplayName?: string };
            }>;
            details?: Array<{
              scoreValue?: number;
              team?: { id?: string };
              clock?: { displayValue?: string };
              athletesInvolved?: Array<{ shortName?: string }>;
            }>;
          }>;
        }>;
      };

      for (const ev of data.events || []) {
        const c = ev.competitions?.[0];
        if (!c) continue;
        const home = c.competitors?.find((x) => x.homeAway === "home");
        const away = c.competitors?.find((x) => x.homeAway === "away");
        if (!home || !away) continue;

        const st = c.status?.type;
        const state = st?.state || "pre";
        const detail = st?.shortDetail || "";
        const score =
          state === "pre" ? " v " : `${home.score ?? "0"}-${away.score ?? "0"}`;
        const status =
          state === "post"
            ? "FT"
            : state === "pre"
              ? (detail.split(" - ").pop() || "FIX").slice(0, 4)
              : detail.slice(0, 4);

        const homeId = home.team?.id;
        const hG: string[] = [];
        const aG: string[] = [];
        for (const d of c.details || []) {
          if ((d.scoreValue ?? 0) < 1) continue;
          const min = (d.clock?.displayValue || "").replace("'", "");
          const rawName = d.athletesInvolved?.[0]?.shortName || "";
          const surname = rawName.split(".").pop()?.trim().slice(0, 10) || "";
          const lbl = `${surname} ${min}`.trim();
          if (d.team?.id === homeId) hG.push(lbl);
          else aG.push(lbl);
        }
        const scorers =
          hG.length || aG.length
            ? `${hG.slice(0, 2).join(",").padEnd(19).slice(0, 19)} ${aG.slice(0, 2).join(",").slice(0, 18)}`.trimEnd()
            : "";

        items.push({
          competition: ep.comp,
          home: (home.team?.shortDisplayName || "Home").slice(0, 14),
          away: (away.team?.shortDisplayName || "Away").slice(0, 13),
          score,
          status,
          scorers,
        });
        if (items.length >= 15) break;
      }
    } catch {
      // Ignore transient network errors
    }
    if (items.length >= 15) break;
  }

  return items.length > 0 ? JSON.stringify(items) : null;
}

/** Fetch live GBP reference exchange rates via CORS from Frankfurter (ECB). */
export async function fetchLiveGbpFxJson(): Promise<string | null> {
  const url =
    "https://api.frankfurter.dev/v1/latest?base=GBP&symbols=USD,EUR,JPY,CHF,AUD,CAD";
  const resp = await fetch(url, { cache: "no-store" });
  if (!resp.ok) return null;
  const data = (await resp.json()) as {
    date?: string;
    rates?: Record<string, number>;
  };
  if (!data.rates?.USD || !data.rates?.EUR) return null;
  return JSON.stringify({
    date: data.date || "LIVE ECB",
    usd: data.rates.USD,
    eur: data.rates.EUR,
    jpy: data.rates.JPY ?? 191.0,
    chf: data.rates.CHF ?? 1.12,
    aud: data.rates.AUD ?? 1.97,
    cad: data.rates.CAD ?? 1.84,
  });
}

/**
 * Fetch live BBC UK News RSS headlines in-browser via CORS (`api.rss2json.com`)
 * so lead news stories (`P104`..`P107`) stay fresh even between 15-min Actions runs.
 */
export async function fetchLiveBbcNewsPayloads(): Promise<
  Array<{ pageHex: string; json: string }>
> {
  const url =
    "https://api.rss2json.com/v1/api.json?rss_url=https%3A%2F%2Ffeeds.bbci.co.uk%2Fnews%2Fuk%2Frss.xml";
  const resp = await fetch(url, { cache: "no-store" });
  if (!resp.ok) return [];
  const data = (await resp.json()) as {
    status?: string;
    items?: Array<{ title?: string; description?: string }>;
  };
  if (data.status !== "ok" || !Array.isArray(data.items)) return [];

  const out: Array<{ pageHex: string; json: string }> = [];
  const valid = data.items
    .filter((it) => it.title && it.description && !it.title.toUpperCase().startsWith("WATCH:"))
    .slice(0, 4);

  valid.forEach((item, idx) => {
    const pDec = 104 + idx;
    const pHexNum = parseInt(String(pDec), 16);
    const nextHexNum = parseInt(String(104 + ((idx + 1) % 11)), 16);
    const rawDesc = (item.description || "").replace(/<[^>]+>/g, " ").trim();
    out.push({
      pageHex: String(pDec),
      json: JSON.stringify({
        page_number: pHexNum,
        category: "BBC LIVE WIRE",
        headline: (item.title || "UK NEWS").slice(0, 35),
        paragraphs: [
          rawDesc.slice(0, 140),
          "Updated live in your browser from the BBC UK News RSS feed.",
        ],
        fastext: [nextHexNum, 0x101, 0x103, 0x100],
      }),
    });
  });

  return out;
}

const NEWS_JSON_SCHEMA: Record<string, unknown> = {
  type: "object",
  additionalProperties: false,
  required: ["category", "headline", "paragraphs"],
  properties: {
    category: { type: "string", maxLength: 16 },
    headline: { type: "string", maxLength: 35 },
    paragraphs: {
      type: "array",
      minItems: 2,
      maxItems: 3,
      items: { type: "string", maxLength: 110 },
    },
  },
};

const HOROSCOPE_JSON_SCHEMA: Record<string, unknown> = {
  type: "object",
  additionalProperties: false,
  required: ["signs"],
  properties: {
    signs: {
      type: "array",
      minItems: 12,
      maxItems: 12,
      items: {
        type: "object",
        additionalProperties: false,
        required: ["sign", "prediction"],
        properties: {
          sign: { type: "string", maxLength: 12 },
          prediction: { type: "string", maxLength: 185 },
        },
      },
    },
  },
};

async function createNanoSession(
  onProgress?: (pct: number) => void,
): Promise<LanguageModelSession> {
  const api = getLanguageModelApi();
  if (!api) {
    throw new Error("Chrome Built-in AI LanguageModel API is unavailable");
  }
  return api.create({
    systemPrompt:
      "You are a 1980s BBC Ceefax sub-editor. Write concise, dry British wire-service copy. " +
      "Plain ASCII only, zero emojis, zero Markdown.",
    monitor(m: EventTarget) {
      m.addEventListener("downloadprogress", (ev: Event) => {
        const loaded = (ev as unknown as { loaded?: number }).loaded;
        if (typeof loaded === "number" && onProgress) {
          onProgress(Math.round(loaded * 100));
        }
      });
    },
  });
}

export async function composeLocalAiNewsJson(
  rawNote: string,
  pageNumber = 0x109,
  onProgress?: (pct: number) => void,
): Promise<string> {
  const session = await createNanoSession(onProgress);
  try {
    const out = await session.prompt(
      `Sub-edit this note into a BBC Ceefax story (ALL-CAPS headline <=35 chars, 2-3 short paragraphs): ${rawNote}`,
      { responseConstraint: NEWS_JSON_SCHEMA },
    );
    const parsed = JSON.parse(out) as {
      category: string;
      headline: string;
      paragraphs: string[];
    };
    return JSON.stringify({
      page_number: pageNumber,
      category: parsed.category || "LIVE AI",
      headline: parsed.headline,
      paragraphs: parsed.paragraphs,
      fastext: [0x101, 0x302, 0x401, 0x100],
    });
  } finally {
    session.destroy?.();
  }
}

const ZODIAC_META: ReadonlyArray<{ sign: string; dates: string; lucky: number }> = [
  { sign: "ARIES", dates: "Mar 21 - Apr 20", lucky: 0x101 },
  { sign: "TAURUS", dates: "Apr 21 - May 21", lucky: 0x401 },
  { sign: "GEMINI", dates: "May 22 - Jun 21", lucky: 0x888 },
  { sign: "CANCER", dates: "Jun 22 - Jul 23", lucky: 0x302 },
  { sign: "LEO", dates: "Jul 24 - Aug 23", lucky: 0x316 },
  { sign: "VIRGO", dates: "Aug 24 - Sep 23", lucky: 0x102 },
  { sign: "LIBRA", dates: "Sep 24 - Oct 23", lucky: 0x402 },
  { sign: "SCORPIO", dates: "Oct 24 - Nov 22", lucky: 0x339 },
  { sign: "SAGITTARIUS", dates: "Nov 23 - Dec 21", lucky: 0x324 },
  { sign: "CAPRICORN", dates: "Dec 22 - Jan 20", lucky: 0x105 },
  { sign: "AQUARIUS", dates: "Jan 21 - Feb 19", lucky: 0x888 },
  { sign: "PISCES", dates: "Feb 20 - Mar 20", lucky: 0x100 },
];

export async function composeLocalAiHoroscopesJson(
  onProgress?: (pct: number) => void,
): Promise<string> {
  const session = await createNanoSession(onProgress);
  try {
    const out = await session.prompt(
      "Write 12 brief daily horoscopes (ARIES to PISCES), 2 dry sentences each, for BBC Ceefax Page 550.",
      { responseConstraint: HOROSCOPE_JSON_SCHEMA },
    );
    const parsed = JSON.parse(out) as {
      signs: Array<{ sign: string; prediction: string }>;
    };
    const dateLabel = new Date()
      .toLocaleDateString("en-GB", {
        timeZone: "Europe/London",
        weekday: "short",
        day: "2-digit",
        month: "short",
      })
      .toUpperCase();

    const merged = ZODIAC_META.map((meta, idx) => ({
      sign: meta.sign,
      dates: meta.dates,
      prediction:
        parsed.signs[idx]?.prediction ||
        "Steady progress rewards careful planning today.",
      lucky_page: meta.lucky,
    }));

    return JSON.stringify({
      date_label: dateLabel,
      signs: merged,
    });
  } finally {
    session.destroy?.();
  }
}
