//! ETS 300 706 Level 1 / Mullard SAA5050 character & attribute state machine.
//!
//! Decodes a 25x40 7-bit teletext page grid into a flat 25x40 cell buffer with
//! authentic spacing attributes, Set-At / Set-After timing, 2x3 contiguous and
//! separated sixel mosaics, blast-through uppercase alpha, conceal/reveal, flash,
//! hold-mosaics, UK G0 National Option character mapping, and double-height row pairs.

use crate::tti_parser::{COLS, ROWS};
use serde::{Deserialize, Serialize};

pub const CELL_STRIDE: usize = 8;
pub const PACKED_FRAME_BYTES: usize = ROWS * COLS * CELL_STRIDE; // 8,000 bytes

pub const FLAG_MOSAIC: u8 = 1 << 0;
pub const FLAG_SEPARATED: u8 = 1 << 1;
pub const FLAG_FLASH: u8 = 1 << 2;
pub const FLAG_CONCEAL: u8 = 1 << 3;
pub const FLAG_BOXED: u8 = 1 << 4;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum DhPart {
    Normal = 0,
    Top = 1,
    Bottom = 2,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub struct DecodedCell {
    /// Effective 7-bit character or space (`0x20`..=`0x7F`).
    pub raw_byte: u8,
    /// Foreground colour index `0..=7` (Black, Red, Green, Yellow, Blue, Magenta, Cyan, White).
    pub fg: u8,
    /// Background colour index `0..=7`.
    pub bg: u8,
    /// Bitflags: `FLAG_MOSAIC`, `FLAG_SEPARATED`, `FLAG_FLASH`, `FLAG_CONCEAL`.
    pub flags: u8,
    /// 6-bit sixel mask (`b0..b5`) when `FLAG_MOSAIC` is set, else `0`.
    pub sixel_mask: u8,
    /// Normal (`0`), Double-Height Top (`1`), or Double-Height Bottom (`2`).
    pub dh_part: DhPart,
    /// Mapped UK G0 (`RE,0`) Unicode BMP codepoint for alphanumeric rendering.
    pub unicode: u16,
}

impl Default for DecodedCell {
    fn default() -> Self {
        Self {
            raw_byte: 0x20,
            fg: 7,
            bg: 0,
            flags: 0,
            sixel_mask: 0,
            dh_part: DhPart::Normal,
            unicode: 0x0020,
        }
    }
}

/// Convert a WST mosaic byte (`0x20..=0x3F` or `0x60..=0x7F`) into a 6-bit sixel mask.
#[inline]
pub fn byte_to_sixel_mask(b: u8) -> u8 {
    (b & 0x01)
        | (((b >> 1) & 0x01) << 1)
        | (((b >> 2) & 0x01) << 2)
        | (((b >> 3) & 0x01) << 3)
        | (((b >> 4) & 0x01) << 4)
        | (((b >> 6) & 0x01) << 5)
}

/// Map a 7-bit character (`0x20..=0x7F`) through the UK G0 National Option table (`RE,0`).
#[inline]
pub fn map_uk_g0_unicode(b: u8) -> u16 {
    match b {
        0x23 => 0x00A3, // £
        0x5B => 0x2190, // ←
        0x5C => 0x00BD, // ½
        0x5D => 0x2192, // →
        0x5E => 0x2191, // ↑
        0x5F => 0x0023, // #
        0x60 => 0x2014, // — (horizontal rule)
        0x7B => 0x00BC, // ¼
        0x7C => 0x2016, // ‖
        0x7D => 0x00BE, // ¾
        0x7E => 0x00F7, // ÷
        0x7F => 0x25A0, // ■
        other if (0x20..=0x7E).contains(&other) => other as u16,
        _ => 0x0020,
    }
}

/// Decode a single 40-byte teletext row under SAA5050 Level 1 rules.
/// Returns `(cells, row_used_double_height)`.
pub fn decode_single_row(raw: &[u8; COLS], reveal: bool) -> ([DecodedCell; COLS], bool) {
    let mut out = [DecodedCell::default(); COLS];

    // Row start defaults per ETS 300 706 §12.2
    let mut fg: u8 = 7; // White
    let mut bg: u8 = 0; // Black
    let mut mosaic = false;
    let mut separated = false;
    let mut flash = false;
    let mut conceal = false;
    let mut boxed = false;
    let mut double_height = false;
    let mut hold_mosaics = false;
    let mut held_mosaic_byte: u8 = 0x20;
    let mut held_mosaic_separated = false;
    let mut used_dh = false;

    for col in 0..COLS {
        let b = raw[col] & 0x7F;

        if b < 0x20 {
            // --- SET-AT attributes take effect on THIS spacing cell ---
            match b {
                0x09 => flash = false, // Steady (Set-At)
                0x0A => boxed = false, // End Box (Set-At)
                0x0C => {
                    // Normal Size (Set-At)
                    if double_height {
                        held_mosaic_byte = 0x20;
                    }
                    double_height = false;
                }
                0x18 => conceal = true,   // Conceal (Set-At)
                0x19 => separated = false, // Contiguous Mosaics (Set-At)
                0x1A => separated = true,  // Separated Mosaics (Set-At)
                0x1C => bg = 0,            // Black Background (Set-At)
                0x1D => bg = fg,           // New Background (Set-At)
                0x1E => hold_mosaics = true, // Hold Mosaics (Set-At)
                _ => {}
            }

            // Render this spacing control cell (either empty space or held mosaic)
            let dh_part = if double_height {
                DhPart::Top
            } else {
                DhPart::Normal
            };
            let hidden = conceal && !reveal;

            if hold_mosaics && !hidden && held_mosaic_byte != 0x20 {
                let mut flags = FLAG_MOSAIC;
                if held_mosaic_separated {
                    flags |= FLAG_SEPARATED;
                }
                if flash {
                    flags |= FLAG_FLASH;
                }
                if conceal {
                    flags |= FLAG_CONCEAL;
                }
                if boxed {
                    flags |= FLAG_BOXED;
                }
                out[col] = DecodedCell {
                    raw_byte: held_mosaic_byte,
                    fg,
                    bg,
                    flags,
                    sixel_mask: byte_to_sixel_mask(held_mosaic_byte),
                    dh_part,
                    unicode: 0x0020,
                };
            } else {
                let mut flags = 0;
                if flash {
                    flags |= FLAG_FLASH;
                }
                if conceal {
                    flags |= FLAG_CONCEAL;
                }
                if boxed {
                    flags |= FLAG_BOXED;
                }
                out[col] = DecodedCell {
                    raw_byte: 0x20,
                    fg,
                    bg,
                    flags,
                    sixel_mask: 0,
                    dh_part,
                    unicode: 0x0020,
                };
            }

            // --- SET-AFTER attributes take effect starting on the NEXT cell ---
            match b {
                0x00..=0x07 => {
                    fg = b;
                    if mosaic {
                        held_mosaic_byte = 0x20;
                    }
                    mosaic = false;
                    conceal = false;
                }
                0x08 => flash = true,
                0x0B => boxed = true, // Start Box (Set-After)
                0x0D => {
                    if !double_height {
                        held_mosaic_byte = 0x20;
                    }
                    double_height = true;
                    used_dh = true;
                }
                0x10..=0x17 => {
                    fg = b & 0x07;
                    mosaic = true;
                    conceal = false;
                }
                0x1F => {
                    hold_mosaics = false;
                    held_mosaic_byte = 0x20;
                }
                _ => {}
            }
        } else {
            // Printable glyph or 2x3 mosaic cell (0x20..=0x7F)
            let dh_part = if double_height {
                DhPart::Top
            } else {
                DhPart::Normal
            };
            let hidden = conceal && !reveal;
            let is_mosaic_sixel = mosaic && ((0x20..=0x3F).contains(&b) || (0x60..=0x7F).contains(&b));

            if is_mosaic_sixel {
                held_mosaic_byte = b;
                held_mosaic_separated = separated;
            }

            if hidden {
                let mut flags = FLAG_CONCEAL;
                if flash {
                    flags |= FLAG_FLASH;
                }
                if boxed {
                    flags |= FLAG_BOXED;
                }
                out[col] = DecodedCell {
                    raw_byte: 0x20,
                    fg,
                    bg,
                    flags,
                    sixel_mask: 0,
                    dh_part,
                    unicode: 0x0020,
                };
            } else if is_mosaic_sixel {
                let mut flags = FLAG_MOSAIC;
                if separated {
                    flags |= FLAG_SEPARATED;
                }
                if flash {
                    flags |= FLAG_FLASH;
                }
                if boxed {
                    flags |= FLAG_BOXED;
                }
                out[col] = DecodedCell {
                    raw_byte: b,
                    fg,
                    bg,
                    flags,
                    sixel_mask: byte_to_sixel_mask(b),
                    dh_part,
                    unicode: 0x0020,
                };
            } else {
                // Standard alphanumeric or Blast-Through Uppercase (0x40..=0x5F in mosaic mode)
                let mut flags = 0;
                if flash {
                    flags |= FLAG_FLASH;
                }
                if boxed {
                    flags |= FLAG_BOXED;
                }
                out[col] = DecodedCell {
                    raw_byte: b,
                    fg,
                    bg,
                    flags,
                    sixel_mask: 0,
                    dh_part,
                    unicode: map_uk_g0_unicode(b),
                };
            }
        }
    }

    (out, used_dh)
}

/// Decode a complete 25x40 page (Row 0 header, Rows 1..23 body, Row 24 Fastext).
pub fn decode_page_grid(rows: &[[u8; COLS]], reveal: bool) -> [[DecodedCell; COLS]; ROWS] {
    let mut screen = [[DecodedCell::default(); COLS]; ROWS];
    let blank = [0x20u8; COLS];

    let mut r = 0usize;
    while r < ROWS {
        let raw_row = rows.get(r).unwrap_or(&blank);
        // Row 0 (header) and Row 23/24 never stretch downward in Level 1
        let (decoded, used_dh) = decode_single_row(raw_row, reveal);
        screen[r] = decoded;

        if used_dh && (1..=22).contains(&r) {
            // SAA5050 stretches double-height cells onto row r + 1; normal-height
            // cells on row r render as blank background spaces on row r + 1.
            let mut lower = [DecodedCell::default(); COLS];
            for col in 0..COLS {
                let top_cell = decoded[col];
                if top_cell.dh_part == DhPart::Top {
                    lower[col] = DecodedCell {
                        dh_part: DhPart::Bottom,
                        ..top_cell
                    };
                } else {
                    lower[col] = DecodedCell {
                        raw_byte: 0x20,
                        fg: top_cell.fg,
                        bg: top_cell.bg,
                        flags: 0,
                        sixel_mask: 0,
                        dh_part: DhPart::Normal,
                        unicode: 0x0020,
                    };
                }
            }
            screen[r + 1] = lower;
            r += 2;
        } else {
            r += 1;
        }
    }

    screen
}

/// Pack a decoded 25x40 screen into an 8,000-byte array (`CELL_STRIDE = 8` bytes/cell)
/// for zero-allocation transfer across WASM to Canvas/WebGL.
pub fn pack_screen_bytes(screen: &[[DecodedCell; COLS]; ROWS]) -> Vec<u8> {
    let mut buf = Vec::with_capacity(PACKED_FRAME_BYTES);
    for row in screen {
        for cell in row {
            buf.push(cell.raw_byte);
            buf.push(cell.fg);
            buf.push(cell.bg);
            buf.push(cell.flags);
            buf.push(cell.sixel_mask);
            buf.push(cell.dh_part as u8);
            buf.push((cell.unicode & 0xFF) as u8);
            buf.push((cell.unicode >> 8) as u8);
        }
    }
    buf
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn spacing_colour_leaves_space_and_changes_subsequent_fg() {
        let mut raw = [0x20u8; COLS];
        raw[0] = 0x03; // Alpha Yellow (Set-After)
        raw[1] = b'A';
        raw[2] = 0x06; // Alpha Cyan (Set-After)
        raw[3] = b'B';

        let (cells, used_dh) = decode_single_row(&raw, false);
        assert!(!used_dh);
        assert_eq!(cells[0].raw_byte, 0x20);
        assert_eq!(cells[1].fg, 3);
        assert_eq!(cells[1].unicode, b'A' as u16);
        assert_eq!(cells[2].raw_byte, 0x20); // mandatory spacing gap!
        assert_eq!(cells[3].fg, 6);
        assert_eq!(cells[3].unicode, b'B' as u16);
    }

    #[test]
    fn new_background_is_set_at_and_blast_through_alpha_works() {
        let mut raw = [0x20u8; COLS];
        raw[0] = 0x04; // Alpha Blue (Set-After -> fg becomes 4 before col 1)
        raw[1] = 0x1D; // New Background (Set-At -> bg becomes 4 ON col 1!)
        raw[2] = 0x13; // Mosaic Yellow (Set-After -> mosaic yellow on col 3)
        raw[3] = 0x7F; // Full sixel block
        raw[4] = b'C'; // Blast-through uppercase 'C' in mosaic mode!

        let (cells, _) = decode_single_row(&raw, false);
        assert_eq!(cells[0].bg, 0);
        assert_eq!(cells[1].bg, 4);
        assert_eq!(cells[3].fg, 3);
        assert_eq!(cells[3].bg, 4);
        assert_ne!(cells[3].flags & FLAG_MOSAIC, 0);
        assert_eq!(cells[3].sixel_mask, 0b11_1111);
        assert_eq!(cells[4].flags & FLAG_MOSAIC, 0);
        assert_eq!(cells[4].unicode, b'C' as u16);
    }

    #[test]
    fn double_height_stretches_onto_next_row_and_skips_it() {
        let mut rows = vec![[0x20u8; COLS]; ROWS];
        rows[4][0] = 0x0D; // Double Height
        rows[4][1] = b'H';
        rows[5][1] = b'X'; // Should be overridden by row 4's bottom half!

        let screen = decode_page_grid(&rows, false);
        assert_eq!(screen[4][1].dh_part, DhPart::Top);
        assert_eq!(screen[4][1].unicode, b'H' as u16);
        assert_eq!(screen[5][1].dh_part, DhPart::Bottom);
        assert_eq!(screen[5][1].unicode, b'H' as u16);
    }

    #[test]
    fn conceal_hides_until_reveal_enabled() {
        let mut raw = [0x20u8; COLS];
        raw[0] = 0x18; // Conceal (Set-At)
        raw[1] = b'S';

        let (hidden, _) = decode_single_row(&raw, false);
        assert_eq!(hidden[1].unicode, 0x0020);
        assert_ne!(hidden[1].flags & FLAG_CONCEAL, 0);

        let (shown, _) = decode_single_row(&raw, true);
        assert_eq!(shown[1].unicode, b'S' as u16);
    }
}
