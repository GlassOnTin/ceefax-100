/**
 * Live Wire: rebuilds the BBC News magazine in the browser from the BBC's current
 * RSS feeds, so headlines and story pages do not wait for the next Actions run.
 *
 * The BBC's feeds and article pages do not allow browser access, so headlines come
 * through an RSS relay and article text through a web relay, both with a local
 * cache. A story the broadcast already carries keeps its broadcast text, wherever
 * in the magazine it sits. A story that is new is fetched through a relay and
 * printed in full when the relay delivers it, or from the RSS summary otherwise.
 * Every page is patched on top of the broadcast page, so masthead, footers and
 * Fastext links stay as the generator wrote them.
 *
 * The layout rules mirror `generator/feeds/news.py`; `scripts/live-wire-test.ts`
 * checks the row builders against rows produced by the Python generator.
 */

export const COLS = 40;
export const STORY_FIRST_ROW = 4;
export const STORY_LAST_ROW = 21;
export const STORY_HEADLINE_MAX = 117;

export const Colour = {
  RED: 0x01,
  GREEN: 0x02,
  YELLOW: 0x03,
  BLUE: 0x04,
  MAGENTA: 0x05,
  CYAN: 0x06,
  WHITE: 0x07,
} as const;

const DOUBLE_HEIGHT = 0x0d;
const START_BOX = 0x0b;
const END_BOX = 0x0a;

const FEED_CACHE_MS = 10 * 60 * 1000;
const ARTICLE_CACHE_MS = 6 * 60 * 60 * 1000;
const RSS_RELAY = "https://api.rss2json.com/v1/api.json?rss_url=";
const CACHE_PREFIX = "ceefax.live-wire.v1.";

export const BBC_FEEDS = {
  uk: ["https://feeds.bbci.co.uk/news/uk/rss.xml", "https://feeds.bbci.co.uk/news/rss.xml"],
  world: ["https://feeds.bbci.co.uk/news/world/rss.xml"],
  politics: ["https://feeds.bbci.co.uk/news/politics/rss.xml"],
} as const;

export const BBC_SECTION_FEEDS = {
  football: ["https://feeds.bbci.co.uk/sport/football/rss.xml"],
  sport: ["https://feeds.bbci.co.uk/sport/rss.xml"],
  cricket: ["https://feeds.bbci.co.uk/sport/cricket/rss.xml"],
  f1: ["https://feeds.bbci.co.uk/sport/formula1/rss.xml"],
  rugby: ["https://feeds.bbci.co.uk/sport/rugby-union/rss.xml"],
  ent: ["https://feeds.bbci.co.uk/news/entertainment_and_arts/rss.xml"],
} as const;

export interface RowPatch {
  row: number;
  cells: number[];
}

export interface FeedItem {
  title: string;
  description: string;
  link: string;
}

export interface Relay {
  /** Builds the request URL that fetches `target`. */
  url: (target: string) => string;
  timeoutMs: number;
  headers?: Record<string, string>;
}

/** Public web relays, tried in order: a reader service first, then a pass-through proxy. */
export const DEFAULT_RELAYS: readonly Relay[] = [
  {
    url: (target: string) => `https://r.jina.ai/${target}`,
    timeoutMs: 12000,
    headers: { Accept: "text/plain" },
  },
  {
    url: (target: string) => `https://api.allorigins.win/get?url=${encodeURIComponent(target)}`,
    timeoutMs: 8000,
  },
];

/** A relay prefix of the user's own: the target address is appended URL-encoded. */
export function customRelay(prefix: string): Relay | undefined {
  const clean = prefix.trim();
  return clean
    ? { url: (target: string) => `${clean}${encodeURIComponent(target)}`, timeoutMs: 12000 }
    : undefined;
}

export interface LiveWireHost {
  /** Broadcast (or already patched) `.tti` text of a page, if the carousel holds it. */
  getPage(pageCode: string): string | undefined;
  /** Store a rebuilt page. */
  putPage(pageCode: string, tti: string): void;
  /** Replace rows of one subpage of a page; returns the rebuilt `.tti` text. */
  patchRows(tti: string, subpageIndex: number, patches: readonly RowPatch[]): string;
  fetch?: typeof fetch;
  storage?: Storage | null;
  now?: () => number;
}

export interface LiveWireOptions {
  /** Fetch article text through web relays. Off keeps the RSS relay for headlines only. */
  allowRelays: boolean;
  relays?: readonly Relay[];
  /** Also refresh Sport (300-310, 340, 360, 370) and Entertainment (500-503, 526). */
  includeSections?: boolean;
}

export interface LiveWireReport {
  feedItems: number;
  keptFromBroadcast: number;
  refetchedInFull: number;
  refetchedAsSummary: number;
  updatedPages: string[];
  errors: string[];
}

// ---------------------------------------------------------------------------
// Text
// ---------------------------------------------------------------------------

const ENTITIES: Record<string, string> = {
  amp: "&",
  quot: '"',
  apos: "'",
  lt: "<",
  gt: ">",
  nbsp: " ",
};

const UK_G0: Record<string, string> = {
  "£": "#",
  "½": "\\",
  "¼": "{",
  "¾": "}",
  "÷": "~",
  "←": "[",
  "→": "]",
  "↑": "^",
  "—": "-",
  "–": "-",
  "‘": "'",
  "’": "'",
  "“": '"',
  "”": '"',
  "…": "...",
};

export function decodeEntities(text: string): string {
  return text
    .replace(/&#x([0-9a-f]+);/gi, (_, hex: string) => String.fromCodePoint(parseInt(hex, 16)))
    .replace(/&#(\d+);/g, (_, dec: string) => String.fromCodePoint(parseInt(dec, 10)))
    .replace(/&([a-z]+);/gi, (match: string, name: string) => ENTITIES[name.toLowerCase()] ?? match);
}

export function stripTags(html: string): string {
  return decodeEntities(
    html
      .replace(/<br\s*\/?>/gi, " ")
      .replace(/<\/(?:p|div|li|h[1-6])>/gi, " ")
      .replace(/<[^>]+>/g, ""),
  );
}

/** Transliterate to the 7-bit printable characters a teletext row can carry. */
export function toTeletextAscii(text: string): string {
  let out = "";
  for (const ch of text.normalize("NFKD")) {
    const mapped = UK_G0[ch];
    if (mapped !== undefined) {
      out += mapped;
    } else if (ch >= " " && ch <= "~") {
      out += ch;
    }
    // combining accents and every other non-teletext character are dropped
  }
  return out.replace(/\s+/g, " ").trim();
}

/** Word-wrap like Python's `textwrap.wrap(..., break_long_words=True, break_on_hyphens=False)`. */
export function wrapText(text: string, width: number): string[] {
  const lines: string[] = [];
  let current = "";
  for (const word of text.split(/\s+/).filter(Boolean)) {
    let rest = word;
    while (rest.length > width) {
      if (current) {
        lines.push(current);
        current = "";
      }
      lines.push(rest.slice(0, width));
      rest = rest.slice(width);
    }
    if (!current) {
      current = rest;
    } else if (current.length + 1 + rest.length <= width) {
      current += ` ${rest}`;
    } else {
      lines.push(current);
      current = rest;
    }
  }
  if (current) {
    lines.push(current);
  }
  return lines;
}

function stripBbcSuffix(text: string): string {
  let clean = text;
  for (const sep of [" - BBC", " | BBC"]) {
    if (clean.includes(sep)) {
      clean = clean.split(sep)[0].trim();
    }
  }
  return clean;
}

/** Untruncated ALL CAPS story headline, cut on a whole word at 3 rows of 39 columns. */
export function fullHeadline(title: string, maxLen: number = STORY_HEADLINE_MAX): string {
  const upper = stripBbcSuffix(toTeletextAscii(title)).toUpperCase();
  if (!upper) {
    return "LATEST UK NEWS";
  }
  if (upper.length <= maxLen) {
    return upper;
  }
  const kept: string[] = [];
  let length = 0;
  for (const word of upper.split(" ")) {
    if (kept.length && length + 1 + word.length > maxLen) {
      break;
    }
    length += word.length + (kept.length ? 1 : 0);
    kept.push(word);
  }
  return kept.join(" ") || "LATEST UK NEWS";
}

/** 35-character ALL CAPS lead line for the index pages. */
export function headline35(title: string, maxLen: number = 35): string {
  const upper = stripBbcSuffix(toTeletextAscii(title)).toUpperCase();
  if (upper.length <= maxLen) {
    return upper || "LATEST UK NEWS";
  }
  const wrapped = wrapText(upper, maxLen);
  return wrapped.length ? wrapped[0].slice(0, maxLen) : "LATEST UK NEWS";
}

/** 35-character mixed-case title for headline lists. */
export function indexTitle(title: string, maxLen: number = 35): string {
  const clean = stripBbcSuffix(toTeletextAscii(title));
  if (clean.length <= maxLen) {
    return clean;
  }
  const wrapped = wrapText(clean, maxLen);
  return wrapped.length ? wrapped[0].slice(0, maxLen) : clean.slice(0, maxLen);
}

// ---------------------------------------------------------------------------
// Rows
// ---------------------------------------------------------------------------

export function blankRow(): number[] {
  return new Array<number>(COLS).fill(0x20);
}

/** One spacing colour cell followed by up to 39 characters, padded to 40 cells. */
export function colourRow(colour: number, text: string): number[] {
  const bytes = Array.from(text, (ch) => ch.charCodeAt(0));
  if (bytes.length > COLS - 1) {
    throw new RangeError(`Text of ${bytes.length} characters does not fit after one colour cell`);
  }
  return [colour, ...bytes, ...new Array<number>(COLS - 1 - bytes.length).fill(0x20)];
}

function paddedRow(text: string): number[] {
  const bytes = Array.from(text, (ch) => ch.charCodeAt(0));
  if (bytes.length > COLS) {
    throw new RangeError(`Row of ${bytes.length} cells exceeds ${COLS}`);
  }
  return [...bytes, ...new Array<number>(COLS - bytes.length).fill(0x20)];
}

export function rowText(cells: readonly number[]): string {
  return String.fromCharCode(...cells.filter((b) => b >= 0x20 && b <= 0x7e));
}

function isBlank(cells: readonly number[]): boolean {
  return cells.every((b) => b === 0x20);
}

function leadingSentences(paragraph: string, rowsLeft: number): string[] {
  if (rowsLeft < 1) {
    return [];
  }
  const fitted: string[] = [];
  for (const sentence of paragraph.trim().split(/(?<=[.!?])\s+/).filter(Boolean)) {
    const candidate = [...fitted, sentence].join(" ");
    if (wrapText(candidate, COLS - 1).length > rowsLeft) {
      break;
    }
    fitted.push(sentence);
  }
  return fitted.length ? wrapText(fitted.join(" "), COLS - 1) : [];
}

/**
 * Story copy the way the generator lays it out: a single-height Yellow headline
 * from `firstRow` (up to 3 rows of 39 characters), then whole paragraphs in
 * reading order down to `lastRow`. The lead paragraph is White, the rest Cyan,
 * with a blank row between paragraphs. The first paragraph that will not fit
 * whole is cut after its leading whole sentences; when not even its first
 * sentence fits, later paragraphs that fit whole fill the rows that remain.
 */
export function buildStoryRows(
  headline: string,
  paragraphs: readonly string[],
  firstRow: number = STORY_FIRST_ROW,
  lastRow: number = STORY_LAST_ROW,
): RowPatch[] {
  const rows = new Map<number, number[]>();
  let row = firstRow;
  for (const line of wrapText(headline, COLS - 1).slice(0, 3)) {
    rows.set(row, colourRow(Colour.YELLOW, line));
    row += 1;
  }
  let colour: number = Colour.WHITE;
  let cutTried = false;
  for (const paragraph of paragraphs) {
    const lines = wrapText(paragraph, COLS - 1);
    if (!lines.length) {
      continue;
    }
    const gap = colour === Colour.WHITE ? 0 : 1; // blank row after the lead paragraph
    if (row + gap + lines.length - 1 > lastRow) {
      if (!cutTried) {
        // The first paragraph that will not fit is cut after its leading whole
        // sentences, which ends the story in reading order.
        cutTried = true;
        const tail = leadingSentences(paragraph, lastRow - row - gap + 1);
        if (tail.length) {
          if (gap) {
            rows.set(row, blankRow());
            row += 1;
          }
          for (const line of tail) {
            rows.set(row, colourRow(colour, line));
            row += 1;
          }
          break;
        }
      }
      // Not even its first sentence fits: a later, shorter paragraph may still
      // fit whole in the rows that remain.
      continue;
    }
    if (gap) {
      rows.set(row, blankRow());
      row += 1;
    }
    for (const line of lines) {
      rows.set(row, colourRow(colour, line));
      row += 1;
    }
    colour = Colour.CYAN;
    if (row > lastRow) {
      break;
    }
  }
  return [...rows.entries()].map(([r, cells]) => ({ row: r, cells }));
}

/** Rows 4 to 21 of a story page: the built copy, with every other row blanked. */
export function storyPagePatches(headline: string, paragraphs: readonly string[]): RowPatch[] {
  const built = new Map(buildStoryRows(headline, paragraphs).map((patch) => [patch.row, patch.cells]));
  return allStoryRows((row) => built.get(row) ?? blankRow());
}

function allStoryRows(cellsAt: (row: number) => number[]): RowPatch[] {
  const patches: RowPatch[] = [];
  for (let row = STORY_FIRST_ROW; row <= STORY_LAST_ROW; row += 1) {
    patches.push({ row, cells: cellsAt(row) });
  }
  return patches;
}

/** Decode a `.tti` OL payload into 40 seven-bit cells (ESC pairs become one cell). */
export function decodeOl(payload: string): number[] {
  const cells: number[] = [];
  for (let i = 0; i < payload.length; i++) {
    const code = payload.charCodeAt(i);
    if (code === 0x1b) {
      cells.push(payload.charCodeAt(i + 1) & 0x3f);
      i += 1;
    } else {
      cells.push(code & 0x7f);
    }
  }
  while (cells.length < COLS) {
    cells.push(0x20);
  }
  return cells;
}

/** Rows of one subpage of a `.tti` page, keyed by row number. */
export function readRows(tti: string, subpageIndex: number): Map<number, number[]> {
  const rows = new Map<number, number[]>();
  let subpage = 0;
  for (const line of tti.split(/\r?\n/)) {
    if (line.startsWith("PN,")) {
      subpage += 1;
    }
    if (subpage !== subpageIndex + 1 || !line.startsWith("OL,")) {
      continue;
    }
    const first = line.indexOf(",");
    const second = line.indexOf(",", first + 1);
    const row = Number(line.slice(first + 1, second));
    if (Number.isInteger(row) && row >= 0 && row < 25) {
      rows.set(row, decodeOl(line.slice(second + 1)));
    }
  }
  return rows;
}

/** Normalised title key used to recognise a story already in the broadcast. */
export function storyKey(text: string): string {
  return text.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 24);
}

/** The Yellow headline rows of a story page, joined into one line. */
export function headlineOf(rows: ReadonlyMap<number, readonly number[]>): string {
  const parts: string[] = [];
  for (let row = STORY_FIRST_ROW; ; row += 1) {
    const cells = rows.get(row);
    if (!cells || cells[0] !== Colour.YELLOW) {
      break;
    }
    parts.push(rowText(cells.slice(1)).trim());
  }
  return parts.join(" ");
}

/** First paragraph of the story printed on a page, as printed. */
export function readLeadParagraph(rows: ReadonlyMap<number, readonly number[]>): string {
  const parts: string[] = [];
  let started = false;
  for (let row = STORY_FIRST_ROW; row <= STORY_LAST_ROW; row += 1) {
    const cells = rows.get(row);
    if (!cells || isBlank(cells)) {
      if (started) {
        break;
      }
      continue;
    }
    if (!started && cells[0] !== Colour.WHITE) {
      continue;
    }
    started = true;
    parts.push(rowText(cells.slice(1)).trim());
  }
  return parts.join(" ");
}

// Index pages, laid out as `generator/feeds/news.py` builds them.

/** P101: double-height lead on row 4, then titles with page numbers on rows 7 to 19. */
export function headlinesPageRows(stories: readonly { title: string; page: number }[]): RowPatch[] {
  if (!stories.length) {
    return [];
  }
  const patches: RowPatch[] = [
    {
      row: 4,
      cells: paddedRow(
        String.fromCharCode(DOUBLE_HEIGHT) +
          headline35(stories[0].title).padEnd(35) +
          String.fromCharCode(Colour.YELLOW) +
          String(stories[0].page),
      ),
    },
  ];
  let row = 7;
  for (const story of stories.slice(1)) {
    if (row >= 20) {
      break;
    }
    const colour = story.page < 110 ? Colour.WHITE : Colour.CYAN;
    patches.push({
      row,
      cells: paddedRow(
        String.fromCharCode(colour) +
          indexTitle(story.title).padEnd(35) +
          String.fromCharCode(Colour.YELLOW) +
          String(story.page),
      ),
    });
    row += 1;
    if ((story.page === 107 || story.page === 110) && row < 20) {
      patches.push({ row, cells: blankRow() });
      row += 1;
    }
  }
  return patches;
}

/** P100: rows 5 and 6 of one carousel subpage (section line, then the lead story). */
export function carouselLeadRows(
  category: string,
  title: string,
  page: number,
  position: number,
  total: number,
): RowPatch[] {
  return [
    {
      row: 5,
      cells: paddedRow(
        String.fromCharCode(Colour.YELLOW) +
          category.padEnd(20) +
          " ".repeat(14) +
          String.fromCharCode(Colour.CYAN) +
          `${position}/${total}`,
      ),
    },
    {
      row: 6,
      cells: paddedRow(
        String.fromCharCode(DOUBLE_HEIGHT) +
          headline35(title).slice(0, 35).padEnd(35) +
          String.fromCharCode(Colour.YELLOW) +
          String(page),
      ),
    },
  ];
}

/** One subpage of P102: up to eight titles over rows 6 to 20, a page number on each last line. */
export function newsIndexRows(entries: readonly { title: string; page: number }[]): RowPatch[] {
  const rows = new Map<number, number[]>();
  let row = 6;
  entries.forEach((entry, itemIndex) => {
    if (row >= STORY_LAST_ROW) {
      return;
    }
    const colour = itemIndex === 0 ? Colour.CYAN : Colour.WHITE;
    const wrapped = wrapText(toTeletextAscii(entry.title), 34).slice(0, 2);
    wrapped.forEach((line, lineIndex) => {
      if (row >= STORY_LAST_ROW) {
        return;
      }
      rows.set(
        row,
        lineIndex === wrapped.length - 1
          ? paddedRow(
              String.fromCharCode(colour) +
                line.padEnd(35) +
                String.fromCharCode(Colour.YELLOW) +
                String(entry.page),
            )
          : colourRow(colour, line),
      );
      row += 1;
    });
    if (row < STORY_LAST_ROW && (itemIndex === 1 || itemIndex === 4)) {
      rows.set(row, blankRow());
      row += 1;
    }
  });
  const patches: RowPatch[] = [];
  for (let r = 6; r <= 20; r += 1) {
    patches.push({ row: r, cells: rows.get(r) ?? blankRow() });
  }
  return patches;
}

/** P103: two lines of each story's opening paragraph over rows 6 to 20. */
export function summaryRows(leads: readonly string[]): RowPatch[] {
  const rows = new Map<number, number[]>();
  let row = 6;
  leads.forEach((lead, index) => {
    if (row >= STORY_LAST_ROW) {
      return;
    }
    const colour = index % 2 === 0 ? Colour.WHITE : Colour.CYAN;
    for (const line of wrapText(lead, 38).slice(0, 2)) {
      if (row >= STORY_LAST_ROW) {
        return;
      }
      rows.set(row, colourRow(colour, line));
      row += 1;
    }
    if (row < STORY_LAST_ROW) {
      rows.set(row, blankRow());
      row += 1;
    }
  });
  const patches: RowPatch[] = [];
  for (let r = 6; r <= 20; r += 1) {
    patches.push({ row: r, cells: rows.get(r) ?? blankRow() });
  }
  return patches;
}

/** P150: the boxed newsflash on rows 19 to 21. */
export function newsflashRows(title: string, lead: string): RowPatch[] {
  const lines = wrapText(`${headline35(title)}: ${lead}`, 32).slice(0, 3);
  return lines.map((line, index) => ({
    row: 19 + index,
    cells: paddedRow(
      "  " +
        String.fromCharCode(START_BOX, START_BOX, Colour.YELLOW) +
        line.padEnd(32) +
        String.fromCharCode(END_BOX),
    ),
  }));
}

/** P302: subpage 0 or 1 football headline index (row 4 lead + rows 7..14 list). */
export function footballIndexRows(stories: readonly { title: string }[], subpageIndex: number): RowPatch[] {
  if (!stories.length) {
    return [];
  }
  const base = subpageIndex * 4;
  const leadIdx = base % stories.length;
  const leadPg = 303 + (base % 8);
  const patches: RowPatch[] = [
    {
      row: 4,
      cells: paddedRow(
        String.fromCharCode(DOUBLE_HEIGHT) +
          headline35(stories[leadIdx].title).padEnd(35) +
          String.fromCharCode(Colour.YELLOW) +
          String(leadPg),
      ),
    },
  ];
  let row = 7;
  for (let offset = 1; offset <= 7; offset += 1) {
    const idx = (base + offset) % Math.min(8, stories.length);
    const pg = 303 + ((base + offset) % 8);
    const colour = offset <= 4 ? Colour.WHITE : Colour.CYAN;
    patches.push({
      row,
      cells: paddedRow(
        String.fromCharCode(colour) +
          indexTitle(stories[idx].title).padEnd(35) +
          String.fromCharCode(Colour.YELLOW) +
          String(pg),
      ),
    });
    row += 1;
    if (offset === 4) {
      patches.push({ row, cells: blankRow() });
      row += 1;
    }
  }
  return patches;
}

/** P300: row 4 double-height football lead + rows 16/18/20 sport ticker. */
export function sportMainIndexRows(leadTitle: string, sportItems: readonly { title: string }[]): RowPatch[] {
  const patches: RowPatch[] = [
    {
      row: 4,
      cells: paddedRow(
        String.fromCharCode(DOUBLE_HEIGHT) +
          headline35(leadTitle).padEnd(35) +
          String.fromCharCode(Colour.YELLOW) +
          "303",
      ),
    },
  ];
  const tickerRows = [16, 18, 20];
  tickerRows.forEach((row, idx) => {
    if (idx < sportItems.length) {
      const col = idx % 2 === 0 ? Colour.WHITE : Colour.CYAN;
      patches.push({ row, cells: colourRow(col, indexTitle(sportItems[idx].title).slice(0, 38)) });
    }
  });
  return patches;
}

/** P301: row 4 sport lead + rows 7..14 headline list. */
export function sportHeadlinesRows(sportItems: readonly { title: string }[]): RowPatch[] {
  if (!sportItems.length) {
    return [];
  }
  const patches: RowPatch[] = [
    {
      row: 4,
      cells: paddedRow(
        String.fromCharCode(DOUBLE_HEIGHT) +
          headline35(sportItems[0].title).padEnd(35) +
          String.fromCharCode(Colour.YELLOW) +
          "302",
      ),
    },
  ];
  let row = 7;
  sportItems.slice(1, 8).forEach((item, idx) => {
    if (row >= 20) return;
    const col = idx < 4 ? Colour.WHITE : Colour.CYAN;
    const pg = String(303 + (idx % 8));
    patches.push({
      row,
      cells: paddedRow(
        String.fromCharCode(col) +
          indexTitle(item.title).padEnd(35) +
          String.fromCharCode(Colour.YELLOW) +
          pg,
      ),
    });
    row += 1;
    if (idx === 3 && row < 20) {
      patches.push({ row, cells: blankRow() });
      row += 1;
    }
  });
  return patches;
}

/** P500: row 3 double-height lead + rows 7 & 9 top arts links. */
export function entIndexRows(stories: readonly { title: string }[]): RowPatch[] {
  if (stories.length < 3) {
    return [];
  }
  return [
    {
      row: 3,
      cells: paddedRow(
        String.fromCharCode(DOUBLE_HEIGHT) +
          headline35(stories[0].title).padEnd(35) +
          String.fromCharCode(Colour.YELLOW) +
          "501",
      ),
    },
    {
      row: 7,
      cells: paddedRow(
        String.fromCharCode(Colour.WHITE) +
          indexTitle(stories[1].title).padEnd(35) +
          String.fromCharCode(Colour.YELLOW) +
          "502",
      ),
    },
    {
      row: 9,
      cells: paddedRow(
        String.fromCharCode(Colour.WHITE) +
          indexTitle(stories[2].title).padEnd(35) +
          String.fromCharCode(Colour.YELLOW) +
          "503",
      ),
    },
  ];
}

/** P340/P360/P370 subpage 0 (rows 5 & 8..20) and subpage 1 (rows 7..20). */
export function extraSportLeadRows(title: string, paragraphs: readonly string[]): RowPatch[] {
  const patches: RowPatch[] = [
    {
      row: 5,
      cells: paddedRow(String.fromCharCode(DOUBLE_HEIGHT) + headline35(title, 35).slice(0, 36)),
    },
    { row: 6, cells: blankRow() },
  ];
  const rowsMap = new Map<number, number[]>();
  let rr = 8;
  paragraphs.slice(0, 3).forEach((para, idx) => {
    const col = idx === 0 ? Colour.WHITE : Colour.CYAN;
    for (const line of wrapText(para, 38)) {
      if (rr >= 21) break;
      rowsMap.set(rr, colourRow(col, line));
      rr += 1;
    }
    if (rr < 20) {
      rowsMap.set(rr, blankRow());
      rr += 1;
    }
  });
  for (let r = 8; r <= 20; r += 1) {
    patches.push({ row: r, cells: rowsMap.get(r) ?? blankRow() });
  }
  return patches;
}

export function extraSportRoundupRows(stories: readonly { title: string; summary: string }[]): RowPatch[] {
  const rowsMap = new Map<number, number[]>();
  let rr = 7;
  stories.slice(0, 4).forEach((st, idx) => {
    if (rr >= 20) return;
    rowsMap.set(rr, colourRow(Colour.YELLOW, headline35(st.title).slice(0, 38)));
    rr += 1;
    const col = idx % 2 === 0 ? Colour.WHITE : Colour.CYAN;
    for (const line of wrapText(st.summary || st.title, 38).slice(0, 2)) {
      if (rr >= 21) break;
      rowsMap.set(rr, colourRow(col, line));
      rr += 1;
    }
    if (rr < 20) {
      rr += 1;
    }
  });
  const patches: RowPatch[] = [];
  for (let r = 7; r <= 20; r += 1) {
    patches.push({ row: r, cells: rowsMap.get(r) ?? blankRow() });
  }
  return patches;
}

// ---------------------------------------------------------------------------
// Copy
// ---------------------------------------------------------------------------

const BOILERPLATE = [
  "follow bbc",
  "sign up for",
  "listen to the best",
  "bbc iplayer",
  "bbc sounds",
  "watch live",
  "send your story",
];

function cleanParagraph(text: string): string | undefined {
  const plain = toTeletextAscii(text);
  if (plain.length < 35) {
    return undefined;
  }
  const low = plain.toLowerCase();
  return BOILERPLATE.some((skip) => low.includes(skip)) ? undefined : plain;
}

/** Paragraphs of a BBC article page, by body block first and by `<article>` position otherwise. */
export function extractParagraphsFromHtml(html: string): string[] {
  const doc = new DOMParser().parseFromString(html, "text/html");
  const inChrome = (p: Element): boolean => p.closest("figcaption, figure, header, footer, nav, aside, button, table") !== null;
  const marked = Array.from(doc.querySelectorAll('[data-testid="rich-text"] p, [data-component="text-block"] p')).filter(
    (p) => !inChrome(p),
  );
  const article = doc.querySelector("article");
  const pool = marked.length
    ? marked
    : article
      ? Array.from(article.querySelectorAll("p")).filter((p) => !inChrome(p))
      : [];
  const out: string[] = [];
  for (const p of pool) {
    // The BBC appends a visually-hidden ", external" to off-site links
    const clean = cleanParagraph((p.textContent ?? "").replace(/,\s*external\b/g, ""));
    if (clean) {
      out.push(clean);
    }
    if (out.length >= 12) {
      break;
    }
  }
  return out;
}

/** Paragraphs from the markdown a reader relay returns, stopping before related links. */
export function extractParagraphsFromMarkdown(markdown: string): string[] {
  const lines = markdown.split(/\r?\n/);
  const start = lines.findIndex((line) => /^#\s+\S/.test(line.trim()));
  if (start < 0) {
    return [];
  }
  const out: string[] = [];
  for (const raw of lines.slice(start + 1)) {
    const line = raw.trim();
    if (
      /^\*\s*\*\s*\*$/.test(line) ||
      /^related$/i.test(line) ||
      /^\d+\.\s/.test(line) ||
      /^#+\s*(related|more)/i.test(line)
    ) {
      break; // a rule, related links or the most-read list end the article
    }
    if (
      !line ||
      line.startsWith("![") ||
      /^[-*]\s/.test(line) ||
      /^[#>|]/.test(line) ||
      /^\[[^\]]*\]\([^)]*\)\s*$/.test(line) ||
      /^(advertisement|share|save)$/i.test(line)
    ) {
      continue;
    }
    const plain = line
      .replace(/!\[[^\]]*\]\([^)]*\)/g, "")
      .replace(/\[([^\]]*)\]\([^)]*\)/g, "$1")
      .replace(/\*\*|__/g, "");
    const clean = cleanParagraph(plain);
    if (clean) {
      out.push(clean);
    }
    if (out.length >= 12) {
      break;
    }
  }
  return out;
}

function normaliseForMatch(text: string): string {
  return text.toLowerCase().replace(/[^a-z0-9 ]+/g, " ").replace(/\s+/g, " ").trim();
}

/** Whether `fresh` copy repeats a paragraph already kept: it replaces the kept one when fuller. */
function repeatsExisting(fresh: string, kept: string): "replace" | "skip" | "" {
  const a = normaliseForMatch(fresh);
  const b = normaliseForMatch(kept);
  if (!a || !b) {
    return "";
  }
  if (b.includes(a)) {
    return "skip";
  }
  if (a.includes(b)) {
    return "replace";
  }
  const wa = new Set(a.split(" "));
  const wb = new Set(b.split(" "));
  const shared = [...wa].filter((word) => wb.has(word)).length;
  return Math.min(wa.size, wb.size) >= 8 && shared / Math.min(wa.size, wb.size) >= 0.8 ? "skip" : "";
}

/** The RSS summary followed by the article paragraphs, with repeats dropped (as the generator does). */
export function wireParagraphs(summary: string, body: readonly string[]): string[] {
  const kept: string[] = [];
  for (const raw of [summary, ...body]) {
    const clean = toTeletextAscii(raw);
    if (!clean) {
      continue;
    }
    let replaced = false;
    let duplicate = false;
    for (let i = 0; i < kept.length; i += 1) {
      const verdict = repeatsExisting(clean, kept[i]);
      if (verdict === "replace") {
        kept[i] = clean;
        replaced = true;
        break;
      }
      if (verdict === "skip") {
        duplicate = true;
        break;
      }
    }
    if (!replaced && !duplicate && !kept.includes(clean)) {
      kept.push(clean);
    }
    if (kept.length >= 12) {
      break;
    }
  }
  return kept;
}

// ---------------------------------------------------------------------------
// Feeds and articles
// ---------------------------------------------------------------------------

/** Items of an RSS document. */
export function parseRssItems(xmlText: string): FeedItem[] {
  const doc = new DOMParser().parseFromString(xmlText, "text/xml");
  const text = (parent: Element, tag: string): string => (parent.querySelector(tag)?.textContent ?? "").trim();
  return Array.from(doc.querySelectorAll("item")).map((item) => ({
    title: text(item, "title"),
    description: stripTags(text(item, "description")).trim(),
    link: text(item, "link").split("?")[0],
  }));
}

/** First `limit` distinct stories of the feeds, in feed order, as the generator picks them. */
export function pickStories(feeds: readonly (readonly FeedItem[])[], limit: number): FeedItem[] {
  const out: FeedItem[] = [];
  const seen = new Set<string>();
  for (const feed of feeds) {
    for (const item of feed) {
      if (!item.title || !item.description || /^(WATCH|LISTEN):/i.test(item.title) || seen.has(item.title)) {
        continue;
      }
      seen.add(item.title);
      out.push(item);
      if (out.length >= limit) {
        return out;
      }
    }
  }
  return out;
}

function cacheKey(kind: string, url: string): string {
  let hash = 5381;
  for (let i = 0; i < url.length; i += 1) {
    hash = ((hash << 5) + hash + url.charCodeAt(i)) | 0;
  }
  return `${CACHE_PREFIX}${kind}.${(hash >>> 0).toString(36)}`;
}

function cacheGet<T>(storage: Storage | null, key: string, maxAgeMs: number, now: number): T | undefined {
  if (!storage) {
    return undefined;
  }
  try {
    const raw = storage.getItem(key);
    if (!raw) {
      return undefined;
    }
    const entry = JSON.parse(raw) as { t: number; value: T };
    return now - entry.t <= maxAgeMs ? entry.value : undefined;
  } catch {
    return undefined;
  }
}

function cacheSet(storage: Storage | null, key: string, value: unknown): void {
  try {
    storage?.setItem(key, JSON.stringify({ t: Date.now(), value }));
  } catch {
    // Storage may be full or blocked; the cache is optional
  }
}

async function fetchText(
  doFetch: typeof fetch,
  url: string,
  timeoutMs: number,
  headers?: Record<string, string>,
): Promise<string | null> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const resp = await doFetch(url, { cache: "no-store", signal: controller.signal, headers });
    return resp.ok ? await resp.text() : null;
  } catch {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

/** The page or feed a relay returned, unwrapped from relay JSON envelopes. */
export function unwrapRelayBody(text: string): string | null {
  const trimmed = text.trim();
  if (trimmed.startsWith("{")) {
    try {
      const parsed = JSON.parse(trimmed) as { contents?: unknown };
      if (typeof parsed.contents === "string") {
        return parsed.contents;
      }
    } catch {
      // not JSON: fall through and treat the text as the body
    }
  }
  return trimmed;
}

async function fetchThroughRelay(
  doFetch: typeof fetch,
  target: string,
  relays: readonly Relay[],
): Promise<string | null> {
  for (const relay of relays) {
    const text = await fetchText(doFetch, relay.url(target), relay.timeoutMs, relay.headers);
    const body = text ? unwrapRelayBody(text) : null;
    if (body && (/<(article|p|rss)[\s>]/i.test(body) || body.includes("Markdown Content:"))) {
      return body;
    }
  }
  return null;
}

interface FetchDeps {
  doFetch: typeof fetch;
  storage: Storage | null;
  now: () => number;
  relays: readonly Relay[];
}

async function fetchFeedItems(feedUrl: string, deps: FetchDeps): Promise<FeedItem[]> {
  const key = cacheKey("feed", feedUrl);
  const cached = cacheGet<FeedItem[]>(deps.storage, key, FEED_CACHE_MS, deps.now());
  if (cached && cached.length) {
    return cached;
  }
  let items: FeedItem[] = [];
  const viaRssRelay = await fetchText(deps.doFetch, RSS_RELAY + encodeURIComponent(feedUrl), 12000);
  if (viaRssRelay) {
    try {
      const parsed = JSON.parse(viaRssRelay) as { status?: string; items?: Array<{ title?: string; description?: string; link?: string }> };
      if (parsed.status === "ok" && Array.isArray(parsed.items)) {
        items = parsed.items
          .filter((item) => item.title && item.link)
          .map((item) => ({
            title: item.title ?? "",
            description: stripTags(item.description ?? "").trim(),
            link: (item.link ?? "").split("?")[0],
          }));
      }
    } catch {
      // relay returned something that is not JSON; the generic relay is tried next
    }
  }
  if (!items.length) {
    const xml = await fetchThroughRelay(deps.doFetch, feedUrl, deps.relays);
    if (xml) {
      try {
        items = parseRssItems(xml);
      } catch {
        items = [];
      }
    }
  }
  if (items.length) {
    cacheSet(deps.storage, key, items);
  }
  return items;
}

async function fetchArticleParagraphs(
  url: string,
  deps: FetchDeps,
): Promise<string[]> {
  const key = cacheKey("article", url);
  const cached = cacheGet<string[]>(deps.storage, key, ARTICLE_CACHE_MS, deps.now());
  if (cached) {
    return cached;
  }
  const body = await fetchThroughRelay(deps.doFetch, url, deps.relays);
  if (!body) {
    return [];
  }
  let paragraphs: string[] = [];
  try {
    paragraphs = body.includes("Markdown Content:")
      ? extractParagraphsFromMarkdown(body)
      : extractParagraphsFromHtml(body);
  } catch {
    paragraphs = [];
  }
  if (paragraphs.length) {
    cacheSet(deps.storage, key, paragraphs);
  }
  return paragraphs;
}

async function runPool<T>(items: readonly T[], limit: number, worker: (item: T) => Promise<void>): Promise<void> {
  let next = 0;
  const runners = Array.from({ length: Math.min(limit, items.length) }, async () => {
    while (next < items.length) {
      const item = items[next];
      next += 1;
      await worker(item);
    }
  });
  await Promise.all(runners);
}

// ---------------------------------------------------------------------------
// The magazine
// ---------------------------------------------------------------------------

interface StorySlot {
  item: FeedItem;
  page: string;
}

/** Row patches as the flat `Uint8Array` the WASM patcher reads: row number, then 40 cells. */
export function flattenPatches(patches: readonly RowPatch[]): Uint8Array {
  const out = new Uint8Array(patches.length * (COLS + 1));
  patches.forEach((patch, index) => {
    out.set([patch.row, ...patch.cells], index * (COLS + 1));
  });
  return out;
}

/** Shared story-slot reconciliation for any page group (`pages`: array of string page numbers). */
async function syncStorySlots(
  slots: readonly StorySlot[],
  pageRange: readonly string[],
  host: LiveWireHost,
  deps: FetchDeps,
  put: (pageCode: string, tti: string) => void,
  report: LiveWireReport,
): Promise<void> {
  const broadcast = new Map<string, { page: string; rows: Map<number, number[]>; key: string }>();
  for (const page of pageRange) {
    const tti = host.getPage(page);
    if (!tti) continue;
    const rows = readRows(tti, 0);
    broadcast.set(page, { page, rows, key: storyKey(headlineOf(rows)) });
  }
  const byKey = new Map<string, string>();
  for (const entry of broadcast.values()) {
    if (entry.key && !byKey.has(entry.key)) {
      byKey.set(entry.key, entry.page);
    }
  }

  const fresh: StorySlot[] = [];
  for (const slot of slots) {
    const liveKey = storyKey(toTeletextAscii(slot.item.title));
    const here = broadcast.get(slot.page);
    if (here && here.key === liveKey) {
      report.keptFromBroadcast += 1;
      continue;
    }
    const elsewhere = byKey.get(liveKey);
    const source = elsewhere ? broadcast.get(elsewhere) : undefined;
    const tti = here ? host.getPage(slot.page) : undefined;
    if (here && tti && source) {
      put(slot.page, host.patchRows(tti, 0, allStoryRows((row) => source.rows.get(row) ?? blankRow())));
      report.keptFromBroadcast += 1;
      continue;
    }
    if (host.getPage(slot.page)) {
      fresh.push(slot);
    } else {
      report.errors.push(`Page ${slot.page} is not in the carousel`);
    }
  }

  const bodies = new Map<string, Promise<string[]>>();
  await runPool(fresh, 4, async (slot) => {
    const tti = host.getPage(slot.page);
    if (!tti) return;
    if (!bodies.has(slot.item.link)) {
      bodies.set(
        slot.item.link,
        deps.relays.length ? fetchArticleParagraphs(slot.item.link, deps) : Promise.resolve([]),
      );
    }
    const body = (await bodies.get(slot.item.link)) ?? [];
    const paragraphs = wireParagraphs(slot.item.description, body);
    if (!paragraphs.length) return;
    const patches = storyPagePatches(fullHeadline(slot.item.title), paragraphs);
    put(slot.page, host.patchRows(tti, 0, patches));
    if (body.length) {
      report.refetchedInFull += 1;
    } else {
      report.refetchedAsSummary += 1;
    }
  });
}

/**
 * Rebuild the news magazine (and optional Sport & Entertainment magazines) from
 * the live BBC RSS feeds. Nothing changes unless a feed answers, and each page
 * keeps masthead, footers, and Fastext links as the generator wrote them.
 */
export async function runLiveWire(host: LiveWireHost, options: LiveWireOptions): Promise<LiveWireReport> {
  const report: LiveWireReport = {
    feedItems: 0,
    keptFromBroadcast: 0,
    refetchedInFull: 0,
    refetchedAsSummary: 0,
    updatedPages: [],
    errors: [],
  };
  const deps: FetchDeps = {
    doFetch: host.fetch ?? fetch,
    storage: host.storage === undefined ? defaultStorage() : host.storage,
    now: host.now ?? Date.now,
    relays: options.allowRelays ? (options.relays ?? DEFAULT_RELAYS) : [],
  };
  const updated = new Set<string>();
  const put = (pageCode: string, tti: string): void => {
    host.putPage(pageCode, tti);
    updated.add(pageCode);
  };

  const load = async (feeds: readonly string[], limit: number): Promise<FeedItem[]> => {
    const lists = await Promise.all(feeds.map((feed) => fetchFeedItems(feed, deps)));
    const items = pickStories(lists, limit);
    report.feedItems += items.length;
    if (!items.length) {
      report.errors.push(`No items from ${feeds[0]}`);
    }
    return items;
  };
  const [uk, world, politics] = await Promise.all([
    load(BBC_FEEDS.uk, 11),
    load(BBC_FEEDS.world, 3),
    load(BBC_FEEDS.politics, 2),
  ]);
  if (!uk.length) {
    return report; // without the UK feed nothing can be matched reliably
  }

  const slots: StorySlot[] = [];
  uk.forEach((item, index) => slots.push({ item, page: String(104 + index) }));
  world.forEach((item, index) => slots.push({ item, page: String(115 + index) }));
  politics.forEach((item, index) => slots.push({ item, page: String(118 + index) }));

  const newsPages = Array.from({ length: 16 }, (_, i) => String(104 + i));
  await syncStorySlots(slots, newsPages, host, deps, put, report);

  // The lists follow the pages: a slot the feeds did not fill keeps its broadcast headline
  const titleOf = new Map<string, string>();
  for (const slot of slots) {
    titleOf.set(slot.page, slot.item.title);
  }
  for (let page = 104; page <= 119; page += 1) {
    if (!titleOf.has(String(page))) {
      const tti = host.getPage(String(page));
      const headline = tti ? headlineOf(readRows(tti, 0)) : "";
      if (headline) {
        titleOf.set(String(page), headline);
      }
    }
  }
  const listed = (pages: readonly number[]): { title: string; page: number }[] =>
    pages
      .filter((page) => titleOf.has(String(page)))
      .map((page) => ({ title: titleOf.get(String(page)) ?? "", page }));

  const leadPages = Array.from({ length: 11 }, (_, index) => 104 + index);
  const ukListed = listed(leadPages);

  const carousel = host.getPage("100");
  if (carousel) {
    let tti = carousel;
    const count = Math.min(6, ukListed.length);
    for (let index = 0; index < count; index += 1) {
      const story = ukListed[index];
      tti = host.patchRows(tti, index, carouselLeadRows("HOME NEWS", story.title, story.page, index + 1, count));
    }
    if (count) {
      put("100", tti);
    }
  }
  const headlines = host.getPage("101");
  if (headlines && ukListed.length) {
    put("101", host.patchRows(headlines, 0, headlinesPageRows(ukListed)));
  }
  const index = host.getPage("102");
  if (index) {
    const entries = listed([...leadPages, 115, 116, 117, 118, 119]);
    let tti = index;
    for (const subpage of [0, 1]) {
      tti = host.patchRows(tti, subpage, newsIndexRows(entries.slice(subpage * 8, subpage * 8 + 8)));
    }
    put("102", tti);
  }
  const summary = host.getPage("103");
  if (summary) {
    const leads = [104, 105, 106, 107, 108].map((page) => {
      const tti = host.getPage(String(page));
      return tti ? readLeadParagraph(readRows(tti, 0)) : "";
    });
    put("103", host.patchRows(summary, 0, summaryRows(leads)));
  }
  const newsflash = host.getPage("150");
  const leadPage = host.getPage("104");
  if (newsflash && leadPage && ukListed.length) {
    put("150", host.patchRows(newsflash, 0, newsflashRows(ukListed[0].title, readLeadParagraph(readRows(leadPage, 0)))));
  }

  if (options.includeSections) {
    await runLiveSectionsInternal(host, deps, put, report);
  }

  report.updatedPages = [...updated].sort();
  return report;
}

async function runLiveSectionsInternal(
  host: LiveWireHost,
  deps: FetchDeps,
  put: (pageCode: string, tti: string) => void,
  report: LiveWireReport,
): Promise<void> {
  const loadOpt = async (feeds: readonly string[], limit: number): Promise<FeedItem[]> => {
    const lists = await Promise.all(feeds.map((feed) => fetchFeedItems(feed, deps)));
    const items = pickStories(lists, limit);
    report.feedItems += items.length;
    return items;
  };

  const [football, sport, cricket, f1, rugby, ent] = await Promise.all([
    loadOpt(BBC_SECTION_FEEDS.football, 8),
    loadOpt(BBC_SECTION_FEEDS.sport, 8),
    loadOpt(BBC_SECTION_FEEDS.cricket, 4),
    loadOpt(BBC_SECTION_FEEDS.f1, 4),
    loadOpt(BBC_SECTION_FEEDS.rugby, 4),
    loadOpt(BBC_SECTION_FEEDS.ent, 4),
  ]);

  if (football.length) {
    const fbSlots: StorySlot[] = football.slice(0, 8).map((item, i) => ({ item, page: String(303 + i) }));
    const fbPages = Array.from({ length: 8 }, (_, i) => String(303 + i));
    await syncStorySlots(fbSlots, fbPages, host, deps, put, report);
    const p302 = host.getPage("302");
    if (p302) {
      let tti = p302;
      for (const sub of [0, 1]) {
        tti = host.patchRows(tti, sub, footballIndexRows(football, sub));
      }
      put("302", tti);
    }
    const p300 = host.getPage("300");
    if (p300) {
      put("300", host.patchRows(p300, 0, sportMainIndexRows(football[0].title, sport)));
    }
  }

  const p301 = host.getPage("301");
  if (p301 && sport.length) {
    put("301", host.patchRows(p301, 0, sportHeadlinesRows(sport)));
  }

  const extras: Array<[string, FeedItem[]]> = [
    ["340", cricket],
    ["360", f1],
    ["370", rugby],
  ];
  await runPool(extras, 3, async ([pageCode, items]) => {
    if (!items.length) return;
    const tti = host.getPage(pageCode);
    if (!tti) return;
    const lead = items[0];
    const body = deps.relays.length ? await fetchArticleParagraphs(lead.link, deps) : [];
    const paras = wireParagraphs(lead.description, body);
    let patched = tti;
    if (paras.length) {
      patched = host.patchRows(patched, 0, extraSportLeadRows(lead.title, paras));
    }
    const roundup = items.slice(0, 4).map((it) => ({
      title: it.title,
      summary: toTeletextAscii(it.description),
    }));
    patched = host.patchRows(patched, 1, extraSportRoundupRows(roundup));
    put(pageCode, patched);
  });

  if (ent.length) {
    const entPages = ["501", "502", "503", "526"];
    const entSlots: StorySlot[] = ent.slice(0, 3).map((item, i) => ({ item, page: String(501 + i) }));
    if (ent.length >= 1) {
      entSlots.push({ item: ent[Math.min(3, ent.length - 1)], page: "526" });
    }
    await syncStorySlots(entSlots, entPages, host, deps, put, report);
    const p500 = host.getPage("500");
    if (p500 && ent.length >= 3) {
      put("500", host.patchRows(p500, 0, entIndexRows(ent)));
    }
  }
}

function defaultStorage(): Storage | null {
  try {
    return typeof localStorage === "undefined" ? null : localStorage;
  } catch {
    return null; // storage is blocked in this browser context
  }
}
