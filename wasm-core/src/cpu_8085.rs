//! Compact Intel 8085A CPU emulator & 960-byte SAA5050 VRAM frame-copy ROM.
//!
//! Honours 1980 benchtop 8080/85 teletext experiments by executing real 8085A
//! machine code at `0x0100` to transfer `24 x 40 = 960` (`0x03C0`) bytes from the
//! staging buffer (`0x4000..=0x43BF`) into the SAA5050 display RAM (`0x8000..=0x83BF`),
//! exposing live `PC`, `SP`, `A`, `PSW`, `BC`, `DE`, `HL`, `ALE`, and T-state counts.

use serde::{Deserialize, Serialize};

pub const ROM_ENTRY: u16 = 0x0100;
pub const SRC_BUFFER_ADDR: u16 = 0x4000;
pub const VRAM_ADDR: u16 = 0x8000;
pub const STATUS_ADDR: u16 = 0x9000;
pub const FRAME_BYTES: usize = 24 * 40; // 960 bytes (0x03C0)

/// Hand-assembled Intel 8085A teletext compositor ROM placed at `0x0100`:
///
/// ```text
/// 0100: 31 FE FF    LXI  SP, 0FFFEH   ; Initialise stack top
/// 0103: 3E 08       MVI  A, 08H       ; Mask enable MSE on 8085 serial/int
/// 0105: 30          SIM               ; 8085-specific Set Interrupt Mask
/// 0106: 21 00 40    LXI  H, 4000H     ; HL -> incoming 24x40 TTI packet buffer
/// 0109: 11 00 80    LXI  D, 8000H     ; DE -> SAA5050 960-byte Video RAM
/// 010C: 01 C0 03    LXI  B, 03C0H     ; BC = 960 decimal (24 rows x 40 cols)
/// LOOP (010F):
/// 010F: 7E          MOV  A, M         ; Fetch teletext byte over AD0-AD7 bus
/// 0110: E6 7F       ANI  7FH          ; Strip odd-parity bit -> pure 7-bit WST
/// 0112: 12          STAX D            ; Latch byte into SAA5050 VRAM
/// 0113: 23          INX  H            ; Advance source pointer
/// 0114: 13          INX  D            ; Advance VRAM pointer
/// 0115: 0B          DCX  B            ; Decrement remaining cell counter
/// 0116: 78          MOV  A, B         ; Check BC == 0
/// 0117: B1          ORA  C
/// 0118: C2 0F 01    JNZ  010FH        ; Loop across all 960 character cells
/// 011B: 3E A5       MVI  A, 0A5H      ; Frame-valid sync marker
/// 011D: 32 00 90    STA  9000H        ; Write status latch
/// 0120: 76          HLT               ; Await next VBI frame interrupt
/// ```
pub const COMPOSITOR_ROM_8085: [u8; 33] = [
    0x31, 0xFE, 0xFF, // LXI SP, FFFEH
    0x3E, 0x08,       // MVI A, 08H
    0x30,             // SIM (8085 opcode 30H)
    0x21, 0x00, 0x40, // LXI H, 4000H
    0x11, 0x00, 0x80, // LXI D, 8000H
    0x01, 0xC0, 0x03, // LXI B, 03C0H
    0x7E,             // MOV A, M
    0xE6, 0x7F,       // ANI 7FH
    0x12,             // STAX D
    0x23,             // INX H
    0x13,             // INX D
    0x0B,             // DCX B
    0x78,             // MOV A, B
    0xB1,             // ORA C
    0xC2, 0x0F, 0x01, // JNZ 010FH
    0x3E, 0xA5,       // MVI A, A5H
    0x32, 0x00, 0x90, // STA 9000H
    0x76,             // HLT
];

const FLAG_S: u8 = 0x80;
const FLAG_Z: u8 = 0x40;
const FLAG_AC: u8 = 0x10;
const FLAG_P: u8 = 0x04;
const FLAG_ONE: u8 = 0x02;
const FLAG_CY: u8 = 0x01;

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct CpuTelemetry {
    pub pc: u16,
    pub sp: u16,
    pub a: u8,
    pub f: u8,
    pub bc: u16,
    pub de: u16,
    pub hl: u16,
    pub im: u8,
    pub last_opcode: u8,
    pub halted: bool,
    pub t_states: u64,
    pub ale_pulses: u64,
    pub frames_transferred: u32,
}

pub struct Cpu8085 {
    pub a: u8,
    pub f: u8,
    pub b: u8,
    pub c: u8,
    pub d: u8,
    pub e: u8,
    pub h: u8,
    pub l: u8,
    pub pc: u16,
    pub sp: u16,
    pub im: u8,
    pub last_opcode: u8,
    pub halted: bool,
    pub t_states: u64,
    pub ale_pulses: u64,
    pub frames_transferred: u32,
    mem: Vec<u8>,
}

impl Default for Cpu8085 {
    fn default() -> Self {
        Self::new()
    }
}

impl Cpu8085 {
    pub fn new() -> Self {
        let mut cpu = Self {
            a: 0,
            f: FLAG_ONE,
            b: 0,
            c: 0,
            d: 0,
            e: 0,
            h: 0,
            l: 0,
            pc: ROM_ENTRY,
            sp: 0xFFFE,
            im: 0,
            last_opcode: 0x00,
            halted: false,
            t_states: 0,
            ale_pulses: 0,
            frames_transferred: 0,
            mem: vec![0u8; 65536],
        };
        cpu.install_default_rom();
        cpu
    }

    pub fn install_default_rom(&mut self) {
        let start = ROM_ENTRY as usize;
        self.mem[start..start + COMPOSITOR_ROM_8085.len()].copy_from_slice(&COMPOSITOR_ROM_8085);
    }

    pub fn load_rom(&mut self, addr: u16, code: &[u8]) {
        let start = addr as usize;
        let end = (start + code.len()).min(self.mem.len());
        self.mem[start..end].copy_from_slice(&code[..end - start]);
    }

    #[inline]
    pub fn bc(&self) -> u16 {
        ((self.b as u16) << 8) | (self.c as u16)
    }

    #[inline]
    pub fn de(&self) -> u16 {
        ((self.d as u16) << 8) | (self.e as u16)
    }

    #[inline]
    pub fn hl(&self) -> u16 {
        ((self.h as u16) << 8) | (self.l as u16)
    }

    #[inline]
    fn set_bc(&mut self, v: u16) {
        self.b = (v >> 8) as u8;
        self.c = (v & 0xFF) as u8;
    }

    #[inline]
    fn set_de(&mut self, v: u16) {
        self.d = (v >> 8) as u8;
        self.e = (v & 0xFF) as u8;
    }

    #[inline]
    fn set_hl(&mut self, v: u16) {
        self.h = (v >> 8) as u8;
        self.l = (v & 0xFF) as u8;
    }

    #[inline]
    fn read_byte(&mut self, addr: u16) -> u8 {
        self.ale_pulses += 1; // Each 8085 machine cycle latches AD0-AD7 via ALE
        self.mem[addr as usize]
    }

    #[inline]
    fn write_byte(&mut self, addr: u16, val: u8) {
        self.ale_pulses += 1;
        // Protect ROM region 0x0000..=0x03FF
        if addr >= 0x0400 {
            self.mem[addr as usize] = val;
        }
    }

    #[inline]
    fn fetch_u8(&mut self) -> u8 {
        let b = self.read_byte(self.pc);
        self.pc = self.pc.wrapping_add(1);
        b
    }

    #[inline]
    fn fetch_u16(&mut self) -> u16 {
        let lo = self.fetch_u8() as u16;
        let hi = self.fetch_u8() as u16;
        (hi << 8) | lo
    }

    #[inline]
    fn update_szp(&mut self, val: u8) {
        self.f &= FLAG_CY | FLAG_AC;
        self.f |= FLAG_ONE;
        if val == 0 {
            self.f |= FLAG_Z;
        }
        if (val & 0x80) != 0 {
            self.f |= FLAG_S;
        }
        if val.count_ones() % 2 == 0 {
            self.f |= FLAG_P;
        }
    }

    fn get_reg(&mut self, idx: u8) -> u8 {
        match idx & 0x07 {
            0 => self.b,
            1 => self.c,
            2 => self.d,
            3 => self.e,
            4 => self.h,
            5 => self.l,
            6 => {
                let addr = self.hl();
                self.read_byte(addr)
            }
            _ => self.a,
        }
    }

    fn set_reg(&mut self, idx: u8, val: u8) {
        match idx & 0x07 {
            0 => self.b = val,
            1 => self.c = val,
            2 => self.d = val,
            3 => self.e = val,
            4 => self.h = val,
            5 => self.l = val,
            6 => {
                let addr = self.hl();
                self.write_byte(addr, val);
            }
            _ => self.a = val,
        }
    }

    fn alu_add(&mut self, rhs: u8, carry: bool) {
        let c = if carry && (self.f & FLAG_CY) != 0 { 1u16 } else { 0u16 };
        let sum = (self.a as u16) + (rhs as u16) + c;
        let ac = ((self.a & 0x0F) + (rhs & 0x0F) + (c as u8)) > 0x0F;
        self.a = (sum & 0xFF) as u8;
        self.f = FLAG_ONE | if sum > 0xFF { FLAG_CY } else { 0 } | if ac { FLAG_AC } else { 0 };
        self.update_szp(self.a);
    }

    fn alu_sub(&mut self, rhs: u8, borrow: bool, store: bool) {
        let b = if borrow && (self.f & FLAG_CY) != 0 { 1i16 } else { 0i16 };
        let diff = (self.a as i16) - (rhs as i16) - b;
        let ac = ((self.a & 0x0F) as i16 - (rhs & 0x0F) as i16 - b) >= 0;
        let res = (diff as u16 & 0xFF) as u8;
        if store {
            self.a = res;
        }
        self.f = FLAG_ONE | if diff < 0 { FLAG_CY } else { 0 } | if ac { FLAG_AC } else { 0 };
        self.update_szp(res);
    }

    /// Execute one Intel 8085A instruction and return T-states elapsed.
    pub fn step(&mut self) -> Result<u8, String> {
        if self.halted {
            self.t_states += 4;
            return Ok(4);
        }

        let op = self.fetch_u8();
        self.last_opcode = op;

        let cycles: u8 = match op {
            0x00 => 4, // NOP
            0x20 => {
                // RIM (8085 Read Interrupt Mask)
                self.a = self.im;
                4
            }
            0x30 => {
                // SIM (8085 Set Interrupt Mask)
                self.im = self.a;
                4
            }
            0x76 => {
                // HLT
                self.halted = true;
                5
            }
            // LXI rp, d16
            0x01 => {
                let v = self.fetch_u16();
                self.set_bc(v);
                10
            }
            0x11 => {
                let v = self.fetch_u16();
                self.set_de(v);
                10
            }
            0x21 => {
                let v = self.fetch_u16();
                self.set_hl(v);
                10
            }
            0x31 => {
                self.sp = self.fetch_u16();
                10
            }
            // STAX / LDAX
            0x02 => {
                let addr = self.bc();
                self.write_byte(addr, self.a);
                7
            }
            0x12 => {
                let addr = self.de();
                self.write_byte(addr, self.a);
                7
            }
            0x0A => {
                let addr = self.bc();
                self.a = self.read_byte(addr);
                7
            }
            0x1A => {
                let addr = self.de();
                self.a = self.read_byte(addr);
                7
            }
            // STA / LDA
            0x32 => {
                let addr = self.fetch_u16();
                self.write_byte(addr, self.a);
                13
            }
            0x3A => {
                let addr = self.fetch_u16();
                self.a = self.read_byte(addr);
                13
            }
            // INX / DCX
            0x03 => {
                self.set_bc(self.bc().wrapping_add(1));
                6
            }
            0x13 => {
                self.set_de(self.de().wrapping_add(1));
                6
            }
            0x23 => {
                self.set_hl(self.hl().wrapping_add(1));
                6
            }
            0x33 => {
                self.sp = self.sp.wrapping_add(1);
                6
            }
            0x0B => {
                self.set_bc(self.bc().wrapping_sub(1));
                6
            }
            0x1B => {
                self.set_de(self.de().wrapping_sub(1));
                6
            }
            0x2B => {
                self.set_hl(self.hl().wrapping_sub(1));
                6
            }
            0x3B => {
                self.sp = self.sp.wrapping_sub(1);
                6
            }
            // DAD rp
            0x09 | 0x19 | 0x29 | 0x39 => {
                let rp = match (op >> 4) & 0x03 {
                    0 => self.bc(),
                    1 => self.de(),
                    2 => self.hl(),
                    _ => self.sp,
                };
                let sum = (self.hl() as u32) + (rp as u32);
                self.set_hl(sum as u16);
                if sum > 0xFFFF {
                    self.f |= FLAG_CY;
                } else {
                    self.f &= !FLAG_CY;
                }
                10
            }
            // INR r
            0x04 | 0x0C | 0x14 | 0x1C | 0x24 | 0x2C | 0x34 | 0x3C => {
                let r = (op >> 3) & 0x07;
                let prev = self.get_reg(r);
                let res = prev.wrapping_add(1);
                self.set_reg(r, res);
                if (prev & 0x0F) == 0x0F {
                    self.f |= FLAG_AC;
                } else {
                    self.f &= !FLAG_AC;
                }
                self.update_szp(res);
                if r == 6 { 10 } else { 4 }
            }
            // DCR r
            0x05 | 0x0D | 0x15 | 0x1D | 0x25 | 0x2D | 0x35 | 0x3D => {
                let r = (op >> 3) & 0x07;
                let prev = self.get_reg(r);
                let res = prev.wrapping_sub(1);
                self.set_reg(r, res);
                if (prev & 0x0F) != 0x00 {
                    self.f |= FLAG_AC;
                } else {
                    self.f &= !FLAG_AC;
                }
                self.update_szp(res);
                if r == 6 { 10 } else { 4 }
            }
            // MVI r, d8
            0x06 | 0x0E | 0x16 | 0x1E | 0x26 | 0x2E | 0x36 | 0x3E => {
                let r = (op >> 3) & 0x07;
                let imm = self.fetch_u8();
                self.set_reg(r, imm);
                if r == 6 { 10 } else { 7 }
            }
            // MOV dst, src (0x40..=0x7F except 0x76 HLT handled above)
            0x40..=0x7F => {
                let dst = (op >> 3) & 0x07;
                let src = op & 0x07;
                let val = self.get_reg(src);
                self.set_reg(dst, val);
                if dst == 6 || src == 6 { 7 } else { 4 }
            }
            // ADD / ADC
            0x80..=0x8F => {
                let rhs = self.get_reg(op & 0x07);
                self.alu_add(rhs, (op & 0x08) != 0);
                if (op & 0x07) == 6 { 7 } else { 4 }
            }
            // SUB / SBB
            0x90..=0x9F => {
                let rhs = self.get_reg(op & 0x07);
                self.alu_sub(rhs, (op & 0x08) != 0, true);
                if (op & 0x07) == 6 { 7 } else { 4 }
            }
            // ANA r
            0xA0..=0xA7 => {
                let rhs = self.get_reg(op & 0x07);
                let ac = ((self.a | rhs) & 0x08) != 0;
                self.a &= rhs;
                self.f = FLAG_ONE | if ac { FLAG_AC } else { 0 };
                self.update_szp(self.a);
                if (op & 0x07) == 6 { 7 } else { 4 }
            }
            // XRA r
            0xA8..=0xAF => {
                let rhs = self.get_reg(op & 0x07);
                self.a ^= rhs;
                self.f = FLAG_ONE;
                self.update_szp(self.a);
                if (op & 0x07) == 6 { 7 } else { 4 }
            }
            // ORA r
            0xB0..=0xB7 => {
                let rhs = self.get_reg(op & 0x07);
                self.a |= rhs;
                self.f = FLAG_ONE;
                self.update_szp(self.a);
                if (op & 0x07) == 6 { 7 } else { 4 }
            }
            // CMP r
            0xB8..=0xBF => {
                let rhs = self.get_reg(op & 0x07);
                self.alu_sub(rhs, false, false);
                if (op & 0x07) == 6 { 7 } else { 4 }
            }
            // Immediate ALU: ADI, SUI, ANI, XRI, ORI, CPI
            0xC6 => {
                let imm = self.fetch_u8();
                self.alu_add(imm, false);
                7
            }
            0xD6 => {
                let imm = self.fetch_u8();
                self.alu_sub(imm, false, true);
                7
            }
            0xE6 => {
                let imm = self.fetch_u8();
                let ac = ((self.a | imm) & 0x08) != 0;
                self.a &= imm;
                self.f = FLAG_ONE | if ac { FLAG_AC } else { 0 };
                self.update_szp(self.a);
                7
            }
            0xEE => {
                let imm = self.fetch_u8();
                self.a ^= imm;
                self.f = FLAG_ONE;
                self.update_szp(self.a);
                7
            }
            0xF6 => {
                let imm = self.fetch_u8();
                self.a |= imm;
                self.f = FLAG_ONE;
                self.update_szp(self.a);
                7
            }
            0xFE => {
                let imm = self.fetch_u8();
                self.alu_sub(imm, false, false);
                7
            }
            // JMP / conditional jumps
            0xC3 => {
                self.pc = self.fetch_u16();
                10
            }
            0xC2 => {
                // JNZ
                let target = self.fetch_u16();
                if (self.f & FLAG_Z) == 0 {
                    self.pc = target;
                    10
                } else {
                    7
                }
            }
            0xCA => {
                // JZ
                let target = self.fetch_u16();
                if (self.f & FLAG_Z) != 0 {
                    self.pc = target;
                    10
                } else {
                    7
                }
            }
            0xD2 => {
                // JNC
                let target = self.fetch_u16();
                if (self.f & FLAG_CY) == 0 {
                    self.pc = target;
                    10
                } else {
                    7
                }
            }
            0xDA => {
                // JC
                let target = self.fetch_u16();
                if (self.f & FLAG_CY) != 0 {
                    self.pc = target;
                    10
                } else {
                    7
                }
            }
            // CALL / RET / PUSH / POP
            0xCD => {
                let target = self.fetch_u16();
                self.sp = self.sp.wrapping_sub(1);
                self.write_byte(self.sp, (self.pc >> 8) as u8);
                self.sp = self.sp.wrapping_sub(1);
                self.write_byte(self.sp, (self.pc & 0xFF) as u8);
                self.pc = target;
                18
            }
            0xC9 => {
                let lo = self.read_byte(self.sp) as u16;
                self.sp = self.sp.wrapping_add(1);
                let hi = self.read_byte(self.sp) as u16;
                self.sp = self.sp.wrapping_add(1);
                self.pc = (hi << 8) | lo;
                10
            }
            0xC5 | 0xD5 | 0xE5 | 0xF5 => {
                let val = match (op >> 4) & 0x03 {
                    0 => self.bc(),
                    1 => self.de(),
                    2 => self.hl(),
                    _ => ((self.a as u16) << 8) | (self.f as u16),
                };
                self.sp = self.sp.wrapping_sub(1);
                self.write_byte(self.sp, (val >> 8) as u8);
                self.sp = self.sp.wrapping_sub(1);
                self.write_byte(self.sp, (val & 0xFF) as u8);
                12
            }
            0xC1 | 0xD1 | 0xE1 | 0xF1 => {
                let lo = self.read_byte(self.sp) as u16;
                self.sp = self.sp.wrapping_add(1);
                let hi = self.read_byte(self.sp) as u16;
                self.sp = self.sp.wrapping_add(1);
                let val = (hi << 8) | lo;
                match (op >> 4) & 0x03 {
                    0 => self.set_bc(val),
                    1 => self.set_de(val),
                    2 => self.set_hl(val),
                    _ => {
                        self.a = (val >> 8) as u8;
                        self.f = ((val & 0xFF) as u8 & 0xD5) | FLAG_ONE;
                    }
                }
                10
            }
            other => {
                return Err(format!(
                    "Unimplemented 8085 opcode 0x{other:02X} at PC=0x{:04X}",
                    self.pc.wrapping_sub(1)
                ));
            }
        };

        self.t_states += cycles as u64;
        Ok(cycles)
    }

    /// Stage a 960-byte (`24 x 40`, `OL,1`..`OL,24`) teletext packet buffer at `0x4000`
    /// and reset `PC = 0x0100` ready for incremental or full execution.
    pub fn stage_frame(&mut self, rows_1_to_24: &[u8]) {
        let src_start = SRC_BUFFER_ADDR as usize;
        let vram_start = VRAM_ADDR as usize;
        self.mem[src_start..src_start + FRAME_BYTES].fill(0x20);
        let copy_len = rows_1_to_24.len().min(FRAME_BYTES);
        self.mem[src_start..src_start + copy_len].copy_from_slice(&rows_1_to_24[..copy_len]);
        self.mem[vram_start..vram_start + FRAME_BYTES].fill(0x20);
        self.mem[STATUS_ADDR as usize] = 0x00;
        self.pc = ROM_ENTRY;
        self.halted = false;
    }

    /// Step up to `max_instructions` instructions; increments `frames_transferred` on `HLT`.
    pub fn step_batch(&mut self, max_instructions: usize) -> Result<bool, String> {
        let was_halted = self.halted;
        for _ in 0..max_instructions {
            if self.halted {
                break;
            }
            self.step()?;
        }
        if !was_halted && self.halted {
            self.frames_transferred = self.frames_transferred.wrapping_add(1);
        }
        Ok(self.halted)
    }

    /// Run a complete 960-byte frame transfer through the 8085 ROM and return VRAM `0x8000..=0x83BF`.
    pub fn run_frame_transfer(&mut self, rows_1_to_24: &[u8]) -> Result<[u8; FRAME_BYTES], String> {
        self.stage_frame(rows_1_to_24);
        self.step_batch(20_000)?;
        if !self.halted {
            return Err("8085 compositor ROM did not reach HLT within 20,000 instructions".to_string());
        }
        Ok(self.vram_snapshot())
    }

    pub fn vram_snapshot(&self) -> [u8; FRAME_BYTES] {
        let mut out = [0x20u8; FRAME_BYTES];
        let start = VRAM_ADDR as usize;
        out.copy_from_slice(&self.mem[start..start + FRAME_BYTES]);
        out
    }

    pub fn status_latch(&self) -> u8 {
        self.mem[STATUS_ADDR as usize]
    }

    pub fn telemetry(&self) -> CpuTelemetry {
        CpuTelemetry {
            pc: self.pc,
            sp: self.sp,
            a: self.a,
            f: self.f,
            bc: self.bc(),
            de: self.de(),
            hl: self.hl(),
            im: self.im,
            last_opcode: self.last_opcode,
            halted: self.halted,
            t_states: self.t_states,
            ale_pulses: self.ale_pulses,
            frames_transferred: self.frames_transferred,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn executes_960_byte_vram_copy_and_strips_parity_bit() {
        let mut cpu = Cpu8085::new();
        let mut input = [0x20u8; FRAME_BYTES];
        input[0] = 0x83; // Yellow control byte with odd-parity bit 7 set
        input[1] = b'C' | 0x80;
        input[2] = b'E';
        input[959] = b'Z' | 0x80;

        let vram = cpu.run_frame_transfer(&input).unwrap();
        assert!(cpu.halted);
        assert_eq!(cpu.status_latch(), 0xA5);
        assert_eq!(cpu.bc(), 0x0000);
        assert_eq!(cpu.hl(), SRC_BUFFER_ADDR + FRAME_BYTES as u16);
        assert_eq!(cpu.de(), VRAM_ADDR + FRAME_BYTES as u16);
        assert_eq!(cpu.im, 0x08); // Set via 8085 SIM opcode!
        assert_eq!(vram[0], 0x03);
        assert_eq!(vram[1], b'C');
        assert_eq!(vram[2], b'E');
        assert_eq!(vram[959], b'Z');
        assert_eq!(cpu.frames_transferred, 1);
    }
}
