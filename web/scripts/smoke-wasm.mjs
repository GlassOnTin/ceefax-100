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
  compileLiveFxTti,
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
      false,
    );
    assert.equal(frame.length, 25 * 40 * 8);

    // Verify Level 2.5 CLUT & G2 degree symbol on P402!
    if (entry.page === "402") {
      const pal = JSON.parse(engine.getPaletteState());
      assert.equal(pal.clut[16], "#001133");
      assert.equal(pal.screenColour, 16);
      // Row 5 col 14 should carry G2 degree symbol U+00B0 in Level 2.5!
      const degOff = (5 * 40 + 14) * 8;
      const uniL25 = frame[degOff + 6] | (frame[degOff + 7] << 8);
      assert.equal(uniL25, 0x00b0);

      // Switching to Level 1 reverts P402 to pure 1980 SAA5050 black background & space!
      engine.setRenderLevel(1);
      const frameL1 = engine.renderFrame(
        sub,
        "  P402  ",
        "402",
        "Sun 06 Dec",
        "18:55/00",
        false,
        false,
        true,
        false,
      );
      const palL1 = JSON.parse(engine.getPaletteState());
      assert.equal(palL1.screenColour, 0);
      assert.equal(frameL1[degOff + 2], 0); // black bg
      engine.setRenderLevel(2);
    }

    if (entry.page === "561") {
      assert.equal(meta.subpageCount, 6);
      assert.equal(meta.cycleSeconds, 2);
    }

    if (entry.page === "568") {
      const pal = JSON.parse(engine.getPaletteState());
      assert.equal(pal.clut[17], "#335544");
      assert.equal(pal.clut[18], "#778866");
      // Row 6 checkerboard: light square a8 (col 7) bg=18, dark square b8 (col 10) bg=17
      assert.equal(frame[(6 * 40 + 7) * 8 + 2], 18);
      assert.equal(frame[(6 * 40 + 10) * 8 + 2], 17);
      engine.setRenderLevel(1);
      const frameL1 = engine.renderFrame(sub, "  P568  ", "568", "Sun 06 Dec", "18:55/00", false, false, true, false);
      assert.equal(frameL1[(6 * 40 + 7) * 8 + 2], 0);
      engine.setRenderLevel(2);
    }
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
    aberdeen: 3,
    edinburgh: 4,
    belfast: 8,
    newcastle: 5,
    manchester: 9,
    stafford: 8,
    cambridge: 10,
    cardiff: 10,
    london: 11,
    exeter: 12,
    wind_kmh: 19,
    summary: "BBC WEATHER  LIVE 00:50  TEMP C  1/2",
  }),
);
assert(liveWeatherTti.includes("PN,40101") && liveWeatherTti.includes("PN,40102"));
assert(liveWeatherTti.includes("1C TO 12C") && liveWeatherTti.includes("WIND 19KMH"));
assert(liveWeatherTti.includes("/s/")); // Cornwall/South-West coastline intact on row 21!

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

const liveFxTti = compileLiveFxTti(
  JSON.stringify({
    date: "2026-12-06",
    usd: 1.275,
    eur: 1.204,
    jpy: 191.2,
    chf: 1.121,
    aud: 1.972,
    cad: 1.848,
  }),
);
assert(liveFxTti.includes("PN,22000"));

// Verify live WebSocket packet ingestion path (wsBeginPage + wsIngestPacket)
engine.wsBeginPage(0x100, 0x8000, true);
const wsRow1 = new Uint8Array(40).fill(0x20);
wsRow1[0] = 0x03;
wsRow1[1] = 0x4c; // 'L'
wsRow1[2] = 0x49; // 'I'
wsRow1[3] = 0x56; // 'V'
wsRow1[4] = 0x45; // 'E'
engine.wsIngestPacket(1, 1, wsRow1);
const wsFrame = engine.renderFrame(0, "  P100  ", "100", "          ", "        ", false, false, true, true);
assert.equal(wsFrame[(1 * 40 + 1) * 8 + 6], 0x4c);

console.log(
  `WASM smoke OK: verified ${manifest.pages.length} pages (${tel.frames_transferred} subpage frames, ${tel.t_states.toLocaleString()} 8085 T-states).`,
);
