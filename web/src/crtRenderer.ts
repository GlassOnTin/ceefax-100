/**
 * Mullard SAA5050 40x25 Level 1 Canvas Renderer.
 *
 * Consumes the 8,000-byte (`25 x 40 x 8`) packed screen array emitted by
 * `ceefax-wasm-core` and renders pixel-exact 2x3 contiguous/separated sixel
 * mosaics, double-height stretched rows, flash duty-cycle, and CC0 Bedstead
 * alphanumeric glyphs onto a 960x750 (4:3) framebuffer.
 */

export const COLS = 40;
export const ROWS = 25;
export const CELL_W = 24; // 40 * 24 = 960 px
export const CELL_H = 30; // 25 * 30 = 750 px (exact 4:3 = 960:720..750)
export const CELL_STRIDE = 8;

const FLAG_MOSAIC = 1 << 0;
const FLAG_SEPARATED = 1 << 1;
const FLAG_FLASH = 1 << 2;

const PALETTE: readonly string[] = [
  "#000000", // 0 Black
  "#ff1e1e", // 1 Red
  "#18ee2a", // 2 Green
  "#ffff19", // 3 Yellow
  "#1438ff", // 4 Blue
  "#ff24ff", // 5 Magenta
  "#00f2ff", // 6 Cyan
  "#ffffff", // 7 White
];

export class CrtRenderer {
  private readonly canvas: HTMLCanvasElement;
  private readonly ctx: CanvasRenderingContext2D;
  private lastFrame: Uint8Array | null = null;

  constructor(canvas: HTMLCanvasElement) {
    this.canvas = canvas;
    const ctx = canvas.getContext("2d", { alpha: false });
    if (!ctx) {
      throw new Error("2D canvas context unavailable");
    }
    this.ctx = ctx;
    this.ctx.imageSmoothingEnabled = false;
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
      // Fallback monospace remains usable if offline font load is blocked
    }
  }

  /** Render an 8,000-byte WASM frame (`flashVisible` implements ~1 Hz 3:1 SAA5050 flash). */
  render(packed: Uint8Array, flashVisible: boolean): void {
    this.lastFrame = packed;
    const ctx = this.ctx;

    ctx.fillStyle = PALETTE[0];
    ctx.fillRect(0, 0, this.canvas.width, this.canvas.height);

    // Pass 1: Cell backgrounds
    for (let row = 0; row < ROWS; row++) {
      const y = row * CELL_H;
      for (let col = 0; col < COLS; col++) {
        const off = (row * COLS + col) * CELL_STRIDE;
        const bg = packed[off + 2] & 0x07;
        if (bg !== 0) {
          ctx.fillStyle = PALETTE[bg];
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
        const fg = packed[off + 1] & 0x07;
        const flags = packed[off + 3];
        const sixelMask = packed[off + 4];
        const dhPart = packed[off + 5]; // 0 = Normal, 1 = Top, 2 = Bottom
        const unicode = packed[off + 6] | (packed[off + 7] << 8);

        if ((flags & FLAG_FLASH) !== 0 && !flashVisible) {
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
            PALETTE[fg],
            sixelMask,
            (flags & FLAG_SEPARATED) !== 0,
            dhPart,
          );
        } else if (rawByte > 0x20 && unicode > 0x0020) {
          const ch = String.fromCharCode(unicode);
          ctx.fillStyle = PALETTE[fg];

          if (dhPart === 0) {
            // Normal height
            if (rawByte === 0x60) {
              // Crisp horizontal divider bar for UK G0 0x60
              ctx.fillRect(x, y + Math.floor(CELL_H / 2) - 2, CELL_W, 3);
            } else {
              ctx.fillText(ch, x + 2, y + 3);
            }
          } else {
            // Double-height Top (1) or Bottom (2): clip to cell and stretch 2x vertically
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

    // 2 columns x 3 rows of sixels inside 24x30 cell -> each sixel is 12x10 px
    const subW = CELL_W / 2; // 12
    const subH = CELL_H / 3; // 10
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
      // Double-height mosaic cell spans 60px across two rows
      ctx.save();
      ctx.beginPath();
      ctx.rect(x, y, CELL_W, CELL_H);
      ctx.clip();
      const baseY = dhPart === 1 ? y : y - CELL_H;
      const dhSubH = subH * 2; // 20 px per sixel vertically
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

  /**
   * Hit-test a click on the canvas:
   * - Row 24 clicks trigger Fastext buttons 0..3!
   * - Body clicks on any 3-digit page number (`100`..`899`) return that 3-digit page!
   */
  hitTest(clientX: number, clientY: number): { kind: "fastext"; index: number } | { kind: "page"; page: string } | null {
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
      // Fastext slots: [0..8], [9..18], [19..28], [29..39]
      if (col < 9) return { kind: "fastext", index: 0 };
      if (col < 19) return { kind: "fastext", index: 1 };
      if (col < 29) return { kind: "fastext", index: 2 };
      return { kind: "fastext", index: 3 };
    }

    if (!this.lastFrame) {
      return null;
    }

    // Extract ASCII row text around clicked column to detect 3-digit page links (100..888)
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
