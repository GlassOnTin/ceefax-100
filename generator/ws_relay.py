"""Zero-dependency `zxnet` / `nms-ceefax` compatible WebSocket VBI broadcast relay.

Streams `/pages/*.tti` over `ws://0.0.0.0:8765/ws/ceefax` using the exact JSON +
Hamming 8/4 (`X/27/0`) + Hamming 24/18 (`X/26`, `X/28`) wire protocol spoken by
`teletext-viewer` (`nmsceefax.co.uk`, `zxnet.co.uk`) and `ceefax-100` Channel 5!

Usage:
  python3 -m generator.ws_relay --port 8765 --pages-dir pages
"""

from __future__ import annotations

import argparse
import asyncio
import base64
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import struct

from generator.tti_builder import COLS, parse_and_validate_tti

HAMMING_8_4 = [
    0x15, 0x02, 0x49, 0x5E, 0x64, 0x73, 0x38, 0x2F,
    0xD0, 0xC7, 0x8C, 0x9B, 0xA1, 0xB6, 0xFD, 0xEA,
]

WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def hamming_24_18_encode(triplet: int) -> bytes:
    raw = 0

    def d_bit(idx1: int) -> int:
        return (triplet >> (idx1 - 1)) & 1

    raw |= d_bit(1) << 2
    for di, pos in zip(range(2, 5), range(5, 8)):
        raw |= d_bit(di) << (pos - 1)
    for di, pos in zip(range(5, 12), range(9, 16)):
        raw |= d_bit(di) << (pos - 1)
    for di, pos in zip(range(12, 19), range(17, 24)):
        raw |= d_bit(di) << (pos - 1)

    def bit(v: int, p1: int) -> int:
        return (v >> (p1 - 1)) & 1

    p1 = 1 ^ (
        bit(raw, 3) ^ bit(raw, 5) ^ bit(raw, 7) ^ bit(raw, 9) ^ bit(raw, 11)
        ^ bit(raw, 13) ^ bit(raw, 15) ^ bit(raw, 17) ^ bit(raw, 19) ^ bit(raw, 21) ^ bit(raw, 23)
    )
    p2 = 1 ^ (
        bit(raw, 3) ^ bit(raw, 6) ^ bit(raw, 7) ^ bit(raw, 10) ^ bit(raw, 11)
        ^ bit(raw, 14) ^ bit(raw, 15) ^ bit(raw, 18) ^ bit(raw, 19) ^ bit(raw, 22) ^ bit(raw, 23)
    )
    p3 = 1 ^ (
        bit(raw, 5) ^ bit(raw, 6) ^ bit(raw, 7) ^ bit(raw, 12) ^ bit(raw, 13)
        ^ bit(raw, 14) ^ bit(raw, 15) ^ bit(raw, 20) ^ bit(raw, 21) ^ bit(raw, 22) ^ bit(raw, 23)
    )
    p4 = 1 ^ (
        bit(raw, 9) ^ bit(raw, 10) ^ bit(raw, 11) ^ bit(raw, 12) ^ bit(raw, 13)
        ^ bit(raw, 14) ^ bit(raw, 15)
    )
    p5 = 1 ^ (
        bit(raw, 17) ^ bit(raw, 18) ^ bit(raw, 19) ^ bit(raw, 20) ^ bit(raw, 21)
        ^ bit(raw, 22) ^ bit(raw, 23)
    )
    raw |= p1 | (p2 << 1) | (p3 << 3) | (p4 << 7) | (p5 << 15)
    p6 = 1 ^ (bin(raw & 0x7FFFFF).count("1") & 1)
    raw |= p6 << 23
    return bytes([raw & 0xFF, (raw >> 8) & 0xFF, (raw >> 16) & 0xFF])


def encode_x27_0_packet(mag: int, links6: tuple[int, int, int, int, int, int]) -> bytes:
    out = bytearray(40)
    out[0] = HAMMING_8_4[0]  # DC = 0
    pos = 1
    mag_bits = mag & 0x07
    for lp in links6:
        link_mag = (lp >> 8) & 0x07
        m_rel = link_mag ^ mag_bits
        pu = lp & 0x0F
        pt = (lp >> 4) & 0x0F
        s1 = 0x0F
        s2 = ((m_rel & 1) << 3) | 0x07
        s3 = 0x0F
        s4 = ((m_rel & 6) << 1) | 0x03
        for nib in (pu, pt, s1, s2, s3, s4):
            out[pos] = HAMMING_8_4[nib & 0x0F]
            pos += 1
    out[37] = HAMMING_8_4[0x0F]  # display row 24 enabled
    out[38] = 0x00
    out[39] = 0x00
    return bytes(out)


def convert_vbit2_triplet_line_to_hamming(payload40: str) -> bytes:
    dc = ord(payload40[0]) & 0x0F
    out = bytearray([HAMMING_8_4[dc]])
    for i in range(13):
        base = 1 + i * 3
        t = (
            (ord(payload40[base]) & 0x3F)
            | ((ord(payload40[base + 1]) & 0x3F) << 6)
            | ((ord(payload40[base + 2]) & 0x3F) << 12)
        )
        out.extend(hamming_24_18_encode(t))
    return bytes(out)


def _ws_encode_text(text: str) -> bytes:
    data = text.encode("utf-8")
    n = len(data)
    if n < 126:
        return bytes([0x81, n]) + data
    if n < 65536:
        return bytes([0x81, 126]) + struct.pack("!H", n) + data
    return bytes([0x81, 127]) + struct.pack("!Q", n) + data


async def _ws_read_text(reader: asyncio.StreamReader) -> str | None:
    try:
        hdr = await reader.readexactly(2)
    except (asyncio.IncompleteReadError, ConnectionError):
        return None
    opcode = hdr[0] & 0x0F
    if opcode == 0x08:
        return None
    masked = (hdr[1] & 0x80) != 0
    length = hdr[1] & 0x7F
    if length == 126:
        length = struct.unpack("!H", await reader.readexactly(2))[0]
    elif length == 127:
        length = struct.unpack("!Q", await reader.readexactly(8))[0]
    mask_key = await reader.readexactly(4) if masked else b""
    payload = await reader.readexactly(length)
    if masked:
        payload = bytes(b ^ mask_key[i % 4] for i, b in enumerate(payload))
    return payload.decode("utf-8", errors="ignore")


class CarouselStore:
    def __init__(self, pages_dir: Path) -> None:
        self.pages_dir = pages_dir
        self.raw_files: dict[int, tuple[object, list[list[tuple[int, bytes]]]]] = {}
        self.sub_cursors: dict[int, int] = {}
        self.reload()

    def reload(self) -> None:
        loaded: dict[int, tuple[object, list[list[tuple[int, bytes]]]]] = {}
        for path in sorted(self.pages_dir.glob("P*.tti")):
            text = path.read_text(encoding="ascii")
            parsed = parse_and_validate_tti(text, source_name=path.name)
            # Extract any OL,26 / OL,28 lines per subpage
            sub_enh: list[list[tuple[int, bytes]]] = []
            cur_list: list[tuple[int, bytes]] = []
            seen_pn = 0
            for ln in text.splitlines():
                if ln.startswith("PN,"):
                    if seen_pn > 0:
                        sub_enh.append(cur_list)
                    cur_list = []
                    seen_pn += 1
                elif ln.startswith(("OL,26,", "OL,28,")):
                    _, r_s, pay = ln.split(",", 2)
                    cur_list.append((int(r_s), convert_vbit2_triplet_line_to_hamming(pay)))
            if seen_pn > 0:
                sub_enh.append(cur_list)
            loaded[parsed.page_number] = (parsed, sub_enh)
        self.raw_files = loaded


async def handle_ws_client(
    reader: asyncio.StreamReader,
    writer: asyncio.StreamWriter,
    store: CarouselStore,
) -> None:
    try:
        req_data = await reader.readuntil(b"\r\n\r\n")
    except Exception:
        writer.close()
        return

    headers: dict[str, str] = {}
    for line in req_data.decode("latin1", errors="ignore").splitlines()[1:]:
        if ":" in line:
            k, v = line.split(":", 1)
            headers[k.strip().lower()] = v.strip()

    ws_key = headers.get("sec-websocket-key")
    if not ws_key:
        writer.write(b"HTTP/1.1 426 Upgrade Required\r\nContent-Length: 0\r\n\r\n")
        await writer.drain()
        writer.close()
        return

    accept = base64.b64encode(
        hashlib.sha1((ws_key + WS_GUID).encode("ascii")).digest()
    ).decode("ascii")
    handshake = (
        "HTTP/1.1 101 Switching Protocols\r\n"
        "Upgrade: websocket\r\n"
        "Connection: Upgrade\r\n"
        f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
    )
    writer.write(handshake.encode("ascii"))
    await writer.drain()

    state = {"mag": 1, "page": 0x00, "hold": False, "dirty": True}

    async def send_json(obj: list) -> None:
        writer.write(_ws_encode_text(json.dumps(obj)))
        await writer.drain()

    await send_json(["apiver", 1])
    await send_json(["channelSettings", {}])

    async def recv_loop() -> None:
        while True:
            msg = await _ws_read_text(reader)
            if msg is None:
                break
            parts = msg.strip().split(",")
            cmd = parts[0] if parts else ""
            if cmd == "pagesearch" and len(parts) >= 5:
                slot = int(parts[1] or 0)
                if slot == 0:
                    m = int(parts[2] or 1)
                    state["mag"] = 8 if m == 0 else m
                    state["page"] = int(parts[3] or 0)
                    state["dirty"] = True
            elif cmd == "hold" and len(parts) >= 2:
                state["hold"] = parts[1].lower() == "true"

    recv_task = asyncio.create_task(recv_loop())
    tick_count = 0
    try:
        while not recv_task.done():
            await asyncio.sleep(0.25)
            tick_count += 1
            if tick_count % 20 == 0:
                store.reload()

            now = datetime.now(timezone.utc)
            clk8 = now.strftime("%H:%M/%S").encode("ascii")
            await send_json(["clock", 0, base64.b64encode(clk8).decode("ascii")])

            target_hex = (state["mag"] << 8) | (state["page"] & 0xFF)
            if not (state["dirty"] or (tick_count % 60 == 0 and not state["hold"])):
                continue

            entry = store.raw_files.get(target_hex)
            if not entry:
                continue
            parsed, sub_enh = entry
            sub_idx = store.sub_cursors.get(target_hex, 0) % len(parsed.subpages)
            if not state["dirty"] and not state["hold"] and len(parsed.subpages) > 1:
                sub_idx = (sub_idx + 1) % len(parsed.subpages)
            store.sub_cursors[target_hex] = sub_idx
            state["dirty"] = False

            sub = parsed.subpages[sub_idx]
            hdr40 = bytearray(sub.rows.get(0, [0x20] * COLS))
            hdr_tail = f"CEEFAX 1 {target_hex:03X} {now.strftime('%a %d %b')}\x03{now.strftime('%H:%M/%S')}"
            for i, ch in enumerate(hdr_tail.encode("latin1")[:32]):
                hdr40[8 + i] = ch

            mag_wire = 0 if state["mag"] == 8 else state["mag"]
            await send_json(
                [
                    "header",
                    0,
                    base64.b64encode(bytes(hdr40)).decode("ascii"),
                    True,
                    0x8000,
                    mag_wire,
                    int(sub.subcode, 16),
                    state["page"] & 0xFF,
                ]
            )
            if sub.fastext:
                x27 = encode_x27_0_packet(state["mag"], sub.fastext)
                await send_json(["row", 0, mag_wire, 27, base64.b64encode(x27).decode("ascii")])

            for pkt_n, pkt_bytes in (sub_enh[sub_idx] if sub_idx < len(sub_enh) else []):
                await send_json(["row", 0, mag_wire, pkt_n, base64.b64encode(pkt_bytes).decode("ascii")])

            for r_num in range(1, 25):
                row_bytes = bytes(sub.rows.get(r_num, [0x20] * COLS))
                await send_json(["row", 0, mag_wire, r_num, base64.b64encode(row_bytes).decode("ascii")])
    except ConnectionError:
        pass
    finally:
        recv_task.cancel()
        writer.close()


async def serve_relay(host: str, port: int, pages_dir: Path) -> None:
    store = CarouselStore(pages_dir)
    server = await asyncio.start_server(
        lambda r, w: handle_ws_client(r, w, store), host, port
    )
    print(f"Ceefax WebSocket VBI relay listening on ws://{host}:{port}/ws/ceefax ({len(store.raw_files)} pages)")
    async with server:
        await server.serve_forever()


def main() -> int:
    p = argparse.ArgumentParser(description="Run Ceefax VBI WebSocket relay")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--pages-dir", type=Path, default=Path(__file__).resolve().parents[1] / "pages")
    args = p.parse_args()
    asyncio.run(serve_relay(args.host, args.port, args.pages_dir))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
