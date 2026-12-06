//! ETS 300 706 §8.2-8.3 Hamming 8/4, Hamming 24/18, Odd Parity, and VBIT2 6-bit Triplet codecs.

/// Standard ETS 300 706 Hamming 8/4 forward encode table (4-bit nibble -> transmitted byte).
pub const HAMMING_8_4_ENCODE: [u8; 16] = [
    0x15, 0x02, 0x49, 0x5E, 0x64, 0x73, 0x38, 0x2F,
    0xD0, 0xC7, 0x8C, 0x9B, 0xA1, 0xB6, 0xFD, 0xEA,
];

/// Decode a Hamming 8/4 byte, correcting any single-bit error (`0xFF` on uncorrectable double error).
pub fn hamming_8_4_decode(byte: u8) -> Option<u8> {
    // Check exact or 1-bit Hamming distance against the 16 codewords
    for (nibble, &code) in HAMMING_8_4_ENCODE.iter().enumerate() {
        if (byte ^ code).count_ones() <= 1 {
            return Some(nibble as u8);
        }
    }
    None
}

/// Apply odd parity to bit 7 of a 7-bit teletext character.
#[inline]
pub fn set_odd_parity(b7: u8) -> u8 {
    let d = b7 & 0x7F;
    let ones = d.count_ones();
    if ones % 2 == 0 {
        d | 0x80
    } else {
        d
    }
}

/// Encode an 18-bit triplet (`0..=0x3FFFF`) into three VBIT2 `.tti` 6-bit characters (`0x40..=0x7F`).
/// Matches VBIT2 `packet.cpp` / `filemonitor.cpp` (`b0 = 0x40 | (t & 0x3F)`, etc.).
pub fn encode_vbit2_triplet_chars(triplet: u32) -> [u8; 3] {
    let c0 = 0x40 | ((triplet & 0x3F) as u8);
    let c1 = 0x40 | (((triplet >> 6) & 0x3F) as u8);
    let c2 = 0x40 | (((triplet >> 12) & 0x3F) as u8);
    [c0, c1, c2]
}

/// Decode 13 triplets + 4-bit designation code from a 40-byte VBIT2 `OL,26` / `OL,28` / `OL,29` row.
pub fn decode_vbit2_triplet_row(row: &[u8; 40]) -> (u8, [u32; 13]) {
    let dc = row[0] & 0x0F;
    let mut triplets = [0u32; 13];
    for i in 0..13 {
        let base = 1 + i * 3;
        let t0 = (row[base] & 0x3F) as u32;
        let t1 = (row[base + 1] & 0x3F) as u32;
        let t2 = (row[base + 2] & 0x3F) as u32;
        triplets[i] = t0 | (t1 << 6) | (t2 << 12);
    }
    (dc, triplets)
}

/// Decode a raw broadcast Hamming 24/18 3-byte triplet (ETS 300 706 §8.3) into an 18-bit integer.
/// Used when receiving live Packet 26 / 28 / 29 frames over `zxnet` / `vbit2` WebSockets.
pub fn hamming_24_18_decode(b: [u8; 3]) -> Option<u32> {
    // Bit numbering 1..=24 (LSB-first across b[0], b[1], b[2]):
    // Parity bits at 1-based positions: P1=1, P2=2, P3=4, P4=8, P5=16, P6=24 (overall parity)
    // Data bits D1..D18 at positions: 3, 5,6,7, 9,10,11,12,13,14,15, 17,18,19,20,21,22,23
    let mut raw: u32 = (b[0] as u32) | ((b[1] as u32) << 8) | ((b[2] as u32) << 16);

    let mut syn: usize = 0;
    for pos in 1..=23usize {
        if (raw >> (pos - 1)) & 1 != 0 {
            // Note: teletext Hamming 24/18 uses odd parity checks (0 when valid)
        }
    }
    // Check odd-parity equations A..F per ETS 300 706 §8.3 Table 4:
    let bit = |v: u32, p1: usize| -> u32 { (v >> (p1 - 1)) & 1 };
    let a = bit(raw, 1) ^ bit(raw, 3) ^ bit(raw, 5) ^ bit(raw, 7) ^ bit(raw, 9) ^ bit(raw, 11)
        ^ bit(raw, 13) ^ bit(raw, 15) ^ bit(raw, 17) ^ bit(raw, 19) ^ bit(raw, 21) ^ bit(raw, 23);
    let b_chk = bit(raw, 2) ^ bit(raw, 3) ^ bit(raw, 6) ^ bit(raw, 7) ^ bit(raw, 10) ^ bit(raw, 11)
        ^ bit(raw, 14) ^ bit(raw, 15) ^ bit(raw, 18) ^ bit(raw, 19) ^ bit(raw, 22) ^ bit(raw, 23);
    let c = bit(raw, 4) ^ bit(raw, 5) ^ bit(raw, 6) ^ bit(raw, 7) ^ bit(raw, 12) ^ bit(raw, 13)
        ^ bit(raw, 14) ^ bit(raw, 15) ^ bit(raw, 20) ^ bit(raw, 21) ^ bit(raw, 22) ^ bit(raw, 23);
    let d = bit(raw, 8) ^ bit(raw, 9) ^ bit(raw, 10) ^ bit(raw, 11) ^ bit(raw, 12) ^ bit(raw, 13)
        ^ bit(raw, 14) ^ bit(raw, 15);
    let e = bit(raw, 16) ^ bit(raw, 17) ^ bit(raw, 18) ^ bit(raw, 19) ^ bit(raw, 20) ^ bit(raw, 21)
        ^ bit(raw, 22) ^ bit(raw, 23);
    let f_all = (raw & 0xFF_FFFF).count_ones() & 1; // 1 = odd parity OK, 0 = overall parity fail

    if a == 0 { syn |= 1; }
    if b_chk == 0 { syn |= 2; }
    if c == 0 { syn |= 4; }
    if d == 0 { syn |= 8; }
    if e == 0 { syn |= 16; }

    if syn != 0 {
        if f_all == 0 && (1..=23).contains(&syn) {
            // Single-bit error at 1-based position `syn`: flip it!
            raw ^= 1u32 << (syn - 1);
        } else if f_all == 1 {
            // Double-bit uncorrectable error
            return None;
        }
    }

    // Extract D1..D18 from corrected 24-bit word:
    let d1 = bit(raw, 3);
    let d2_4 = (raw >> 4) & 0x07;          // bits 5,6,7 -> D2..D4
    let d5_11 = (raw >> 8) & 0x7F;         // bits 9..15 -> D5..D11
    let d12_18 = (raw >> 16) & 0x7F;       // bits 17..23 -> D12..D18

    Some(d1 | (d2_4 << 1) | (d5_11 << 4) | (d12_18 << 11))
}

/// Encode an 18-bit triplet (`0..=0x3FFFF`) into a 3-byte ETS 300 706 Hamming 24/18 codeword.
pub fn hamming_24_18_encode(triplet: u32) -> [u8; 3] {
    let mut raw: u32 = 0;
    let d_bit = |idx1: usize| -> u32 { (triplet >> (idx1 - 1)) & 1 };

    // Place D1..D18 into 1-based positions
    raw |= d_bit(1) << 2; // pos 3
    for (di, pos) in (2..=4).zip(5..=7) {
        raw |= d_bit(di) << (pos - 1);
    }
    for (di, pos) in (5..=11).zip(9..=15) {
        raw |= d_bit(di) << (pos - 1);
    }
    for (di, pos) in (12..=18).zip(17..=23) {
        raw |= d_bit(di) << (pos - 1);
    }

    let bit = |v: u32, p1: usize| -> u32 { (v >> (p1 - 1)) & 1 };
    let p1 = 1 ^ (bit(raw, 3) ^ bit(raw, 5) ^ bit(raw, 7) ^ bit(raw, 9) ^ bit(raw, 11)
        ^ bit(raw, 13) ^ bit(raw, 15) ^ bit(raw, 17) ^ bit(raw, 19) ^ bit(raw, 21) ^ bit(raw, 23));
    let p2 = 1 ^ (bit(raw, 3) ^ bit(raw, 6) ^ bit(raw, 7) ^ bit(raw, 10) ^ bit(raw, 11)
        ^ bit(raw, 14) ^ bit(raw, 15) ^ bit(raw, 18) ^ bit(raw, 19) ^ bit(raw, 22) ^ bit(raw, 23));
    let p3 = 1 ^ (bit(raw, 5) ^ bit(raw, 6) ^ bit(raw, 7) ^ bit(raw, 12) ^ bit(raw, 13)
        ^ bit(raw, 14) ^ bit(raw, 15) ^ bit(raw, 20) ^ bit(raw, 21) ^ bit(raw, 22) ^ bit(raw, 23));
    let p4 = 1 ^ (bit(raw, 9) ^ bit(raw, 10) ^ bit(raw, 11) ^ bit(raw, 12) ^ bit(raw, 13)
        ^ bit(raw, 14) ^ bit(raw, 15));
    let p5 = 1 ^ (bit(raw, 17) ^ bit(raw, 18) ^ bit(raw, 19) ^ bit(raw, 20) ^ bit(raw, 21)
        ^ bit(raw, 22) ^ bit(raw, 23));

    raw |= p1 | (p2 << 1) | (p3 << 3) | (p4 << 7) | (p5 << 15);
    let p6 = 1 ^ ((raw & 0x7F_FFFF).count_ones() & 1);
    raw |= p6 << 23;

    [
        (raw & 0xFF) as u8,
        ((raw >> 8) & 0xFF) as u8,
        ((raw >> 16) & 0xFF) as u8,
    ]
}

/// Decode a raw 40-byte Hamming-encoded enhancement packet (X/26, X/28, X/29 from WebSocket stream).
pub fn decode_raw_enhancement_packet(packet: &[u8; 40]) -> Option<(u8, [u32; 13])> {
    let dc = hamming_8_4_decode(packet[0])?;
    let mut triplets = [0u32; 13];
    for i in 0..13 {
        let off = 1 + i * 3;
        triplets[i] = hamming_24_18_decode([packet[off], packet[off + 1], packet[off + 2]])?;
    }
    Some((dc, triplets))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn hamming_8_4_corrects_single_bit_errors() {
        for nibble in 0..16u8 {
            let cw = HAMMING_8_4_ENCODE[nibble as usize];
            assert_eq!(hamming_8_4_decode(cw), Some(nibble));
            for bit in 0..8 {
                assert_eq!(hamming_8_4_decode(cw ^ (1 << bit)), Some(nibble));
            }
        }
    }

    #[test]
    fn hamming_24_18_round_trips_and_corrects_single_bit_flips() {
        for sample in [0x00000u32, 0x3FFFF, 0x12A5B, 0x2C30F, 0x055AA] {
            let enc = hamming_24_18_encode(sample);
            assert_eq!(hamming_24_18_decode(enc), Some(sample));
            for byte_idx in 0..3 {
                for bit in 0..8 {
                    let mut noisy = enc;
                    noisy[byte_idx] ^= 1 << bit;
                    assert_eq!(hamming_24_18_decode(noisy), Some(sample));
                }
            }
        }
    }
}
