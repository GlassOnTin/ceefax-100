/**
 * Mullard SAA5050 40x25 Level 1 Canvas Renderer + BBC1 In-Vision Test Card / MIX / Static.
 *
 * Supports:
 * - Full opaque Teletext (`TXT` mode)
 * - Transparent In-Vision `MIX` mode over a live BBC1 Test Card & Analogue Studio Clock
 * - Automatic Boxed Newsflash/Subtitle cutout (`PS & 0x0030 != 0` with `FLAG_BOXED` `0x0B`)
 * - PAL RF snow static burst & CRT beam collapse on TV standby/power toggle
 */

export const COLS = 40;
export const ROWS = 25;
export const CELL_W = 24; // 40 * 24 = 960 px
export const CELL_H = 30; // 25 * 30 = 750 px
export const CELL_STRIDE = 8;

const FLAG_MOSAIC = 1 << 0;
const FLAG_SEPARATED = 1 << 1;
const FLAG_FLASH = 1 << 2;
const FLAG_BOXED = 1 << 4;

const DEFAULT_PALETTE_32: readonly string[] = [
  "#000000", "#ff1e1e", "#18ee2a", "#ffff19", "#1438ff", "#ff24ff", "#00f2ff", "#ffffff",
  "#000000", "#770000", "#007700", "#777700", "#000077", "#770077", "#007777", "#777777",
  "#ff0055", "#ff7700", "#00ff77", "#ffffbb", "#00ccaa", "#550000", "#665522", "#cc7777",
  "#333333", "#ff7777", "#77ff77", "#ffff77", "#7777ff", "#ff77ff", "#77ffff", "#dddddd",
];

export interface PaletteState {
  clut: string[];
  screenColour: number;
  rowColours: number[];
}

export interface RenderOptions {
  flashVisible: boolean;
  mixMode: boolean;
  boxedPageMode: boolean;
  powerState: "on" | "static" | "off";
  powerAnimProgress?: number;
  paletteState?: PaletteState;
  channelOsd?: string | null;
}

export class CrtRenderer {
  private readonly canvas: HTMLCanvasElement;
  private readonly ctx: CanvasRenderingContext2D;
  private readonly noiseCanvas: HTMLCanvasElement;
  private readonly noiseCtx: CanvasRenderingContext2D;
  private lastFrame: Uint8Array | null = null;

  constructor(canvas: HTMLCanvasElement) {
    this.canvas = canvas;
    const ctx = canvas.getContext("2d", { alpha: false });
    if (!ctx) {
      throw new Error("2D canvas context unavailable");
    }
    this.ctx = ctx;
    this.ctx.imageSmoothingEnabled = false;

    this.noiseCanvas = document.createElement("canvas");
    this.noiseCanvas.width = 240;
    this.noiseCanvas.height = 188;
    const nctx = this.noiseCanvas.getContext("2d");
    if (!nctx) {
      throw new Error("Offscreen noise context unavailable");
    }
    this.noiseCtx = nctx;
  }

  async loadBedsteadFont(): Promise<void> {
    if (typeof FontFace === "undefined") {
      return;
    }
    try {
      const face = new FontFace("Bedstead", "url(./fonts/bedstead.woff2)", {
        weight: "normal",
        style: "normal",
      });
      const loaded = await face.load();
      document.fonts.add(loaded);
      await document.fonts.ready;
    } catch {
      // Monospace fallback remains active
    }
  }

  render(packed: Uint8Array, opts: RenderOptions): void {
    this.lastFrame = packed;
    const ctx = this.ctx;
    const W = this.canvas.width;
    const H = this.canvas.height;

    if (opts.powerState === "off") {
      ctx.fillStyle = "#000000";
      ctx.fillRect(0, 0, W, H);
      const p = Math.min(1, opts.powerAnimProgress ?? 1);
      if (p < 1) {
        // Classic horizontal CRT beam collapse into centre phosphor spot
        const lineW = Math.max(6, W * (1 - p * 0.96));
        const lineH = Math.max(3, H * Math.max(0.008, (1 - p) * 0.25));
        ctx.fillStyle = `rgba(220, 245, 255, ${1 - p * 0.6})`;
        ctx.fillRect((W - lineW) / 2, (H - lineH) / 2, lineW, lineH);
      }
      return;
    }

    if (opts.powerState === "static") {
      this.drawRfStatic();
      return;
    }

    const clut =
      opts.paletteState && opts.paletteState.clut.length === 32
        ? opts.paletteState.clut
        : DEFAULT_PALETTE_32;
    const screenBgIdx = (opts.paletteState?.screenColour ?? 0) & 0x1f;
    const rowCols = opts.paletteState?.rowColours;

    const showVideoUnderlay = opts.mixMode || opts.boxedPageMode;
    if (showVideoUnderlay) {
      this.drawInVisionTestCard();
    } else {
      ctx.fillStyle = clut[screenBgIdx] || "#000000";
      ctx.fillRect(0, 0, W, H);
      if (rowCols && rowCols.length >= ROWS) {
        for (let r = 0; r < ROWS; r++) {
          const rc = rowCols[r] & 0x1f;
          if (rc !== screenBgIdx) {
            ctx.fillStyle = clut[rc] || "#000000";
            ctx.fillRect(0, r * CELL_H, W, CELL_H);
          }
        }
      }
    }

    // Pass 1: Cell backgrounds
    for (let row = 0; row < ROWS; row++) {
      const y = row * CELL_H;
      const defaultRowBg = rowCols ? rowCols[row] & 0x1f : 0;
      for (let col = 0; col < COLS; col++) {
        const off = (row * COLS + col) * CELL_STRIDE;
        const bg = packed[off + 2] & 0x1f;
        const flags = packed[off + 3];
        const isBoxed = (flags & FLAG_BOXED) !== 0;
        const bgCss = clut[bg] || "#000000";

        if (opts.boxedPageMode && !opts.mixMode) {
          if (isBoxed || row === 24) {
            ctx.fillStyle = bg === 0 ? "rgba(0, 0, 0, 0.86)" : bgCss;
            ctx.fillRect(col * CELL_W, y, CELL_W, CELL_H);
          }
        } else if (opts.mixMode) {
          if (bg !== 0 && bg !== 8) {
            ctx.fillStyle = bgCss + "bf";
            ctx.fillRect(col * CELL_W, y, CELL_W, CELL_H);
          }
        } else if (bg !== defaultRowBg) {
          ctx.fillStyle = bgCss;
          ctx.fillRect(col * CELL_W, y, CELL_W, CELL_H);
        }
      }
    }

    // Pass 2: Foreground sixel mosaics & Bedstead glyphs
    ctx.textBaseline = "top";
    ctx.textAlign = "left";
    ctx.font = '26px "Bedstead", monospace';

    for (let row = 0; row < ROWS; row++) {
      const y = row * CELL_H;
      for (let col = 0; col < COLS; col++) {
        const off = (row * COLS + col) * CELL_STRIDE;
        const rawByte = packed[off];
        const fg = packed[off + 1] & 0x1f;
        const flags = packed[off + 3];
        const sixelMask = packed[off + 4];
        const dhPart = packed[off + 5];
        const unicode = packed[off + 6] | (packed[off + 7] << 8);
        const fgCss = clut[fg] || "#ffffff";

        if (opts.boxedPageMode && !opts.mixMode && row > 0 && row < 24) {
          if ((flags & FLAG_BOXED) === 0) {
            continue;
          }
        }

        if ((flags & FLAG_FLASH) !== 0 && !opts.flashVisible) {
          continue;
        }

        const x = col * CELL_W;

        if ((flags & FLAG_MOSAIC) !== 0) {
          if (sixelMask === 0) {
            continue;
          }
          this.drawMosaicCell(
            x,
            y,
            fgCss,
            sixelMask,
            (flags & FLAG_SEPARATED) !== 0,
            dhPart,
          );
        } else if (rawByte > 0x20 && unicode > 0x0020) {
          const ch = String.fromCharCode(unicode);
          if (opts.mixMode) {
            ctx.fillStyle = "rgba(0, 0, 0, 0.78)";
            if (dhPart === 0 && rawByte !== 0x60) {
              ctx.fillText(ch, x + 4, y + 5);
            }
          }
          ctx.fillStyle = fgCss;

          if (dhPart === 0) {
            if (rawByte === 0x60) {
              ctx.fillRect(x, y + Math.floor(CELL_H / 2) - 2, CELL_W, 3);
            } else {
              ctx.fillText(ch, x + 2, y + 3);
            }
          } else {
            ctx.save();
            ctx.beginPath();
            ctx.rect(x, y, CELL_W, CELL_H);
            ctx.clip();
            const originY = dhPart === 1 ? y : y - CELL_H;
            ctx.translate(x + 2, originY + 5);
            ctx.scale(1, 2);
            ctx.fillText(ch, 0, 0);
            ctx.restore();
          }
        }
      }
    }

    if (opts.channelOsd) {
      ctx.save();
      ctx.fillStyle = "rgba(0, 0, 0, 0.82)";
      ctx.fillRect(W - 310, 42, 286, 40);
      ctx.strokeStyle = "#18ee2a";
      ctx.lineWidth = 2;
      ctx.strokeRect(W - 310, 42, 286, 40);
      ctx.font = '22px "Bedstead", monospace';
      ctx.fillStyle = "#18ee2a";
      ctx.textBaseline = "middle";
      ctx.textAlign = "right";
      ctx.fillText(opts.channelOsd, W - 36, 62);
      ctx.restore();
    }
  }

  private drawRfStatic(): void {
    const w = this.noiseCanvas.width;
    const h = this.noiseCanvas.height;
    const img = this.noiseCtx.createImageData(w, h);
    const buf = img.data;
    for (let i = 0; i < buf.length; i += 4) {
      const v = (Math.random() * 235) | 0;
      buf[i] = v;
      buf[i + 1] = v;
      buf[i + 2] = Math.min(255, v + 12);
      buf[i + 3] = 255;
    }
    this.noiseCtx.putImageData(img, 0, 0);
    this.ctx.imageSmoothingEnabled = false;
    this.ctx.drawImage(this.noiseCanvas, 0, 0, this.canvas.width, this.canvas.height);
  }

  /** Authentic 1980s BBC1 In-Vision Test Card + live Europe/London studio clock for MIX / P150! */
  private drawInVisionTestCard(): void {
    const ctx = this.ctx;
    const W = this.canvas.width;
    const H = this.canvas.height;

    ctx.fillStyle = "#16191f";
    ctx.fillRect(0, 0, W, H);

    // Crosshatch PAL geometry grid
    ctx.strokeStyle = "rgba(180, 190, 205, 0.22)";
    ctx.lineWidth = 2;
    const step = 60;
    for (let gx = step; gx < W; gx += step) {
      ctx.beginPath();
      ctx.moveTo(gx, 0);
      ctx.lineTo(gx, H);
      ctx.stroke();
    }
    for (let gy = step; gy < H; gy += step) {
      ctx.beginPath();
      ctx.moveTo(0, gy);
      ctx.lineTo(W, gy);
      ctx.stroke();
    }

    // Top 75% EBU colour-bar band
    const ebu = ["#bfbfbf", "#bfbf00", "#00bfbf", "#00bf00", "#bf00bf", "#bf0000", "#0000bf"];
    const barW = W / ebu.length;
    ebu.forEach((c, idx) => {
      ctx.fillStyle = c + "44";
      ctx.fillRect(idx * barW, 60, barW + 1, 90);
    });

    // Central BBC1 circular studio clock
    const cx = W / 2;
    const cy = H / 2 - 10;
    const radius = 165;

    ctx.save();
    ctx.beginPath();
    ctx.arc(cx, cy, radius, 0, Math.PI * 2);
    ctx.fillStyle = "rgba(10, 26, 52, 0.85)";
    ctx.fill();
    ctx.lineWidth = 5;
    ctx.strokeStyle = "rgba(230, 200, 90, 0.7)";
    ctx.stroke();

    // 12 hour markers
    for (let i = 0; i < 12; i++) {
      const ang = (i * Math.PI) / 6;
      const rIn = i % 3 === 0 ? radius - 26 : radius - 16;
      ctx.beginPath();
      ctx.moveTo(cx + Math.sin(ang) * rIn, cy - Math.cos(ang) * rIn);
      ctx.lineTo(cx + Math.sin(ang) * (radius - 6), cy - Math.cos(ang) * (radius - 6));
      ctx.lineWidth = i % 3 === 0 ? 5 : 2.5;
      ctx.strokeStyle = "rgba(235, 210, 110, 0.82)";
      ctx.stroke();
    }

    // Compute Europe/London wall-clock hands
    const now = new Date();
    const ukStr = now.toLocaleTimeString("en-GB", {
      timeZone: "Europe/London",
      hour12: false,
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
    const [hhS, mmS, ssS] = ukStr.split(":");
    const hh = (parseInt(hhS, 10) || 0) % 12;
    const mm = parseInt(mmS, 10) || 0;
    const ss = (parseInt(ssS, 10) || 0) + now.getMilliseconds() / 1000;

    const hAng = ((hh + mm / 60) * Math.PI) / 6;
    const mAng = ((mm + ss / 60) * Math.PI) / 30;
    const sAng = (ss * Math.PI) / 30;

    // Hour hand
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.lineTo(cx + Math.sin(hAng) * 92, cy - Math.cos(hAng) * 92);
    ctx.lineWidth = 6;
    ctx.strokeStyle = "#e8edf5";
    ctx.stroke();

    // Minute hand
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.lineTo(cx + Math.sin(mAng) * 134, cy - Math.cos(mAng) * 134);
    ctx.lineWidth = 4;
    ctx.strokeStyle = "#e8edf5";
    ctx.stroke();

    // Sweeping second hand
    ctx.beginPath();
    ctx.moveTo(cx - Math.sin(sAng) * 24, cy + Math.cos(sAng) * 24);
    ctx.lineTo(cx + Math.sin(sAng) * 144, cy - Math.cos(sAng) * 144);
    ctx.lineWidth = 2;
    ctx.strokeStyle = "#ffd54f";
    ctx.stroke();

    ctx.beginPath();
    ctx.arc(cx, cy, 7, 0, Math.PI * 2);
    ctx.fillStyle = "#ffd54f";
    ctx.fill();

    // BBC 1 IN-VISION caption plate underneath clock
    ctx.fillStyle = "rgba(8, 12, 20, 0.85)";
    ctx.fillRect(cx - 145, cy + radius + 20, 290, 38);
    ctx.strokeStyle = "rgba(235, 210, 110, 0.65)";
    ctx.lineWidth = 2;
    ctx.strokeRect(cx - 145, cy + radius + 20, 290, 38);

    ctx.font = '24px "Bedstead", monospace';
    ctx.fillStyle = "#ffd54f";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("BBC 1  PAGES FROM CEEFAX", cx, cy + radius + 39);
    ctx.restore();
  }

  private drawMosaicCell(
    x: number,
    y: number,
    colour: string,
    mask: number,
    separated: boolean,
    dhPart: number,
  ): void {
    const ctx = this.ctx;
    ctx.fillStyle = colour;
    const subW = CELL_W / 2;
    const subH = CELL_H / 3;
    const inset = separated ? 2 : 0;

    if (dhPart === 0) {
      for (let sy = 0; sy < 3; sy++) {
        for (let sx = 0; sx < 2; sx++) {
          const bit = sy * 2 + sx;
          if ((mask & (1 << bit)) !== 0) {
            ctx.fillRect(
              x + sx * subW + inset,
              y + sy * subH + inset,
              subW - inset * 2,
              subH - inset * 2,
            );
          }
        }
      }
    } else {
      ctx.save();
      ctx.beginPath();
      ctx.rect(x, y, CELL_W, CELL_H);
      ctx.clip();
      const baseY = dhPart === 1 ? y : y - CELL_H;
      const dhSubH = subH * 2;
      for (let sy = 0; sy < 3; sy++) {
        for (let sx = 0; sx < 2; sx++) {
          const bit = sy * 2 + sx;
          if ((mask & (1 << bit)) !== 0) {
            ctx.fillRect(
              x + sx * subW + inset,
              baseY + sy * dhSubH + inset,
              subW - inset * 2,
              dhSubH - inset * 2,
            );
          }
        }
      }
      ctx.restore();
    }
  }

  hitTest(
    clientX: number,
    clientY: number,
  ): { kind: "fastext"; index: number } | { kind: "page"; page: string } | null {
    const rect = this.canvas.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) {
      return null;
    }
    const nx = (clientX - rect.left) / rect.width;
    const ny = (clientY - rect.top) / rect.height;
    const col = Math.floor(nx * COLS);
    const row = Math.floor(ny * ROWS);
    if (col < 0 || col >= COLS || row < 0 || row >= ROWS) {
      return null;
    }

    if (row === 24) {
      if (col < 9) return { kind: "fastext", index: 0 };
      if (col < 19) return { kind: "fastext", index: 1 };
      if (col < 29) return { kind: "fastext", index: 2 };
      return { kind: "fastext", index: 3 };
    }

    if (!this.lastFrame) {
      return null;
    }

    let line = "";
    for (let c = 0; c < COLS; c++) {
      const b = this.lastFrame[(row * COLS + c) * CELL_STRIDE];
      line += b >= 0x20 && b <= 0x7e ? String.fromCharCode(b) : " ";
    }
    const regex = /\b([1-8][0-9]{2})\b/g;
    let match: RegExpExecArray | null;
    while ((match = regex.exec(line)) !== null) {
      const start = match.index;
      const end = start + 3;
      if (col >= start - 1 && col <= end) {
        return { kind: "page", page: match[1] };
      }
    }
    return null;
  }
}
