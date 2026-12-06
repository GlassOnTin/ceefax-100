/**
 * Live `zxnet` / `nms-ceefax` / `vbit2` WebSocket VBI Broadcast Tuner.
 *
 * Speaks the exact comma-delimited command + JSON array frame protocol used by
 * `nmsceefax.co.uk`, `zxnet.co.uk` (`teefax`, `chunkytext`), and our included
 * `python3 -m generator.ws_relay` server, piping live broadcast rows and
 * Hamming-encoded X/26, X/27, X/28, X/29 packets straight into `CeefaxEngine`.
 */

import type { CeefaxEngine } from "./wasm-pkg/ceefax_wasm_core.js";

export interface TvChannelPreset {
  number: number;
  name: string;
  mode: "local-wasm" | "websocket";
  wsUrl?: string;
  serviceIdB64?: string;
}

export const TV_CHANNELS: readonly TvChannelPreset[] = [
  {
    number: 1,
    name: "CH1 CEEFAX 100 (8085)",
    mode: "local-wasm",
  },
  {
    number: 2,
    name: "CH2 NMS CEEFAX (WS)",
    mode: "websocket",
    wsUrl: "wss://internal.nathanmediaservices.co.uk/websockets/ceefax",
    serviceIdB64:
      "WyJubXMtY2VlZmF4IiwiaW50ZXJuYWwubmF0aGFubWVkaWFzZXJ2aWNlcy5jby51ayIsIi93ZWJzb2NrZXRzL2NlZWZheCJd",
  },
  {
    number: 3,
    name: "CH3 TEEFAX LIVE (WS)",
    mode: "websocket",
    wsUrl: "wss://zxnet.co.uk/ws/teefax",
    serviceIdB64: "WyJ0ZWVmYXgiLCJ6eG5ldC5jby51ayIsIi93cy90ZWVmYXgiXQ==",
  },
  {
    number: 4,
    name: "CH4 CHUNKYTEXT (WS)",
    mode: "websocket",
    wsUrl: "wss://zxnet.co.uk/ws/chunkytext",
    serviceIdB64: "WyJjaHVua3l0ZXh0IiwienhuZXQuY28udWsiLCIvd3MvY2h1bmt5dGV4dCJd",
  },
  {
    number: 5,
    name: "CH5 LOCAL VBIT2 (:8765)",
    mode: "websocket",
    wsUrl: "ws://127.0.0.1:8765/ws/ceefax",
    serviceIdB64: btoa(JSON.stringify(["ceefax-100", "127.0.0.1:8765", "/ws/ceefax"])),
  },
];

function decodeB64Bytes(b64: string): Uint8Array {
  const bin = atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) {
    out[i] = bin.charCodeAt(i) & 0xff;
  }
  return out;
}

export class WebSocketTeletextTuner {
  private ws: WebSocket | null = null;
  private keepaliveTimer: number | null = null;
  private engine: CeefaxEngine;
  private onStatus: (msg: string) => void;
  private onPageLocked: (pageHex: string, boxedMode: boolean) => void;

  private targetMag = 1;
  private targetPageByte = 0x00;
  public searching = false;
  public hold = false;
  private row0Buffer = new Uint8Array(40).fill(0x20);
  private rollingHeaderPage = "100";

  constructor(
    engine: CeefaxEngine,
    onStatus: (msg: string) => void,
    onPageLocked: (pageHex: string, boxedMode: boolean) => void,
  ) {
    this.engine = engine;
    this.onStatus = onStatus;
    this.onPageLocked = onPageLocked;
  }

  connect(preset: TvChannelPreset, initialPageHex = "100"): void {
    this.disconnect();
    if (!preset.wsUrl || !preset.serviceIdB64) {
      return;
    }

    this.setTargetFromHex(initialPageHex);
    this.searching = true;
    this.engine.wsBeginPage(parseInt(initialPageHex, 16) || 0x100, 0x8000, true);
    this.onStatus(`Connecting live VBI stream: ${preset.name}...`);

    try {
      const sock = new WebSocket(preset.wsUrl);
      this.ws = sock;

      sock.onopen = () => {
        if (this.ws !== sock) return;
        // Note: zxnet / nmsceefax server expects comma-joined array strings!
        sock.send(["service", preset.serviceIdB64].toString());
        sock.send(["ttx", true].toString());
        this.sendPageSearch();
        this.onStatus(`Live VBI stream locked: ${preset.name}`);

        this.keepaliveTimer = window.setInterval(() => {
          if (sock.readyState === WebSocket.OPEN) {
            sock.send(["keepalive"].toString());
          }
        }, 5000);
      };

      sock.onmessage = (ev) => {
        if (this.ws !== sock || typeof ev.data !== "string") return;
        this.handleMessage(ev.data);
      };

      sock.onerror = () => {
        if (this.ws !== sock) return;
        this.onStatus(`Stream unreachable (${preset.name}); check relay or switch to CH1.`);
      };

      sock.onclose = () => {
        if (this.ws !== sock) return;
        this.clearTimers();
      };
    } catch (err) {
      this.onStatus(`WebSocket error: ${(err as Error).message}`);
    }
  }

  disconnect(): void {
    this.clearTimers();
    if (this.ws) {
      this.ws.onclose = null;
      this.ws.onmessage = null;
      this.ws.close();
      this.ws = null;
    }
  }

  private clearTimers(): void {
    if (this.keepaliveTimer !== null) {
      clearInterval(this.keepaliveTimer);
      this.keepaliveTimer = null;
    }
  }

  private setTargetFromHex(pageHex: string): void {
    const clean = pageHex.toUpperCase();
    const num = parseInt(clean, 16) || 0x100;
    const m = (num >> 8) & 0x07;
    this.targetMag = m; // Note: Magazine 8 is 0 on the wire!
    this.targetPageByte = num & 0xff;
  }

  requestPage(pageHex: string): void {
    if (pageHex === "8FF" || pageHex === "000") return;
    this.setTargetFromHex(pageHex);
    this.searching = true;
    this.hold = false;
    this.sendPageSearch();
  }

  toggleHold(): boolean {
    this.hold = !this.hold;
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(["hold", this.hold].toString());
    }
    return this.hold;
  }

  private sendPageSearch(): void {
    if (!this.ws || this.ws.readyState !== WebSocket.OPEN) return;
    this.ws.send(
      [
        "pagesearch",
        0,
        this.targetMag,
        this.targetPageByte,
        0x3f7f,
        true,
        this.hold,
        false,
      ].toString(),
    );
  }

  getTargetPageHex(): string {
    const m = this.targetMag === 0 ? 8 : this.targetMag;
    return ((m << 8) | this.targetPageByte).toString(16).toUpperCase().padStart(3, "0");
  }

  getRollingPageLabel(): string {
    return this.rollingHeaderPage;
  }

  private handleMessage(rawJson: string): void {
    let msg: unknown[];
    try {
      msg = JSON.parse(rawJson) as unknown[];
    } catch {
      return;
    }
    const cmd = msg[0];
    const slot = msg[1];

    if (cmd === "apiver") {
      this.ws?.send(["apiver", 1].toString());
      return;
    }

    if (cmd === "clock" && slot === 0 && typeof msg[2] === "string") {
      const clk = decodeB64Bytes(msg[2]);
      for (let i = 0; i < Math.min(8, clk.length); i++) {
        this.row0Buffer[32 + i] = clk[i] & 0x7f;
      }
      this.engine.wsIngestPacket(this.targetMag, 0, this.row0Buffer);
      return;
    }

    if (cmd === "header" && slot === 0 && typeof msg[2] === "string") {
      const hdr = decodeB64Bytes(msg[2]);
      const controlCodes = Number(msg[4] || 0);
      const pktMag = Number(msg[5] || 0);
      const pktPage = Number(msg[7] || 0);

      const dispMag = pktMag === 0 ? 8 : pktMag;
      this.rollingHeaderPage = ((dispMag << 8) | (pktPage & 0xff))
        .toString(16)
        .toUpperCase()
        .padStart(3, "0");

      const matched = pktMag === this.targetMag && pktPage === this.targetPageByte;
      if (matched) {
        for (let i = 8; i < Math.min(40, hdr.length); i++) {
          this.row0Buffer[i] = hdr[i] & 0x7f;
        }
        const erase = this.searching || (controlCodes & 0x0001) !== 0 || true;
        const pageHexNum = (dispMag << 8) | (pktPage & 0xff);
        // Map VBIT2/WST C5 Newsflash / C6 Subtitle flags to boxed cutout
        const statusMask = 0x8000 | ((controlCodes & 0x0006) ? 0x0010 : 0x0000);
        this.engine.wsBeginPage(pageHexNum, statusMask, erase);
        this.engine.wsIngestPacket(pktMag, 0, this.row0Buffer);
        this.searching = false;
        this.onPageLocked(
          pageHexNum.toString(16).toUpperCase().padStart(3, "0"),
          (statusMask & 0x0030) !== 0,
        );
      } else {
        // Update live clock bytes on Row 0 even from passing headers
        for (let i = 32; i < Math.min(40, hdr.length); i++) {
          this.row0Buffer[i] = hdr[i] & 0x7f;
        }
        this.engine.wsIngestPacket(this.targetMag, 0, this.row0Buffer);
      }
      return;
    }

    if (cmd === "row" && slot === 0 && typeof msg[4] === "string") {
      const pktMag = Number(msg[2] || 0);
      const pktNum = Number(msg[3] || 0);
      const bytes = decodeB64Bytes(msg[4]);
      if (bytes.length >= 40) {
        this.engine.wsIngestPacket(pktMag, pktNum, bytes);
      }
    }
  }
}
