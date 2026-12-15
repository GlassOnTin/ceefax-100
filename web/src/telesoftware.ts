/**
 * Acorn BBC Micro Telesoftware decoder & CCITT-16 CRC verifier for Magazine 7 (P701).
 */

export interface TelesoftwarePayload {
  programName: string;
  programBytes: Uint8Array;
  sourceListing: string;
  declaredCrc: string;
  computedCrc: string;
  crcValid: boolean;
}

export function ccittCrc16(data: Uint8Array): number {
  let crc = 0x0000;
  for (const byte of data) {
    crc ^= byte << 8;
    for (let bit = 0; bit < 8; bit += 1) {
      crc = (crc & 0x8000) !== 0 ? ((crc << 1) ^ 0x1021) & 0xffff : (crc << 1) & 0xffff;
    }
  }
  return crc;
}

function stripTeletextEscapes(payload: string): string {
  let out = "";
  for (let i = 0; i < payload.length; i += 1) {
    if (payload.charCodeAt(i) === 0x1b) {
      i += 1;
      continue;
    }
    const ch = payload.charCodeAt(i);
    if (ch >= 0x20 && ch <= 0x7e) {
      out += payload[i];
    }
  }
  return out.trim();
}

export function extractTelesoftwarePayload(p701Tti: string): TelesoftwarePayload | null {
  let subpage = 0;
  const sourceLines: string[] = [];
  let hexPayload = "";
  let declaredCrc = "";
  let programName = "CEEFAX1";

  for (const rawLine of p701Tti.split(/\r?\n/)) {
    if (rawLine.startsWith("PN,")) {
      subpage += 1;
      continue;
    }
    if (!rawLine.startsWith("OL,")) continue;
    const first = rawLine.indexOf(",");
    const second = rawLine.indexOf(",", first + 1);
    const rowNum = Number(rawLine.slice(first + 1, second));
    const text = stripTeletextEscapes(rawLine.slice(second + 1));

    if (subpage === 1 && rowNum >= 6 && rowNum <= 14 && /^\d+\s/.test(text)) {
      sourceLines.push(text);
    } else if (subpage === 2) {
      const hdr = text.match(/^\|A([A-Z0-9]+)\|/);
      if (hdr) {
        programName = hdr[1];
      } else if (/^[0-9A-F]+$/.test(text)) {
        hexPayload += text;
      } else {
        const trailer = text.match(/\|Z\|CRC=([0-9A-F]{4})\|EOF\|/);
        if (trailer) {
          declaredCrc = trailer[1].toUpperCase();
        }
      }
    }
  }

  if (!hexPayload || hexPayload.length % 2 !== 0) {
    return null;
  }

  const bytes = new Uint8Array(hexPayload.length / 2);
  for (let i = 0; i < bytes.length; i += 1) {
    bytes[i] = parseInt(hexPayload.slice(i * 2, i * 2 + 2), 16);
  }
  const computedCrc = ccittCrc16(bytes).toString(16).toUpperCase().padStart(4, "0");

  return {
    programName,
    programBytes: bytes,
    sourceListing: sourceLines.join("\r\n") + (sourceLines.length ? "\r\n" : ""),
    declaredCrc,
    computedCrc,
    crcValid: declaredCrc === computedCrc,
  };
}
