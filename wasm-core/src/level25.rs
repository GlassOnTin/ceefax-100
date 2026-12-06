//! ETS 300 706 Level 2.5 Presentation Enhancement Engine (`Packet X/28/0`, `X/28/4`, `X/26`).
//!
//! Supports:
//! - 32-entry 12-bit RGB (`0xRGB`) Colour Look-Up Table (`CLUT 0..3`)
//! - Foreground & Background CLUT bank remapping (`ctm`)
//! - Default Screen Colour (`dsc`), Default Row Colour (`drc`), and Black-Background
//!   Colour Substitution (`bbcs`)
//! - `Packet X/26` Full-Screen Colour, Full-Row Colour, Non-Spacing Foreground/Background
//!   colours (allowing adjacent colours to touch without a spacing gap!), G2 Supplementary
//!   characters (`°`, `€`, `±`, `£`, `©`, `™`, `♪`), and Latin G0+G2 Diacritic composition!

use crate::level1_decoder::DecodedCell;
use crate::tti_parser::{COLS, ROWS};
use serde::{Deserialize, Serialize};

/// Default ETS 300 706 32-entry 12-bit (`0xRGB`) CLUT table.
pub const DEFAULT_CLUT_32: [u16; 32] = [
    // CLUT 0: Standard full-intensity Level 1 primaries
    0x000, 0xF00, 0x0F0, 0xFF0, 0x00F, 0xF0F, 0x0FF, 0xFFF,
    // CLUT 1: Half-intensity primaries (entry 8 = transparent in MIX, black otherwise)
    0x000, 0x700, 0x070, 0x770, 0x007, 0x707, 0x077, 0x777,
    // CLUT 2: Standard EBU pastel/rich defaults (overridden by X/28/0!)
    0xF05, 0xF70, 0x0F7, 0xFFB, 0x0CA, 0x500, 0x652, 0xC77,
    // CLUT 3: Standard EBU defaults (overridden by X/28/0!)
    0x333, 0xF77, 0x7F7, 0xFF7, 0x77F, 0xF7F, 0x7FF, 0xDDD,
];

const FG_CLUT_MAP: [u8; 8] = [0, 0, 0, 1, 1, 2, 2, 2];
const BG_CLUT_MAP: [u8; 8] = [0, 1, 2, 1, 2, 1, 2, 3];

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Level25State {
    pub clut: [u16; 32],
    pub default_screen_colour: u8,
    pub default_row_colour: u8,
    pub black_bg_substitution: bool,
    pub colour_table_remapping: u8,
    pub have_x28_0: bool,
    pub row_colours: [u8; ROWS],
    pub screen_colour_active: u8,
}

impl Default for Level25State {
    fn default() -> Self {
        Self {
            clut: DEFAULT_CLUT_32,
            default_screen_colour: 0,
            default_row_colour: 0,
            black_bg_substitution: false,
            colour_table_remapping: 0,
            have_x28_0: false,
            row_colours: [0; ROWS],
            screen_colour_active: 0,
        }
    }
}

impl Level25State {
    /// Decode `Packet X/28/0` or `X/28/4` (13 x 18-bit triplets) per ETS 300 706 §9.4.2.
    pub fn apply_packet_28(&mut self, dc: u8, triplets: &[u32; 13]) {
        if dc != 0 && dc != 4 {
            return;
        }
        let clut_offset = if dc == 4 { 0usize } else { 16usize };

        // Extract sixteen 12-bit RGB entries starting at bit 28 of the 13*18 = 234-bit payload
        for c in 0..16usize {
            let r_bit = c * 12 + 28;
            let g_bit = c * 12 + 32;
            let b_bit = c * 12 + 36;
            let r = extract_4bits(triplets, r_bit);
            let g = extract_4bits(triplets, g_bit);
            let b = extract_4bits(triplets, b_bit);
            self.clut[clut_offset + c] = ((r as u16) << 8) | ((g as u16) << 4) | (b as u16);
        }

        if dc == 4 && self.have_x28_0 {
            return;
        }
        if dc == 0 {
            self.have_x28_0 = true;
        }

        // Triplet 13 (index 12) holds DSC (bits 4..8), DRC (bits 9..13), BBCS (bit 14), CTM (bits 15..17)
        let t13 = triplets[12];
        self.default_screen_colour = ((t13 >> 4) & 0x1F) as u8;
        self.default_row_colour = ((t13 >> 9) & 0x1F) as u8;
        self.black_bg_substitution = ((t13 >> 14) & 0x01) != 0;
        self.colour_table_remapping = ((t13 >> 15) & 0x07) as u8;

        self.screen_colour_active = self.default_screen_colour;
        self.row_colours = [self.default_row_colour; ROWS];
    }

    #[inline]
    pub fn map_fg(&self, fg_0_7: u8) -> u8 {
        let bank = FG_CLUT_MAP[(self.colour_table_remapping & 0x07) as usize];
        bank * 8 + (fg_0_7 & 0x07)
    }

    #[inline]
    pub fn map_bg(&self, bg_0_7: u8, row: usize) -> u8 {
        if (bg_0_7 & 0x07) == 0 && self.black_bg_substitution {
            return self.row_colours[row.min(ROWS - 1)] & 0x1F;
        }
        let bank = BG_CLUT_MAP[(self.colour_table_remapping & 0x07) as usize];
        bank * 8 + (bg_0_7 & 0x07)
    }

    /// Apply `Packet X/26` triplets onto an already Level-1-decoded `25 x 40` screen!
    pub fn apply_packet_26(
        &mut self,
        triplets: &[u32],
        raw_rows: &[[u8; COLS]],
        screen: &mut [[DecodedCell; COLS]; ROWS],
    ) {
        // First remap Level 1 0..7 fg/bg through X/28 CLUT bank mapping + BBCS
        for r in 0..ROWS {
            for c in 0..COLS {
                screen[r][c].fg = self.map_fg(screen[r][c].fg);
                screen[r][c].bg = self.map_bg(screen[r][c].bg, r);
            }
        }

        let mut active_y: isize = -1;
        let mut active_x: usize = 0;

        for &tr in triplets {
            let address = (tr & 0x3F) as usize;
            let mode = ((tr >> 6) & 0x1F) as u8;
            let data = ((tr >> 11) & 0x7F) as u8;

            if address >= 40 {
                // Row address group (40..=63)
                if mode == 0x1F {
                    // Termination marker
                    break;
                }
                let raw_row_idx = address - 40;
                let row = if raw_row_idx == 0 { 24 } else { raw_row_idx.min(24) };

                match mode {
                    0x00 => {
                        // Full Screen Colour
                        if (data & 0x60) == 0 {
                            self.screen_colour_active = data & 0x1F;
                            for r in 0..ROWS {
                                self.row_colours[r] = data & 0x1F;
                            }
                            active_y = 0;
                            active_x = 0;
                        }
                    }
                    0x01 => {
                        // Full Row Colour
                        let col_idx = data & 0x1F;
                        self.row_colours[row] = col_idx;
                        if (data & 0x60) == 0x60 {
                            for r in (row + 1)..ROWS {
                                self.row_colours[r] = col_idx;
                            }
                        }
                        if self.black_bg_substitution {
                            for c in 0..COLS {
                                if raw_rows.get(row).map(|rr| rr[c]).unwrap_or(0x20) != 0x1D {
                                    screen[row][c].bg = col_idx;
                                }
                            }
                        }
                        active_y = row as isize;
                        active_x = 0;
                    }
                    0x04 => {
                        // Set Active Position
                        active_y = row as isize;
                        active_x = (data as usize).min(COLS - 1);
                    }
                    0x07 => {
                        // Address Display Row 0
                        active_y = 0;
                        active_x = 0;
                        if (data & 0x60) == 0 {
                            self.row_colours[0] = data & 0x1F;
                        }
                    }
                    _ => {
                        active_y = row as isize;
                        active_x = 0;
                    }
                }
            } else {
                // Column address group (0..=39) - monotonic across each row per ETS 300 706
                let y = if active_y < 0 { 0usize } else { (active_y as usize).min(ROWS - 1) };
                let x = address.min(COLS - 1);
                if x < active_x {
                    continue;
                }
                active_x = x;

                match mode {
                    0x00 => {
                        // Non-spacing Foreground Colour (0..31 direct CLUT index!)
                        if (data & 0x60) == 0 {
                            let new_fg = data & 0x1F;
                            for col in active_x..COLS {
                                screen[y][col].fg = new_fg;
                                if let Some(rr) = raw_rows.get(y) {
                                    if col + 1 < COLS {
                                        let nxt = rr[col + 1] & 0x7F;
                                        if nxt <= 0x07 || (0x10..=0x17).contains(&nxt) {
                                            break;
                                        }
                                    }
                                }
                            }
                        }
                    }
                    0x03 => {
                        // Non-spacing Background Colour (0..31 direct CLUT index!)
                        if (data & 0x60) == 0 {
                            let new_bg = data & 0x1F;
                            for col in active_x..COLS {
                                screen[y][col].bg = new_bg;
                                if let Some(rr) = raw_rows.get(y) {
                                    if col + 1 < COLS {
                                        let nxt = rr[col + 1] & 0x7F;
                                        if nxt == 0x1C || nxt == 0x1D {
                                            break;
                                        }
                                    }
                                }
                            }
                        }
                    }
                    0x0F => {
                        // Character from G2 Latin Supplementary Set (0x20..=0x7F)
                        if data >= 0x20 {
                            let uni = map_g2_latin_unicode(data);
                            screen[y][x].raw_byte = data;
                            screen[y][x].flags &= !0x01; // clear FLAG_MOSAIC
                            screen[y][x].unicode = uni;
                        }
                    }
                    0x10..=0x1F => {
                        // G0 character with diacritical mark (`mode & 0x0F` = diacritic 0..15)
                        if data >= 0x20 {
                            let diacritic = mode & 0x0F;
                            let uni = compose_diacritic(data, diacritic);
                            screen[y][x].raw_byte = data;
                            screen[y][x].flags &= !0x01;
                            screen[y][x].unicode = uni;
                        }
                    }
                    _ => {}
                }
            }
        }
    }
}

fn extract_4bits(triplets: &[u32; 13], bit_offset: usize) -> u8 {
    let tr_idx = bit_offset / 18;
    let shift = bit_offset % 18;
    if tr_idx >= 13 {
        return 0;
    }
    let mut val = ((triplets[tr_idx] >> shift) & 0x0F) as u8;
    if shift > 14 && tr_idx + 1 < 13 {
        let rem_bits = 18 - shift;
        let mask = (1u32 << (4 - rem_bits)) - 1;
        val |= (((triplets[tr_idx + 1] & mask) as u8) << rem_bits) & 0x0F;
    }
    val & 0x0F
}

/// Map ETS 300 706 Table 37 Latin G2 Supplementary characters to Unicode BMP.
pub fn map_g2_latin_unicode(b: u8) -> u16 {
    match b {
        0x23 => 0x00A3, // £
        0x24 => 0x0024, // $
        0x26 => 0x0023, // #
        0x2A => 0x20AC, // € (Euro currency in modern G2 / 0x24 alt)
        0x2C => 0x2190, // ←
        0x2D => 0x2191, // ↑
        0x2E => 0x2192, // →
        0x2F => 0x2193, // ↓
        0x30 => 0x00B0, // ° (Degree symbol!)
        0x31 => 0x00B1, // ±
        0x32 => 0x00B2, // ²
        0x33 => 0x00B3, // ³
        0x34 => 0x00D7, // ×
        0x35 => 0x00B5, // µ
        0x36 => 0x00B6, // ¶
        0x37 => 0x00B7, // ·
        0x38 => 0x00F7, // ÷
        0x3C => 0x00BC, // ¼
        0x3D => 0x00BD, // ½
        0x3E => 0x00BE, // ¾
        0x52 => 0x00AE, // ®
        0x53 => 0x00A9, // ©
        0x54 => 0x2122, // ™
        0x55 => 0x266A, // ♪
        0x61 => 0x00C6, // Æ
        0x68 => 0x0141, // Ł
        0x69 => 0x00D8, // Ø
        0x6A => 0x0152, // Œ
        0x6B => 0x00DF, // ß
        0x71 => 0x00E6, // æ
        0x78 => 0x0142, // ł
        0x79 => 0x00F8, // ø
        0x7A => 0x0153, // œ
        other => other as u16,
    }
}

/// Compose ETS 300 706 X/26 diacritical marks (`1`=grave, `2`=acute, `3`=circumflex,
/// `4`=tilde, `8`=umlaut/diaeresis, `9`=ring/cedilla) with ASCII base letters.
pub fn compose_diacritic(base: u8, diacritic: u8) -> u16 {
    match (base as char, diacritic) {
        ('A', 1) => 0x00C0, ('a', 1) => 0x00E0,
        ('A', 2) => 0x00C1, ('a', 2) => 0x00E1,
        ('A', 3) => 0x00C2, ('a', 3) => 0x00E2,
        ('A', 4) => 0x00C3, ('a', 4) => 0x00E3,
        ('A', 8) => 0x00C4, ('a', 8) => 0x00E4,
        ('A', 9) => 0x00C5, ('a', 9) => 0x00E5,
        ('C', 11) | ('C', 9) => 0x00C7, ('c', 11) | ('c', 9) => 0x00E7,
        ('E', 1) => 0x00C8, ('e', 1) => 0x00E8,
        ('E', 2) => 0x00C9, ('e', 2) => 0x00E9,
        ('E', 3) => 0x00CA, ('e', 3) => 0x00EA,
        ('E', 8) => 0x00CB, ('e', 8) => 0x00EB,
        ('I', 1) => 0x00CC, ('i', 1) => 0x00EC,
        ('I', 2) => 0x00CD, ('i', 2) => 0x00ED,
        ('I', 3) => 0x00CE, ('i', 3) => 0x00EE,
        ('I', 8) => 0x00CF, ('i', 8) => 0x00EF,
        ('N', 4) => 0x00D1, ('n', 4) => 0x00F1,
        ('O', 1) => 0x00D2, ('o', 1) => 0x00F2,
        ('O', 2) => 0x00D3, ('o', 2) => 0x00F3,
        ('O', 3) => 0x00D4, ('o', 3) => 0x00F4,
        ('O', 4) => 0x00D5, ('o', 4) => 0x00F5,
        ('O', 8) => 0x00D6, ('o', 8) => 0x00F6,
        ('U', 1) => 0x00D9, ('u', 1) => 0x00F9,
        ('U', 2) => 0x00DA, ('u', 2) => 0x00FA,
        ('U', 3) => 0x00DB, ('u', 3) => 0x00FB,
        ('U', 8) => 0x00DC, ('u', 8) => 0x00FC,
        _ => {
            if diacritic == 0 {
                base as u16
            } else {
                base as u16
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn decodes_x28_clut_and_x26_degree_and_diacritics() {
        let mut st = Level25State::default();
        // Put RGB 0x136 (deep BBC navy) into CLUT 2 entry 0 (index 16) at bit 28..40:
        // bit 28..31 (R=1): triplet 1 bits 10..13
        // bit 32..35 (G=3): triplet 1 bits 14..17
        // bit 36..39 (B=6): triplet 2 bits 0..3
        let mut t28 = [0u32; 13];
        t28[1] = (1u32 << 10) | (3u32 << 14);
        t28[2] = 6u32;
        // Set DSC = 16 (CLUT 2 entry 0), DRC = 16, BBCS = 1 in triplet 13 (index 12)
        t28[12] = (16u32 << 4) | (16u32 << 9) | (1u32 << 14);

        st.apply_packet_28(0, &t28);
        assert_eq!(st.clut[16], 0x136);
        assert_eq!(st.default_screen_colour, 16);
        assert_eq!(st.default_row_colour, 16);
        assert!(st.black_bg_substitution);

        let raw_rows = [[0x20u8; COLS]; ROWS];
        let mut screen = [[DecodedCell::default(); COLS]; ROWS];
        // Row 5 (address 45, mode 0x04 Set Active Position), Col 21 -> G2 degree 0x30 ('°'), Col 22 -> 'e' acute (mode 0x12, data 'e')
        let tr_row = 45u32 | (0x04u32 << 6);
        let tr_deg = 21u32 | (0x0Fu32 << 6) | (0x30u32 << 11);
        let tr_acute = 22u32 | (0x12u32 << 6) | ((b'e' as u32) << 11);

        st.apply_packet_26(&[tr_row, tr_deg, tr_acute], &raw_rows, &mut screen);
        assert_eq!(screen[5][0].bg, 16); // BBCS mapped black bg -> 16!
        assert_eq!(screen[5][21].unicode, 0x00B0); // '°'
        assert_eq!(screen[5][22].unicode, 0x00E9); // 'é'
    }
}
