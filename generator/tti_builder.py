"""World System Teletext (ETS 300 706 Level 1) & VBIT2 .tti encoder/validator.

Enforces the Mullard SAA5050 40x25 character grid, spacing attribute cells
(0x00..0x1F escaped as ESC + 0x40..0x5F), double-height row pairing, UK G0
character mapping, and VBIT2 6-link Fastext directives.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
import re
import textwrap
from typing import Mapping, Sequence

COLS = 40
ROWS = 25  # Row 0 (header), Rows 1..23 (body), Row 24 (Fastext)
ESC = "\x1b"


class TTIValidationError(ValueError):
    """Raised when a .tti page or row violates Level 1 or VBIT2 rules."""


class Ctrl(IntEnum):
    """ETS 300 706 Level 1 spacing control codes (0x00..0x1F)."""

    ALPHA_BLACK = 0x00
    ALPHA_RED = 0x01
    ALPHA_GREEN = 0x02
    ALPHA_YELLOW = 0x03
    ALPHA_BLUE = 0x04
    ALPHA_MAGENTA = 0x05
    ALPHA_CYAN = 0x06
    ALPHA_WHITE = 0x07

    FLASH = 0x08
    STEADY = 0x09
    END_BOX = 0x0A
    START_BOX = 0x0B
    NORMAL_SIZE = 0x0C
    DOUBLE_HEIGHT = 0x0D

    MOSAIC_BLACK = 0x10
    MOSAIC_RED = 0x11
    MOSAIC_GREEN = 0x12
    MOSAIC_YELLOW = 0x13
    MOSAIC_BLUE = 0x14
    MOSAIC_MAGENTA = 0x15
    MOSAIC_CYAN = 0x16
    MOSAIC_WHITE = 0x17

    CONCEAL = 0x18
    CONTIGUOUS_MOSAICS = 0x19
    SEPARATED_MOSAICS = 0x1A
    BLACK_BACKGROUND = 0x1C
    NEW_BACKGROUND = 0x1D
    HOLD_MOSAICS = 0x1E
    RELEASE_MOSAICS = 0x1F


# UK National Option Character Subset (G0 UK, RE,0) conversions from Unicode
_UK_G0_SUBS: dict[str, str] = {
    "\u00a3": "#",   # £ -> 0x23 in UK SAA5050 G0 ROM
    "\u00bd": "\\",  # ½ -> 0x5C
    "\u00bc": "{",   # ¼ -> 0x7B
    "\u00be": "}",   # ¾ -> 0x7D
    "\u00f7": "~",   # ÷ -> 0x7E
    "\u2190": "[",   # ← -> 0x5B
    "\u2192": "]",   # → -> 0x5D
    "\u2191": "^",   # ↑ -> 0x5E
    "\u2014": "-",   # em-dash -> plain hyphen
    "\u2013": "-",   # en-dash -> plain hyphen
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2026": "...",
    "\u00a0": " ",
}


def esc(code: int | Ctrl) -> str:
    """Encode a 0x00..0x1F spacing attribute as ESC (0x1B) + (code + 0x40)."""
    val = int(code)
    if not (0x00 <= val <= 0x1F):
        raise TTIValidationError(f"Control code out of range 0x00..0x1F: 0x{val:02X}")
    return ESC + chr(val + 0x40)


def sixel_byte(
    tl: int = 0,
    tr: int = 0,
    ml: int = 0,
    mr: int = 0,
    bl: int = 0,
    br: int = 0,
) -> int:
    """Compute WST 2x3 mosaic byte (0x20..0x3F or 0x60..0x7F) from 6 subpixels."""
    return (
        0x20
        | ((1 if tl else 0) << 0)
        | ((1 if tr else 0) << 1)
        | ((1 if ml else 0) << 2)
        | ((1 if mr else 0) << 3)
        | ((1 if bl else 0) << 4)
        | ((1 if br else 0) << 6)
    )


def sixel_char(
    tl: int = 0,
    tr: int = 0,
    ml: int = 0,
    mr: int = 0,
    bl: int = 0,
    br: int = 0,
) -> str:
    """Return single ASCII character for a 2x3 WST mosaic cell."""
    return chr(sixel_byte(tl, tr, ml, mr, bl, br))


def bitmap_to_mosaics(subrows_3: Sequence[str], on_chars: str = "#1*X") -> str:
    """Convert 3 subpixel strings of even width 2*N into N mosaic characters."""
    if len(subrows_3) != 3:
        raise ValueError(f"Expected exactly 3 subpixel rows, got {len(subrows_3)}")
    widths = {len(r) for r in subrows_3}
    if len(widths) != 1:
        raise ValueError(f"Subpixel rows must have identical widths, got {widths}")
    width = next(iter(widths))
    if width % 2 != 0:
        raise ValueError(f"Subpixel width must be even (2 subpixels/cell), got {width}")

    out: list[str] = []
    r0, r1, r2 = subrows_3[0], subrows_3[1], subrows_3[2]
    for x in range(0, width, 2):
        out.append(
            sixel_char(
                tl=r0[x] in on_chars,
                tr=r0[x + 1] in on_chars,
                ml=r1[x] in on_chars,
                mr=r1[x + 1] in on_chars,
                bl=r2[x] in on_chars,
                br=r2[x + 1] in on_chars,
            )
        )
    return "".join(out)


def sanitize_teletext_text(text: str) -> str:
    """Map UK Unicode symbols to G0 equivalents and enforce plain 7-bit printable text."""
    out: list[str] = []
    for ch in text:
        if ch in _UK_G0_SUBS:
            out.append(_UK_G0_SUBS[ch])
        elif 0x20 <= ord(ch) <= 0x7E:
            out.append(ch)
        elif ch in ("\t", "\n", "\r"):
            out.append(" ")
        else:
            raise TTIValidationError(
                f"Forbidden non-Teletext character {ch!r} (U+{ord(ch):04X})"
            )
    return "".join(out)


def decode_tti_ol(payload: str, *, pad: bool = True) -> list[int]:
    """Decode an OL,<row>,<payload> string into 7-bit teletext cell bytes.

    Matches VBIT2 TTXLine::TTXLine while strictly rejecting >40 cell overflow,
    non-ASCII characters, unescaped control bytes, and malformed ESC sequences.
    """
    cells: list[int] = []
    i = 0
    n = len(payload)
    while i < n:
        code = ord(payload[i])
        if code > 0x7F:
            raise TTIValidationError(
                f"Non-7-bit byte 0x{code:02X} at payload index {i}"
            )
        if code == 0x1B:
            if i + 1 >= n:
                raise TTIValidationError("Dangling ESC (0x1B) at end of OL line")
            nxt = ord(payload[i + 1])
            if not (0x40 <= nxt <= 0x5F):
                raise TTIValidationError(
                    f"Invalid ESC follower 0x{nxt:02X} at index {i + 1} "
                    "(expected 0x40..0x5F)"
                )
            cells.append(nxt & 0x3F)
            i += 2
        elif code < 0x20:
            raise TTIValidationError(
                f"Unescaped control byte 0x{code:02X} at payload index {i}"
            )
        else:
            cells.append(code & 0x7F)
            i += 1

    if len(cells) > COLS:
        raise TTIValidationError(
            f"Decoded OL row is {len(cells)} cells wide (maximum {COLS})"
        )
    if pad and len(cells) < COLS:
        cells.extend([0x20] * (COLS - len(cells)))
    return cells


def encode_cells_to_ol(cells: Sequence[int]) -> str:
    """Encode a sequence of <= 40 7-bit teletext cell bytes into an OL payload."""
    if len(cells) > COLS:
        raise TTIValidationError(
            f"Cannot encode {len(cells)} cells into a {COLS}-column row"
        )
    padded = list(cells) + [0x20] * (COLS - len(cells))
    parts: list[str] = []
    for idx, b in enumerate(padded):
        if not (0x00 <= b <= 0x7F):
            raise TTIValidationError(f"Cell {idx} byte out of 7-bit range: 0x{b:02X}")
        if b < 0x20:
            parts.append(esc(b))
        else:
            parts.append(chr(b))
    return "".join(parts)


def pad_ol_payload(payload: str) -> str:
    """Validate an OL payload string and normalize/pad it to exactly 40 cells."""
    return encode_cells_to_ol(decode_tti_ol(payload, pad=True))


def wrap_ceefax_text(text: str, width: int = 38) -> list[str]:
    """Wrap plain copy to Ceefax column budget (default 38 cols after 1 colour cell)."""
    if not (1 <= width <= COLS):
        raise ValueError(f"Invalid wrap width {width}")
    clean = " ".join(sanitize_teletext_text(text).split())
    if not clean:
        return []
    return textwrap.wrap(
        clean,
        width=width,
        break_long_words=True,
        break_on_hyphens=False,
    )


def format_coloured_text_row(colour: Ctrl, text: str) -> str:
    """Place a single spacing colour attribute in column 0 followed by <=39 chars."""
    clean = sanitize_teletext_text(text)
    if len(clean) > COLS - 1:
        raise TTIValidationError(
            f"Text {clean!r} is {len(clean)} chars; max {COLS - 1} after 1 colour cell"
        )
    return pad_ol_payload(f"{esc(colour)}{clean}")


def format_banner_row(
    bg_colour: Ctrl,
    fg_colour: Ctrl,
    text: str,
    *,
    double_height: bool = False,
) -> str:
    """Build a full-width coloured background bar (ESC bg + ESC ] + ESC fg [+ ESC M])."""
    prefix = f"{esc(bg_colour)}{esc(Ctrl.NEW_BACKGROUND)}{esc(fg_colour)}"
    if double_height:
        prefix += esc(Ctrl.DOUBLE_HEIGHT)
    prefix_cells = len(decode_tti_ol(prefix, pad=False))
    clean = sanitize_teletext_text(text)
    budget = COLS - prefix_cells
    if len(clean) > budget:
        raise TTIValidationError(
            f"Banner text {clean!r} ({len(clean)} chars) exceeds {budget}-cell budget"
        )
    return pad_ol_payload(prefix + clean.ljust(budget))


def format_header_ol0(
    page: int,
    *,
    service: str = "CEEFAX 1",
    date_str: str = "Sun 06 Dec",
    clock_str: str = "16:05/42",
) -> str:
    """Format an authentic 40-column BBC Ceefax Row 0 header preview."""
    if not (0x100 <= page <= 0x8FE):
        raise TTIValidationError(f"Invalid display page number 0x{page:03X}")
    p_hex = f"{page:03X}"
    # Columns 0..7: decoder page slot ("  P100  ")
    # Columns 8..30: "CEEFAX 1 100 Sun 06 Dec" (23 chars)
    # Column 31: Alpha Yellow spacing control code
    # Columns 32..39: "16:05/42" (8 chars)
    left = f"  P{p_hex}  {service:<8s} {p_hex} {date_str:<10s}"
    if len(left) != 31 or len(clock_str) != 8:
        raise TTIValidationError(
            f"Header segments misaligned: left={len(left)} (want 31), "
            f"clock={len(clock_str)} (want 8)"
        )
    return pad_ol_payload(f"{left}{esc(Ctrl.ALPHA_YELLOW)}{clock_str}")


def format_fastext_ol24(
    red: str,
    green: str,
    yellow: str,
    cyan: str,
) -> str:
    """Build a 40-column Row 24 Fastext bar using Red, Green, Yellow, Cyan (0x06).

    Allocates 4 slots totaling 40 columns:
      [R(1) + 8] + [G(1) + 9] + [Y(1) + 9] + [C(1) + 10] = 40 cells.
    """
    specs = [
        (Ctrl.ALPHA_RED, sanitize_teletext_text(red), 8),
        (Ctrl.ALPHA_GREEN, sanitize_teletext_text(green), 9),
        (Ctrl.ALPHA_YELLOW, sanitize_teletext_text(yellow), 9),
        (Ctrl.ALPHA_CYAN, sanitize_teletext_text(cyan), 10),
    ]
    parts: list[str] = []
    for ctrl_code, label, width in specs:
        if len(label) > width:
            raise TTIValidationError(
                f"Fastext label {label!r} ({len(label)} chars) exceeds {width} cols"
            )
        parts.append(f"{esc(ctrl_code)}{label.ljust(width)}")
    return pad_ol_payload("".join(parts))


def bcd_subcode(index_1_based: int, total_subpages: int) -> str:
    """Compute ETS 300 706 Annex A.1 4-digit subcode ('0000' single, '0001'..'0079')."""
    if total_subpages <= 1:
        return "0000"
    if not (1 <= index_1_based <= 79):
        raise TTIValidationError(
            f"Carousel subpage index {index_1_based} outside standard 1..79 range"
        )
    tens = index_1_based // 10
    units = index_1_based % 10
    return f"00{tens}{units}"


def render_row_preview(cells: Sequence[int], *, reveal: bool = False) -> str:
    """Render 40 decoded teletext cells into a 40-char Unicode terminal preview."""
    padded = list(cells[:COLS]) + [0x20] * max(0, COLS - len(cells))
    out: list[str] = []
    mosaic = False
    concealed = False
    hold = False
    held_sixel = 0x20

    def _sixel_glyph(b: int) -> str:
        idx = (
            ((b >> 0) & 1)
            | (((b >> 1) & 1) << 1)
            | (((b >> 2) & 1) << 2)
            | (((b >> 3) & 1) << 3)
            | (((b >> 4) & 1) << 4)
            | (((b >> 6) & 1) << 5)
        )
        if idx == 0:
            return " "
        if idx == 63:
            return "\u2588"
        return chr(0x1FB00 + idx - 1)

    for b in padded:
        if b < 0x20:
            if b in (Ctrl.CONTIGUOUS_MOSAICS, Ctrl.SEPARATED_MOSAICS, Ctrl.NORMAL_SIZE, Ctrl.DOUBLE_HEIGHT):
                held_sixel = 0x20
            if b == Ctrl.HOLD_MOSAICS:
                hold = True
            elif b == Ctrl.RELEASE_MOSAICS:
                hold = False
            elif 0x00 <= b <= 0x07:
                mosaic = False
                concealed = False
                held_sixel = 0x20
            elif 0x10 <= b <= 0x17:
                mosaic = True
                concealed = False
            elif b == Ctrl.CONCEAL:
                concealed = True
            out.append(_sixel_glyph(held_sixel) if (hold and mosaic) else " ")
        elif concealed and not reveal:
            out.append(" ")
        elif mosaic and (0x20 <= b <= 0x3F or 0x60 <= b <= 0x7F):
            held_sixel = b
            out.append(_sixel_glyph(b))
        else:
            uk_map = {
                0x23: "\u00a3",
                0x5B: "\u2190",
                0x5C: "\u00bd",
                0x5D: "\u2192",
                0x5E: "\u2191",
                0x5F: "#",
                0x60: "\u2500",
                0x7B: "\u00bc",
                0x7C: "\u2016",
                0x7D: "\u00be",
                0x7E: "\u00f7",
                0x7F: "\u2588",
            }
            out.append(uk_map.get(b, chr(b)))
    return "".join(out)


@dataclass(frozen=True)
class FastextLinks:
    """Packet X/27/0 6-link Fastext specification (hex page numbers 0x100..0x8FF)."""

    red: int
    green: int
    yellow: int
    cyan: int
    link5: int = 0x8FF
    index: int = 0x100

    def to_tti_line(self) -> str:
        vals = (self.red, self.green, self.yellow, self.cyan, self.link5, self.index)
        for v in vals:
            if not (0x100 <= v <= 0x8FF):
                raise TTIValidationError(
                    f"Fastext link 0x{v:X} outside valid 0x100..0x8FF range"
                )
        return "FL," + ",".join(f"{v:03X}" for v in vals)


@dataclass
class SubpageSpec:
    """Single subpage within a VBIT2 .tti file."""

    rows: dict[int, str]
    fastext: FastextLinks
    cycle_seconds: int = 18
    cycle_mode: str = "T"  # 'T' timed seconds or 'C' magazine cycles
    page_status: int = 0x8000
    region: int = 0
    extra_packets: list[tuple[int, str]] = field(default_factory=list)  # e.g. (28, ...), (26, ...)


@dataclass
class PageSpec:
    """Complete teletext page (1 or more subpages) ready to serialize as .tti."""

    page_number: int  # BCD/hex page e.g. 0x100, 0x302, 0x401, 0x888
    description: str
    subpages: list[SubpageSpec]
    destination: str = "inserter"
    source_path: str | None = None


@dataclass
class ParsedSubpage:
    """Parsed & validated subpage extracted from a .tti file."""

    pn_raw: str
    page_number: int
    subpage_digits: int
    subcode: str
    page_status: int
    cycle_time: int
    cycle_mode: str
    region: int
    rows: dict[int, list[int]] = field(default_factory=dict)
    fastext: tuple[int, int, int, int, int, int] | None = None


@dataclass
class ParsedTTIPage:
    """Parsed & validated .tti document."""

    description: str | None
    destination: str | None
    source_path: str | None
    page_number: int
    subpages: list[ParsedSubpage]


def _validate_double_height_pairs(rows: Mapping[int, Sequence[int]], context: str) -> None:
    """Enforce SAA5050 Level 1 rule: row N with 0x0D stretches onto blank row N+1."""
    skip_until = -1
    for r in range(1, 25):
        if r <= skip_until:
            continue
        cells = rows.get(r)
        if not cells:
            continue
        has_dh = False
        dh_active = False
        dh_foreground_cols: list[int] = []
        for col, b in enumerate(cells):
            if b == Ctrl.DOUBLE_HEIGHT:
                has_dh = True
                dh_active = True
            elif b == Ctrl.NORMAL_SIZE:
                dh_active = False
            elif dh_active and b > 0x20:
                dh_foreground_cols.append(col)

        if has_dh:
            if r >= 23:
                raise TTIValidationError(
                    f"{context}: DOUBLE_HEIGHT (0x0D) on row {r} overflows body grid (max row 22)"
                )
            next_cells = rows.get(r + 1, [0x20] * COLS)
            if any(b == Ctrl.DOUBLE_HEIGHT for b in next_cells):
                raise TTIValidationError(
                    f"{context}: row {r + 1} immediately below double-height row {r} "
                    "cannot also declare DOUBLE_HEIGHT"
                )
            # Row r+1 may set matching background colour (e.g. ESC bg + ESC ])
            # or stay completely blank, but must not place printable glyphs > 0x20.
            offending = [
                (col, next_cells[col])
                for col in range(len(next_cells))
                if next_cells[col] > 0x20
            ]
            if offending:
                col0, byte0 = offending[0]
                raise TTIValidationError(
                    f"{context}: row {r + 1} beneath double-height row {r} contains "
                    f"printable byte 0x{byte0:02X} at column {col0}"
                )
            skip_until = r + 1


def build_tti(spec: PageSpec) -> str:
    """Compile a PageSpec into a validated VBIT2-compliant 7-bit ASCII .tti string."""
    if not (0x100 <= spec.page_number <= 0x8FE) or (spec.page_number & 0xFF) == 0xFF:
        raise TTIValidationError(
            f"Invalid display page number 0x{spec.page_number:03X}"
        )
    if not spec.subpages:
        raise TTIValidationError("PageSpec must contain at least one subpage")

    p_hex = f"{spec.page_number:03X}"
    sp_path = spec.source_path or f"P{p_hex}.tti"
    lines: list[str] = [
        f"DE,{sanitize_teletext_text(spec.description)}",
        f"DS,{sanitize_teletext_text(spec.destination)}",
        f"SP,{sanitize_teletext_text(sp_path)}",
    ]

    total = len(spec.subpages)
    for idx, sub in enumerate(spec.subpages, start=1):
        if not (1 <= sub.cycle_seconds <= 255):
            raise TTIValidationError(f"Invalid cycle_seconds {sub.cycle_seconds}")
        if sub.cycle_mode not in ("T", "C"):
            raise TTIValidationError(f"Invalid cycle_mode {sub.cycle_mode!r}")
        if not (sub.page_status & 0x8000):
            raise TTIValidationError(
                f"PS,0x{sub.page_status:04X} missing 0x8000 TRANSMITPAGE flag"
            )
        if not (0 <= sub.region <= 0xF):
            raise TTIValidationError(f"Invalid region {sub.region}")

        ss_digits = 0 if total == 1 else idx
        sc_str = bcd_subcode(idx, total)
        lines.append(f"PN,{p_hex}{ss_digits:02d}")
        lines.append(f"SC,{sc_str}")
        lines.append(f"PS,{sub.page_status:04X}")
        lines.append(f"CT,{sub.cycle_seconds},{sub.cycle_mode}")
        lines.append(f"RE,{sub.region:X}")

        decoded_map: dict[int, list[int]] = {}
        for row_num in sorted(sub.rows):
            if not (0 <= row_num < ROWS):
                raise TTIValidationError(f"Row number {row_num} outside 0..24")
            norm_payload = pad_ol_payload(sub.rows[row_num])
            decoded_map[row_num] = decode_tti_ol(norm_payload, pad=True)
            lines.append(f"OL,{row_num},{norm_payload}")

        _validate_double_height_pairs(decoded_map, f"P{p_hex} subpage {idx}")
        for pkt_num, pkt_payload in sub.extra_packets:
            if pkt_num not in (26, 28, 29):
                raise TTIValidationError(f"Unsupported extra packet OL,{pkt_num}")
            if len(pkt_payload) != COLS or any(not (0x40 <= ord(c) <= 0x7F) for c in pkt_payload):
                raise TTIValidationError(
                    f"OL,{pkt_num} must be 40 6-bit triplet chars (0x40..0x7F)"
                )
            lines.append(f"OL,{pkt_num},{pkt_payload}")
        lines.append(sub.fastext.to_tti_line())

    content = "\n".join(lines) + "\n"
    # Round-trip self-check against the VBIT2 parser rules before returning
    parse_and_validate_tti(content)
    return content


_HEX_RE = re.compile(r"^[0-9A-Fa-f]+$")


def parse_and_validate_tti(content: str, *, source_name: str = "<tti>") -> ParsedTTIPage:
    """Parse and strictly validate a VBIT2 .tti file string."""
    if not content:
        raise TTIValidationError(f"{source_name}: empty .tti content")

    for line_idx, ch in enumerate(content):
        if ord(ch) > 0x7F:
            raise TTIValidationError(
                f"{source_name}: non-7-bit character U+{ord(ch):04X} at char offset {line_idx}"
            )

    raw_lines = content.replace("\r\n", "\n").splitlines()
    description: str | None = None
    destination: str | None = None
    source_path: str | None = None
    default_ct = 15
    default_mode = "T"
    default_ps = 0x8000
    default_re = 0

    page_number: int | None = None
    subpages: list[ParsedSubpage] = []
    current: ParsedSubpage | None = None

    known_cmds = {"DE", "DS", "SP", "PN", "SC", "PS", "CT", "RE", "OL", "FL", "MS", "RD", "PF"}

    for lineno, line in enumerate(raw_lines, start=1):
        if not line:
            continue
        if "," not in line:
            raise TTIValidationError(
                f"{source_name}:{lineno}: malformed directive without comma: {line!r}"
            )
        cmd, rest = line.split(",", 1)
        if cmd not in known_cmds:
            raise TTIValidationError(
                f"{source_name}:{lineno}: unknown TTI directive {cmd!r}"
            )

        if cmd == "DE":
            description = rest
        elif cmd == "DS":
            destination = rest
        elif cmd == "SP":
            source_path = rest
        elif cmd == "CT":
            parts = rest.split(",")
            if len(parts) != 2 or not parts[0].isdigit() or parts[1] not in ("T", "C"):
                raise TTIValidationError(
                    f"{source_name}:{lineno}: invalid CT directive {line!r} (expected CT,<1..255>,<T|C>)"
                )
            ct_val = int(parts[0])
            if not (1 <= ct_val <= 255):
                raise TTIValidationError(
                    f"{source_name}:{lineno}: CT cycle time {ct_val} outside 1..255"
                )
            default_ct, default_mode = ct_val, parts[1]
            if current is not None:
                current.cycle_time = ct_val
                current.cycle_mode = parts[1]
        elif cmd == "PN":
            if len(rest) != 5 or not _HEX_RE.match(rest[:3]) or not rest[3:].isdigit():
                raise TTIValidationError(
                    f"{source_name}:{lineno}: PN must be 5-char mppss (e.g. PN,10000), got {line!r}"
                )
            mag = rest[0]
            if mag < "1" or mag > "8":
                raise TTIValidationError(
                    f"{source_name}:{lineno}: magazine {mag!r} must be 1..8"
                )
            p_num = int(rest[:3], 16)
            if (p_num & 0xFF) == 0xFF:
                raise TTIValidationError(
                    f"{source_name}:{lineno}: reserved page {rest[:3]} not allowed for display pages"
                )
            if page_number is None:
                page_number = p_num
            elif p_num != page_number:
                raise TTIValidationError(
                    f"{source_name}:{lineno}: mixed page numbers 0x{page_number:03X} and 0x{p_num:03X}"
                )
            current = ParsedSubpage(
                pn_raw=rest,
                page_number=p_num,
                subpage_digits=int(rest[3:], 10),
                subcode="0000",
                page_status=default_ps,
                cycle_time=default_ct,
                cycle_mode=default_mode,
                region=default_re,
            )
            subpages.append(current)
        elif cmd == "SC":
            if current is None:
                raise TTIValidationError(f"{source_name}:{lineno}: SC before PN")
            if len(rest) != 4 or not _HEX_RE.match(rest):
                raise TTIValidationError(
                    f"{source_name}:{lineno}: SC must be 4 hex digits, got {line!r}"
                )
            current.subcode = rest.upper()
        elif cmd == "PS":
            if not _HEX_RE.match(rest) or len(rest) > 4:
                raise TTIValidationError(
                    f"{source_name}:{lineno}: invalid PS hex mask {line!r}"
                )
            ps_val = int(rest, 16)
            if not (ps_val & 0x8000):
                raise TTIValidationError(
                    f"{source_name}:{lineno}: PS,{rest} lacks 0x8000 TRANSMITPAGE bit"
                )
            default_ps = ps_val
            if current is not None:
                current.page_status = ps_val
        elif cmd == "RE":
            if not _HEX_RE.match(rest) or len(rest) != 1:
                raise TTIValidationError(
                    f"{source_name}:{lineno}: RE must be single hex nibble 0..F, got {line!r}"
                )
            re_val = int(rest, 16)
            default_re = re_val
            if current is not None:
                current.region = re_val
        elif cmd == "OL":
            if current is None:
                raise TTIValidationError(f"{source_name}:{lineno}: OL before PN")
            if "," not in rest:
                raise TTIValidationError(
                    f"{source_name}:{lineno}: malformed OL line {line!r}"
                )
            row_str, payload = rest.split(",", 1)
            if not row_str.isdigit():
                raise TTIValidationError(
                    f"{source_name}:{lineno}: non-numeric OL row {row_str!r}"
                )
            row_num = int(row_str)
            if row_num in (26, 28, 29):
                if len(payload) != COLS or any(not (0x40 <= ord(c) <= 0x7F) for c in payload):
                    raise TTIValidationError(
                        f"{source_name}:{lineno} (OL,{row_num}): expected 40 6-bit triplet chars"
                    )
            elif 0 <= row_num < ROWS:
                try:
                    decoded = decode_tti_ol(payload, pad=True)
                except TTIValidationError as exc:
                    raise TTIValidationError(
                        f"{source_name}:{lineno} (OL,{row_num}): {exc}"
                    ) from exc
                current.rows[row_num] = decoded
            else:
                raise TTIValidationError(
                    f"{source_name}:{lineno}: OL row {row_num} outside supported 0..24 / 26 / 28 / 29 range"
                )
        elif cmd == "FL":
            if current is None:
                raise TTIValidationError(f"{source_name}:{lineno}: FL before PN")
            parts = rest.split(",")
            if len(parts) != 6:
                raise TTIValidationError(
                    f"{source_name}:{lineno}: VBIT2 FL requires exactly 6 hex links, got {len(parts)} in {line!r}"
                )
            links: list[int] = []
            for p_str in parts:
                if not _HEX_RE.match(p_str):
                    raise TTIValidationError(
                        f"{source_name}:{lineno}: non-hex Fastext link {p_str!r}"
                    )
                val = int(p_str, 16)
                if not (0x100 <= val <= 0x8FF):
                    raise TTIValidationError(
                        f"{source_name}:{lineno}: Fastext link 0x{val:X} out of 0x100..0x8FF range"
                    )
                links.append(val)
            current.fastext = (
                links[0],
                links[1],
                links[2],
                links[3],
                links[4],
                links[5],
            )

    if description is None or destination is None or source_path is None:
        raise TTIValidationError(
            f"{source_name}: missing required preamble directive(s) DE, DS, or SP"
        )
    if page_number is None or not subpages:
        raise TTIValidationError(f"{source_name}: no PN subpages defined")

    total_subs = len(subpages)
    for idx, sub in enumerate(subpages, start=1):
        expected_sc = bcd_subcode(idx, total_subs)
        if sub.subcode != expected_sc:
            raise TTIValidationError(
                f"{source_name}: subpage {idx}/{total_subs} has SC,{sub.subcode} "
                f"(expected SC,{expected_sc})"
            )
        if sub.fastext is None:
            raise TTIValidationError(
                f"{source_name}: subpage {idx} missing FL Fastext directive"
            )
        if 24 not in sub.rows:
            raise TTIValidationError(
                f"{source_name}: subpage {idx} missing OL,24 Fastext prompt row"
            )
        if not any(1 <= r <= 23 for r in sub.rows):
            raise TTIValidationError(
                f"{source_name}: subpage {idx} has no body rows (OL,1..OL,23)"
            )
        _validate_double_height_pairs(
            sub.rows, f"{source_name} P{page_number:03X}#{idx}"
        )

    return ParsedTTIPage(
        description=description,
        destination=destination,
        source_path=source_path,
        page_number=page_number,
        subpages=subpages,
    )


# Fixed 2-character temperature slot coordinates (row, start_col) on P401 UK Weather Map
# (11-region BBC Ceefax / Nathan Dane MIT separated-mosaic UK geometry).
P401_TEMP_SLOTS: dict[str, tuple[int, int]] = {
    "inverness": (3, 18),
    "aberdeen": (6, 19),
    "edinburgh": (9, 20),
    "belfast": (11, 11),
    "newcastle": (11, 21),
    "manchester": (14, 24),
    "stafford": (16, 22),
    "cambridge": (17, 27),
    "cardiff": (18, 21),
    "london": (20, 26),
    "exeter": (21, 18),
}


def inject_p401_temperatures(
    template_tti: str,
    temperatures_c: Mapping[str, int],
) -> str:
    """Inject integer Celsius values (-9..99) into P401's 6 fixed 2-col map slots."""
    unknown = set(temperatures_c) - set(P401_TEMP_SLOTS)
    if unknown:
        raise KeyError(f"Unknown P401 weather region(s): {sorted(unknown)}")

    out_lines: list[str] = []
    # Build lookup by row -> list of (col, formatted_2chars)
    row_patches: dict[int, list[tuple[int, str]]] = {}
    for region, temp in temperatures_c.items():
        if not (-9 <= temp <= 99):
            raise ValueError(
                f"Temperature {temp}C for {region} does not fit 2-char slot (-9..99)"
            )
        row, col = P401_TEMP_SLOTS[region]
        row_patches.setdefault(row, []).append((col, f"{temp:2d}"))

    for line in template_tti.replace("\r\n", "\n").splitlines():
        if line.startswith("OL,"):
            _, row_str, payload = line.split(",", 2)
            row_num = int(row_str)
            if row_num in row_patches:
                cells = decode_tti_ol(payload, pad=True)
                for col, two_chars in row_patches[row_num]:
                    cells[col] = ord(two_chars[0])
                    cells[col + 1] = ord(two_chars[1])
                line = f"OL,{row_num},{encode_cells_to_ol(cells)}"
        out_lines.append(line)

    rendered = "\n".join(out_lines) + "\n"
    parse_and_validate_tti(rendered, source_name="P401_injected")
    return rendered


def encode_vbit2_triplet_packet(dc: int, triplets_13: Sequence[int]) -> str:
    """Encode a 4-bit designation code + 13x18-bit triplets into a 40-char VBIT2 OL,26/28 payload."""
    if not (0 <= dc <= 15):
        raise ValueError(f"Invalid designation code {dc}")
    if len(triplets_13) != 13:
        raise ValueError(f"Expected 13 triplets, got {len(triplets_13)}")
    chars: list[str] = [chr(0x40 | dc)]
    for t in triplets_13:
        if not (0 <= t <= 0x3FFFF):
            raise ValueError(f"Triplet 0x{t:X} exceeds 18 bits")
        chars.append(chr(0x40 | (t & 0x3F)))
        chars.append(chr(0x40 | ((t >> 6) & 0x3F)))
        chars.append(chr(0x40 | ((t >> 12) & 0x3F)))
    return "".join(chars)


def build_x28_level25_packet(
    *,
    clut2_3_rgb12: Sequence[int] | None = None,
    default_screen_colour: int = 0,
    default_row_colour: int = 0,
    black_bg_substitution: bool = False,
    clut_remapping: int = 0,
) -> tuple[int, str]:
    """Build an `(28, payload)` Level 2.5 Packet X/28/0 defining CLUT 2..3 and screen/row colours."""
    default_c2_c3 = [
        0xF05, 0xF70, 0x0F7, 0xFFB, 0x0CA, 0x500, 0x652, 0xC77,
        0x333, 0xF77, 0x7F7, 0xFF7, 0x77F, 0xF7F, 0x7FF, 0xDDD,
    ]
    palette16 = list(clut2_3_rgb12) if clut2_3_rgb12 is not None else default_c2_c3
    if len(palette16) < 16:
        palette16 = palette16 + default_c2_c3[len(palette16) :]

    # Pack 234 bits (13 x 18-bit triplets), LSB-first:
    # bits 0..3 = Page Function 0 (LOP), bits 4..6 = Page Coding 0 (7-bit text)
    bits = [0] * 234

    def _put_bits(bit_offset: int, width: int, value: int) -> None:
        for i in range(width):
            bits[bit_offset + i] = (value >> i) & 1

    for idx, rgb12 in enumerate(palette16[:16]):
        r = (rgb12 >> 8) & 0x0F
        g = (rgb12 >> 4) & 0x0F
        b = rgb12 & 0x0F
        _put_bits(28 + idx * 12, 4, r)
        _put_bits(32 + idx * 12, 4, g)
        _put_bits(36 + idx * 12, 4, b)

    # Triplet 13 starts at bit 12 * 18 = 216:
    _put_bits(216 + 4, 5, default_screen_colour & 0x1F)
    _put_bits(216 + 9, 5, default_row_colour & 0x1F)
    _put_bits(216 + 14, 1, 1 if black_bg_substitution else 0)
    _put_bits(216 + 15, 3, clut_remapping & 0x07)

    triplets: list[int] = []
    for t_i in range(13):
        val = 0
        for b_i in range(18):
            val |= bits[t_i * 18 + b_i] << b_i
        triplets.append(val)

    return (28, encode_vbit2_triplet_packet(0, triplets))


def build_x26_packets(triplets: Sequence[int]) -> list[tuple[int, str]]:
    """Pack a list of X/26 enhancement triplets into sequential `(26, payload)` packets."""
    if not triplets:
        return []
    term = 63 | (0x1F << 6)  # Address 63, Mode 0x1F = Termination marker
    items = list(triplets) + [term]
    out: list[tuple[int, str]] = []
    dc = 0
    for start in range(0, len(items), 13):
        chunk = items[start : start + 13]
        while len(chunk) < 13:
            chunk.append(term)
        out.append((26, encode_vbit2_triplet_packet(dc, chunk)))
        dc += 1
        if dc > 15:
            break
    return out


def x26_set_row(row: int, col: int = 0) -> int:
    addr = 40 if row == 24 else (40 + row)
    return (addr & 0x3F) | (0x04 << 6) | ((col & 0x3F) << 11)


def x26_fg_colour(col: int, clut_idx: int) -> int:
    """Level 2.5 non-spacing foreground colour (0..31) from column `col` onward."""
    return (col & 0x3F) | (0x00 << 6) | ((clut_idx & 0x1F) << 11)


def x26_bg_colour(col: int, clut_idx: int) -> int:
    """Level 2.5 non-spacing background colour (0..31) from column `col` onward."""
    return (col & 0x3F) | (0x03 << 6) | ((clut_idx & 0x1F) << 11)


def x26_g2_char(col: int, g2_byte: int) -> int:
    return (col & 0x3F) | (0x0F << 6) | ((g2_byte & 0x7F) << 11)


def x26_diacritic_char(col: int, base_ascii: str, diacritic: int) -> int:
    return (col & 0x3F) | ((0x10 | (diacritic & 0x0F)) << 6) | ((ord(base_ascii[0]) & 0x7F) << 11)
