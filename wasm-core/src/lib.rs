//! WebAssembly entry points (`wasm-bindgen`) for the Ceefax Level 1 & 8085 engine.

pub mod cpu_8085;
pub mod level1_decoder;
pub mod tti_generator;
pub mod tti_parser;

use cpu_8085::{Cpu8085, FRAME_BYTES};
use level1_decoder::{decode_page_grid, pack_screen_bytes};
use tti_parser::{parse_tti, TtiDocument, COLS, ROWS};
use wasm_bindgen::prelude::*;

#[wasm_bindgen]
pub struct CeefaxEngine {
    current_doc: Option<TtiDocument>,
    cpu: Cpu8085,
    bus_mode_enabled: bool,
}

impl Default for CeefaxEngine {
    fn default() -> Self {
        Self::new()
    }
}

#[wasm_bindgen]
impl CeefaxEngine {
    #[wasm_bindgen(constructor)]
    pub fn new() -> Self {
        Self {
            current_doc: None,
            cpu: Cpu8085::new(),
            bus_mode_enabled: true,
        }
    }

    /// Load a `.tti` file into the engine and return JSON metadata (page, description,
    /// subpage count, cycle seconds, Fastext links).
    #[wasm_bindgen(js_name = loadTti)]
    pub fn load_tti(&mut self, tti_content: &str) -> Result<String, JsValue> {
        let doc = parse_tti(tti_content).map_err(|e| JsValue::from_str(&e))?;
        let summary = serde_json::json!({
            "pageNumber": format!("{:03X}", doc.page_number),
            "description": doc.description,
            "subpageCount": doc.subpages.len(),
            "cycleSeconds": doc.subpages.first().map(|s| s.cycle_seconds).unwrap_or(18),
            "pageStatus": doc.subpages.first().map(|s| s.page_status).unwrap_or(0x8000),
            "fastext": doc.subpages.first().map(|s| {
                s.fastext.iter().map(|v| format!("{v:03X}")).collect::<Vec<_>>()
            }).unwrap_or_default(),
        });
        self.current_doc = Some(doc);
        if self.bus_mode_enabled {
            self.stage_subpage_on_8085(0);
        }
        Ok(summary.to_string())
    }

    /// Enable or disable routing 24x40 page packets through the emulated 8085A VRAM bus.
    #[wasm_bindgen(js_name = setBusMode)]
    pub fn set_bus_mode(&mut self, enabled: bool) {
        self.bus_mode_enabled = enabled;
    }

    /// Stage a subpage's `OL,1..=OL,24` (`960` bytes) onto the 8085A staging RAM (`0x4000`).
    #[wasm_bindgen(js_name = stageSubpageOn8085)]
    pub fn stage_subpage_on_8085(&mut self, subpage_index: usize) {
        let Some(doc) = &self.current_doc else {
            return;
        };
        let idx = subpage_index.min(doc.subpages.len().saturating_sub(1));
        let sub = &doc.subpages[idx];
        let mut flat = [0x20u8; FRAME_BYTES];
        for r in 1..ROWS {
            let start = (r - 1) * COLS;
            flat[start..start + COLS].copy_from_slice(&sub.rows[r]);
        }
        self.cpu.stage_frame(&flat);
    }

    /// Step the 8085A CPU by `max_instructions` so the UI register monitor can animate
    /// live bus transfers (`PC`, `A`, `BC`, `DE`, `HL`, `ALE`), or pass `20000` for instant completion.
    #[wasm_bindgen(js_name = step8085)]
    pub fn step_8085(&mut self, max_instructions: usize) -> Result<bool, JsValue> {
        self.cpu
            .step_batch(max_instructions)
            .map_err(|e| JsValue::from_str(&e))
    }

    /// Return current 8085A register & bus telemetry as JSON.
    #[wasm_bindgen(js_name = get8085Telemetry)]
    pub fn get_8085_telemetry(&self) -> String {
        serde_json::to_string(&self.cpu.telemetry()).unwrap_or_else(|_| "{}".to_string())
    }

    /// Render the active subpage into an 8,000-byte (`25 x 40 x 8`) decoded cell array,
    /// injecting the live header (`row 0`) for page-hunt and UK clock ticks.
    #[wasm_bindgen(js_name = renderFrame)]
    pub fn render_frame(
        &mut self,
        subpage_index: usize,
        header_left_8: &str,
        page_label_3: &str,
        date_10: &str,
        clock_8: &str,
        hunting_green: bool,
        reveal: bool,
        auto_complete_8085: bool,
    ) -> Result<Vec<u8>, JsValue> {
        let Some(doc) = &self.current_doc else {
            return Err(JsValue::from_str("No TTI document loaded"));
        };
        let idx = subpage_index.min(doc.subpages.len().saturating_sub(1));
        let sub = &doc.subpages[idx];

        let mut rows = sub.rows.clone();

        // Synthesize dynamic Row 0 broadcast header:
        // If `hunting_green` is true, col 0 uses Alpha Green (0x02) + rolling page number!
        let mut r0 = [0x20u8; COLS];
        if hunting_green {
            r0[0] = 0x02; // Alpha Green during carousel page hunt
            for (i, b) in header_left_8.bytes().take(7).enumerate() {
                r0[1 + i] = b & 0x7F;
            }
        } else {
            for (i, b) in header_left_8.bytes().take(8).enumerate() {
                r0[i] = b & 0x7F;
            }
        }
        let mid = format!("CEEFAX 1 {:<3} {:<10}", page_label_3, date_10);
        for (i, b) in mid.bytes().take(23).enumerate() {
            r0[8 + i] = b & 0x7F;
        }
        r0[31] = 0x03; // Alpha Yellow spacing cell before clock
        for (i, b) in clock_8.bytes().take(8).enumerate() {
            r0[32 + i] = b & 0x7F;
        }
        rows[0] = r0;

        // When 8085 bus mode is enabled and the frame transfer has completed (or run synchronously),
        // route rows 1..=24 directly from the 8085's 960-byte SAA5050 VRAM at 0x8000!
        if self.bus_mode_enabled {
            if auto_complete_8085 && !self.cpu.halted {
                let _ = self.cpu.step_batch(20_000);
            }
            let vram = self.cpu.vram_snapshot();
            for r in 1..ROWS {
                let start = (r - 1) * COLS;
                rows[r].copy_from_slice(&vram[start..start + COLS]);
            }

            // On Page 888 Subpage 2 (index 1), overlay live 8085 register telemetry on Rows 7 & 8!
            if doc.page_number == 0x888 && idx == 1 {
                let t = self.cpu.telemetry();
                let line7 = format!(
                    "PC:{:04X}  SP:{:04X}  A:{:02X}  PSW:{:02X}  IM:{:02X}",
                    t.pc, t.sp, t.a, t.f, t.im
                );
                let line8 = format!(
                    "BC:{:04X}  DE:{:04X}  HL:{:04X}  FRM:{:04}",
                    t.bc,
                    t.de,
                    t.hl,
                    t.frames_transferred % 10000
                );
                let mut r7 = [0x20u8; COLS];
                r7[0] = 0x02; // Alpha Green
                for (i, b) in line7.bytes().take(39).enumerate() {
                    r7[1 + i] = b;
                }
                let mut r8 = [0x20u8; COLS];
                r8[0] = 0x02; // Alpha Green
                for (i, b) in line8.bytes().take(39).enumerate() {
                    r8[1 + i] = b;
                }
                rows[7] = r7;
                rows[8] = r8;
            }
        }

        let decoded = decode_page_grid(&rows, reveal);
        Ok(pack_screen_bytes(&decoded))
    }

    /// Get Fastext 4-button hex links (`["101","302","401","550"]`) for a specific subpage.
    #[wasm_bindgen(js_name = getSubpageFastext)]
    pub fn get_subpage_fastext(&self, subpage_index: usize) -> String {
        let Some(doc) = &self.current_doc else {
            return "[]".to_string();
        };
        let idx = subpage_index.min(doc.subpages.len().saturating_sub(1));
        let links: Vec<String> = doc.subpages[idx].fastext[..4]
            .iter()
            .map(|v| format!("{v:03X}"))
            .collect();
        serde_json::to_string(&links).unwrap_or_else(|_| "[]".to_string())
    }
}

#[wasm_bindgen(js_name = compileLiveNewsTti)]
pub fn compile_live_news_tti(json_str: &str) -> Result<String, JsValue> {
    tti_generator::generate_news_tti_from_json(json_str).map_err(|e| JsValue::from_str(&e))
}

#[wasm_bindgen(js_name = compileLiveWeatherTti)]
pub fn compile_live_weather_tti(template_tti: &str, json_str: &str) -> Result<String, JsValue> {
    tti_generator::inject_weather_into_p401(template_tti, json_str)
        .map_err(|e| JsValue::from_str(&e))
}

#[wasm_bindgen(js_name = compileLiveHoroscopesTti)]
pub fn compile_live_horoscopes_tti(json_str: &str) -> Result<String, JsValue> {
    tti_generator::generate_horoscopes_tti_from_json(json_str).map_err(|e| JsValue::from_str(&e))
}

#[wasm_bindgen(js_name = compileLiveScoresTti)]
pub fn compile_live_scores_tti(json_str: &str) -> Result<String, JsValue> {
    tti_generator::generate_scores_tti_from_json(json_str).map_err(|e| JsValue::from_str(&e))
}
