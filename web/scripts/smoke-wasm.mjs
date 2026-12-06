/**
 * Node.js end-to-end smoke test executing the compiled Rust/WASM module
 * against every generated VBIT2 `.tti` page in `/pages`.
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import {
  initSync,
  CeefaxEngine,
  compileLiveWeatherTti,
  compileLiveNewsTti,
  compileLiveHoroscopesTti,
  compileLiveScoresTti,
} from "../src/wasm-pkg/ceefax_wasm_core.js";

const here = dirname(fileURLToPath(import.meta.url));
const wasmBytes = readFileSync(
  resolve(here, "../src/wasm-pkg/ceefax_wasm_core_bg.wasm"),
);
initSync({ module: wasmBytes });

const pagesDir = resolve(here, "../../pages");
const manifest = JSON.parse(
  readFileSync(resolve(pagesDir, "manifest.json"), "utf8"),
);
assert(manifest.pages.length >= 60, "Expected full >=60-page broadcast carousel");

const engine = new CeefaxEngine();
for (const entry of manifest.pages) {
  const tti = readFileSync(resolve(pagesDir, entry.file), "ascii");
  const meta = JSON.parse(engine.loadTti(tti));
  assert.equal(meta.pageNumber, entry.page);
  assert.equal(meta.subpageCount, entry.subpages);

  for (let sub = 0; sub < meta.subpageCount; sub++) {
    engine.stageSubpageOn8085(sub);
    const frame = engine.renderFrame(
      sub,
      `  P${entry.page}  `,
      entry.page,
      "Sun 06 Dec",
      "18:55/00",
      false,
      false,
      true,
    );
    assert.equal(frame.length, 25 * 40 * 8);
  }
}

const tel = JSON.parse(engine.get8085Telemetry());
assert.equal(tel.halted, true);
assert(tel.frames_transferred >= manifest.pages.length);

// Verify client-side WASM TTI compilers (Weather, News, Horoscopes)
const p401Tpl = readFileSync(resolve(pagesDir, "P401.tti"), "ascii");
const liveWeatherTti = compileLiveWeatherTti(
  p401Tpl,
  JSON.stringify({
    inverness: 1,
    edinburgh: 4,
    belfast: 8,
    manchester: 9,
    cardiff: 10,
    london: 11,
    summary: "Clear spells overnight.",
  }),
);
assert(liveWeatherTti.includes("PN,40101") && liveWeatherTti.includes("PN,40102"));

const liveNewsTti = compileLiveNewsTti(
  JSON.stringify({
    page_number: 0x109,
    category: "TECH",
    headline: "WASM ENGINE PASSES SMOKE CHECK",
    paragraphs: [
      "All twenty-three Ceefax carousel pages decoded cleanly through the Intel 8085A VRAM compositor.",
      "Client-side TTI compilation succeeded without external dependencies.",
    ],
  }),
);
assert(liveNewsTti.includes("PN,10900"));

const liveStarsTti = compileLiveHoroscopesTti(
  JSON.stringify({
    date_label: "SUN 06 DEC",
    signs: [
      {
        sign: "ARIES",
        dates: "Mar 21 - Apr 20",
        prediction: "Clean assembly code brings steady afternoon rewards.",
        lucky_page: 0x888,
      },
    ],
  }),
);
assert(liveStarsTti.includes("PN,55000"));

const liveScoresTti = compileLiveScoresTti(
  JSON.stringify([
    {
      competition: "PREMIER LEAGUE",
      home: "Everton",
      away: "Fulham",
      score: "2-2",
      status: "FT",
      scorers: "Barry 19           Larsson 22",
    },
  ]),
);
assert(liveScoresTti.includes("PN,31600"));

console.log(
  `WASM smoke OK: verified ${manifest.pages.length} pages (${tel.frames_transferred} subpage frames, ${tel.t_states.toLocaleString()} 8085 T-states).`,
);
