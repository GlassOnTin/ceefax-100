/**
 * Broadcast VBI carousel controller: simulates a realistic 50 Hz PAL VBI
 * magazine ring across all 62 `.tti` pages (`P100` priority-interleaved),
 * ticks the Europe/London broadcast clock, and manages 15-18s subpage cycling.
 */

export interface ManifestEntry {
  page: string;
  file: string;
  description: string;
  subpages: number;
  fastext: string[];
}

export interface BroadcastManifest {
  service: string;
  generated_at: string;
  pages: ManifestEntry[];
}

export interface HeaderClockState {
  left8: string;
  pageLabel3: string;
  date10: string;
  clock8: string;
  huntingGreen: boolean;
}

const UK_WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"] as const;
const UK_MONTHS = [
  "Jan", "Feb", "Mar", "Apr", "May", "Jun",
  "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
] as const;

export function parsePageFromHash(hash: string): string | null {
  const clean = hash.replace(/^#/, "").trim();
  const bareMatch = clean.match(/^([1-8][0-9]{2})(?:\/\d+)?$/);
  if (bareMatch) {
    return bareMatch[1].toUpperCase();
  }
  // Support `#page=302` or `#page=550/7` or `#id=...:page=302`
  for (const part of clean.split(":")) {
    const [k, v] = part.split("=");
    if (k === "page" && v) {
      const m = v.match(/^([1-8][0-9]{2})(?:\/\d+)?$/);
      if (m) return m[1].toUpperCase();
    }
  }
  return null;
}

export function parseSubpageFromHash(hash: string): number | null {
  const clean = hash.replace(/^#/, "").trim();
  const m = clean.match(/(?:^|page=)[1-8][0-9]{2}\/(\d+)$/);
  if (!m) return null;
  const sub1 = Number(m[1]);
  return Number.isInteger(sub1) && sub1 >= 1 ? sub1 - 1 : null;
}

export function formatUkBroadcastClock(now: Date = new Date()): { date10: string; clock8: string } {
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Europe/London",
    weekday: "short",
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  }).formatToParts(now);

  const map: Record<string, string> = {};
  for (const p of parts) {
    map[p.type] = p.value;
  }

  const wday = (map.weekday || UK_WEEKDAYS[now.getUTCDay()]).slice(0, 3);
  const day = (map.day || "06").padStart(2, "0");
  const mon = (map.month || UK_MONTHS[now.getUTCMonth()]).slice(0, 3);
  const hh = (map.hour || "12").padStart(2, "0");
  const mm = (map.minute || "00").padStart(2, "0");
  const ss = (map.second || "00").padStart(2, "0");

  return {
    date10: `${wday} ${day} ${mon}`.slice(0, 10).padEnd(10, " "),
    clock8: `${hh}:${mm}/${ss}`,
  };
}

export class CarouselController {
  private pages = new Map<string, string>();
  private orderedNumbers: string[] = [];
  private vbiRing: string[] = [];
  private vbiCursor = 0;

  private activePage = "100";
  private subpageIndex = 0;
  private subpageCount = 1;
  private cycleSeconds = 18;
  private lastSubpageAdvanceMs = performance.now();

  private digitBuffer = "";
  private huntingTarget: string | null = null;
  private huntStartMs = 0;
  private huntDurationMs = 550;

  public hold = false;
  public reveal = false;

  async loadInitialCarousel(baseUrl = "./pages"): Promise<BroadcastManifest> {
    const resp = await fetch(`${baseUrl}/manifest.json`, { cache: "no-cache" });
    if (!resp.ok) {
      throw new Error(`Failed to load manifest.json (${resp.status})`);
    }
    const manifest = (await resp.json()) as BroadcastManifest;

    await Promise.all(
      manifest.pages.map(async (entry) => {
        const r = await fetch(`${baseUrl}/${entry.file}`, { cache: "no-cache" });
        if (r.ok) {
          const text = await r.text();
          this.pages.set(entry.page.toUpperCase(), text);
        }
      }),
    );

    this.rebuildOrder();
    return manifest;
  }

  private rebuildOrder(): void {
    this.orderedNumbers = Array.from(this.pages.keys()).sort(
      (a, b) => parseInt(a, 16) - parseInt(b, 16),
    );
    // Build priority-interleaved VBI transmission ring (P100 transmitted every 10 pages,
    // matching real BBC Ceefax Magazine 1 priority so Index locks almost immediately!)
    this.vbiRing = [];
    this.orderedNumbers.forEach((pg, idx) => {
      if (idx > 0 && idx % 10 === 0 && this.pages.has("100")) {
        this.vbiRing.push("100");
      }
      this.vbiRing.push(pg);
    });
  }

  upsertPageTti(pageCode: string, ttiContent: string): void {
    this.pages.set(pageCode.toUpperCase(), ttiContent);
    this.rebuildOrder();
  }

  getPageTti(pageCode: string): string | undefined {
    return this.pages.get(pageCode.toUpperCase());
  }

  hasPage(pageCode: string): boolean {
    return this.pages.has(pageCode.toUpperCase());
  }

  getPageCount(): number {
    return this.pages.size;
  }

  getActivePage(): string {
    return this.activePage;
  }

  getSubpageIndex(): number {
    return this.subpageIndex;
  }

  getSubpageCount(): number {
    return this.subpageCount;
  }

  setLoadedPageMeta(subpageCount: number, cycleSeconds: number): void {
    this.subpageCount = Math.max(1, subpageCount);
    this.cycleSeconds = Math.max(1, cycleSeconds);
    this.subpageIndex = 0;
    this.lastSubpageAdvanceMs = performance.now();
  }

  setSubpageIndex(idx: number): void {
    const clamped = Math.max(0, Math.min(this.subpageCount - 1, idx));
    this.subpageIndex = clamped;
    this.lastSubpageAdvanceMs = performance.now();
  }

  jumpImmediate(pageCode: string): void {
    this.activePage = pageCode.toUpperCase();
    this.huntingTarget = null;
    this.digitBuffer = "";
    this.reveal = false;
    this.subpageIndex = 0;
    this.lastSubpageAdvanceMs = performance.now();
  }

  pushDigit(digit: string): { completedTarget: string | null; validStart: boolean } {
    if (!/^[0-9]$/.test(digit)) {
      return { completedTarget: null, validStart: false };
    }
    if (this.digitBuffer.length === 0 && (digit === "0" || digit === "9")) {
      return { completedTarget: null, validStart: false };
    }
    this.digitBuffer += digit;
    if (this.digitBuffer.length === 3) {
      const target = this.digitBuffer;
      this.digitBuffer = "";
      this.startHunt(target);
      return { completedTarget: target, validStart: true };
    }
    return { completedTarget: null, validStart: true };
  }

  startHunt(targetPage: string, overrideMs?: number): void {
    const clean = targetPage.toUpperCase();
    if (clean === "8FF" || clean === "000") {
      return;
    }
    this.digitBuffer = "";
    this.huntingTarget = clean;
    this.huntStartMs = performance.now();

    if (overrideMs !== undefined) {
      this.huntDurationMs = overrideMs;
      return;
    }

    // Realistic VBI distance timing: P100 locks in ~180ms; nearby pages in ~240-720ms;
    // missing pages sweep a full ~1.1s carousel revolution before reporting missing.
    if (clean === "100") {
      this.huntDurationMs = 180;
    } else if (!this.pages.has(clean)) {
      this.huntDurationMs = 1050;
    } else {
      const len = Math.max(1, this.vbiRing.length);
      let steps = 1;
      for (let i = 1; i <= len; i++) {
        if (this.vbiRing[(this.vbiCursor + i) % len] === clean) {
          steps = i;
          break;
        }
      }
      this.huntDurationMs = Math.min(780, Math.max(210, steps * 14));
    }
  }

  stepAdjacentPage(delta: 1 | -1): string {
    if (this.orderedNumbers.length === 0) {
      return this.activePage;
    }
    const idx = this.orderedNumbers.indexOf(this.activePage);
    const nextIdx =
      idx === -1
        ? 0
        : (idx + delta + this.orderedNumbers.length) % this.orderedNumbers.length;
    const target = this.orderedNumbers[nextIdx];
    this.startHunt(target, 260);
    return target;
  }

  stepSubpage(delta: 1 | -1): boolean {
    if (this.subpageCount <= 1) {
      return false;
    }
    this.subpageIndex = (this.subpageIndex + delta + this.subpageCount) % this.subpageCount;
    this.lastSubpageAdvanceMs = performance.now();
    return true;
  }

  toggleHold(): boolean {
    this.hold = !this.hold;
    this.lastSubpageAdvanceMs = performance.now();
    return this.hold;
  }

  toggleReveal(): boolean {
    this.reveal = !this.reveal;
    return this.reveal;
  }

  tick(nowMs: number): {
    lockedPage: string | null;
    missingTarget: string | null;
    subpageAdvanced: boolean;
    header: HeaderClockState;
  } {
    let lockedPage: string | null = null;
    let missingTarget: string | null = null;
    let subpageAdvanced = false;

    if (this.vbiRing.length > 0) {
      this.vbiCursor = (this.vbiCursor + 2) % this.vbiRing.length;
    }

    if (this.huntingTarget !== null) {
      const elapsed = nowMs - this.huntStartMs;
      if (elapsed >= this.huntDurationMs) {
        const target = this.huntingTarget;
        this.huntingTarget = null;
        if (this.pages.has(target)) {
          this.activePage = target;
          this.reveal = false;
          lockedPage = target;
        } else {
          missingTarget = target;
        }
      }
    } else if (!this.hold && this.subpageCount > 1) {
      if (nowMs - this.lastSubpageAdvanceMs >= this.cycleSeconds * 1000) {
        this.subpageIndex = (this.subpageIndex + 1) % this.subpageCount;
        this.lastSubpageAdvanceMs = nowMs;
        subpageAdvanced = true;
      }
    }

    const { date10, clock8 } = formatUkBroadcastClock();
    let left8: string;
    let pageLabel3 = this.activePage;
    let huntingGreen = false;

    if (this.digitBuffer.length > 0) {
      const partial = this.digitBuffer.padEnd(3, "-");
      left8 = `P${partial}   `;
      huntingGreen = true;
    } else if (this.huntingTarget !== null) {
      const passing =
        this.vbiRing.length > 0
          ? this.vbiRing[this.vbiCursor % this.vbiRing.length]
          : this.activePage;
      left8 = `P${this.huntingTarget}   `;
      pageLabel3 = passing;
      huntingGreen = true;
    } else if (this.hold) {
      left8 = "  HOLD  ";
    } else {
      left8 = `  P${this.activePage}  `;
    }

    return {
      lockedPage,
      missingTarget,
      subpageAdvanced,
      header: {
        left8,
        pageLabel3,
        date10,
        clock8,
        huntingGreen,
      },
    };
  }
}
