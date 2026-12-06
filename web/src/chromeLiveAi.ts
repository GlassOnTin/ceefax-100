/**
 * Progressive-enhancement client-side live layer:
 * 1. Zero-key CORS live UK weather refresh directly from Open-Meteo -> WASM P401 compiler.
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

/** Fetch live Celsius temperatures across the 6 P401 UK cities from Open-Meteo (CORS, zero key). */
export async function fetchLiveUkWeatherJson(): Promise<string> {
  const cities = [
    { key: "inverness", lat: 57.4778, lon: -4.2247 },
    { key: "edinburgh", lat: 55.9533, lon: -3.1883 },
    { key: "belfast", lat: 54.5973, lon: -5.9301 },
    { key: "manchester", lat: 53.4808, lon: -2.2426 },
    { key: "cardiff", lat: 51.4816, lon: -3.1791 },
    { key: "london", lat: 51.5074, lon: -0.1278 },
  ] as const;

  const lats = cities.map((c) => c.lat).join(",");
  const lons = cities.map((c) => c.lon).join(",");
  const url =
    `https://api.open-meteo.com/v1/forecast?latitude=${lats}&longitude=${lons}` +
    `&current=temperature_2m,wind_speed_10m&timezone=Europe%2FLondon&forecast_days=1`;

  const resp = await fetch(url, { cache: "no-store" });
  if (!resp.ok) {
    throw new Error(`Open-Meteo HTTP ${resp.status}`);
  }
  const data = (await resp.json()) as Array<{
    current?: { temperature_2m?: number; wind_speed_10m?: number };
  }>;

  const temps: Record<string, number> = {};
  let totalWind = 0;
  let minT = 99;
  let maxT = -99;

  cities.forEach((city, idx) => {
    const cur = data[idx]?.current;
    const t = Math.round(cur?.temperature_2m ?? 8);
    const w = Math.round(cur?.wind_speed_10m ?? 18);
    temps[city.key] = t;
    totalWind += w;
    minT = Math.min(minT, t);
    maxT = Math.max(maxT, t);
  });

  const meanWind = Math.round(totalWind / cities.length);
  const nowStr = new Date().toLocaleTimeString("en-GB", {
    timeZone: "Europe/London",
    hour: "2-digit",
    minute: "2-digit",
  });

  return JSON.stringify({
    inverness: temps.inverness,
    edinburgh: temps.edinburgh,
    belfast: temps.belfast,
    manchester: temps.manchester,
    cardiff: temps.cardiff,
    london: temps.london,
    summary: `Live ${nowStr}: ${minT}C to ${maxT}C; wind ${meanWind} km/h.`,
  });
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
