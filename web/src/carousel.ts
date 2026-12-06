/**
 * Broadcast carousel controller: manages loaded `.tti` pages, green Row 0
 * page-hunt rolling counter (~1.1 s), live Europe/London clock, and 18-second
 * automatic subpage cycling.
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

export function formatUkBroadcastClock(now: Date = new Date()): { date10: string; clock8: string } {
  // Format in Europe/London local broadcast time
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
  private activePage = "100";
  private subpageIndex = 0;
  private subpageCount = 1;
  private cycleSeconds = 18;
  private lastSubpageAdvanceMs = performance.now();

  private digitBuffer = "";
  private huntingTarget: string | null = null;
  private huntStartMs = 0;
  private huntDurationMs = 950;
  private rollingCounter = 100;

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
    this.orderedNumbers = Array.from(this.pages.keys()).sort((a, b) =>
      parseInt(a, 16) - parseInt(b, 16),
    );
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
    this.cycleSeconds = Math.max(4, cycleSeconds);
    this.subpageIndex = 0;
    this.lastSubpageAdvanceMs = performance.now();
  }

  /** Push a single keypad digit (`0`..`9`); triggers page hunt when 3 digits are entered. */
  pushDigit(digit: string): { completedTarget: string | null; validStart: boolean } {
    if (!/^[0-9]$/.test(digit)) {
      return { completedTarget: null, validStart: false };
    }
    if (this.digitBuffer.length === 0 && (digit === "0" || digit === "9")) {
      // Teletext magazines are 1..8 only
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

  clearDigits(): void {
    this.digitBuffer = "";
  }

  startHunt(targetPage: string, durationMs = 950): void {
    const clean = targetPage.toUpperCase();
    if (clean === "8FF" || clean === "000") {
      return;
    }
    this.digitBuffer = "";
    this.huntingTarget = clean;
    this.huntStartMs = performance.now();
    this.huntDurationMs = durationMs;
    this.rollingCounter = parseInt(this.activePage, 10) || 100;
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
    this.startHunt(target, 420);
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

  /**
   * Advance carousel timers on each animation frame.
   * Returns `{ lockedPage, subpageAdvanced }` when state transitions occur.
   */
  tick(nowMs: number): {
    lockedPage: string | null;
    missingTarget: string | null;
    subpageAdvanced: boolean;
    header: HeaderClockState;
  } {
    let lockedPage: string | null = null;
    let missingTarget: string | null = null;
    let subpageAdvanced = false;

    if (this.huntingTarget !== null) {
      const elapsed = nowMs - this.huntStartMs;
      this.rollingCounter = ((this.rollingCounter - 97) % 799) + 100;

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
      const roll = String(this.rollingCounter).padStart(3, "0").slice(0, 3);
      left8 = `P${this.huntingTarget}   `;
      pageLabel3 = roll;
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
