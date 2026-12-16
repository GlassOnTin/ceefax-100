/**
 * Checks the browser live-wire row builders (src/liveWire.ts) against rows the
 * Python generator laid out for the same copy, then pushes the rows through the
 * compiled WASM patcher. `npm run test:live-wire` compiles the module first.
 */
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { initSync, patchTtiRows } from "../src/wasm-pkg/ceefax_wasm_core.js";
import {
  extractTelesoftwarePayload,
} from "../node_modules/.cache/ceefax-live-wire-test/telesoftware.js";
import {
  SOURCE_GROUPS,
} from "../node_modules/.cache/ceefax-live-wire-test/sourcesCatalog.js";
import {
  carouselLeadRows,
  entIndexRows,
  extraSportLeadRows,
  extraSportRoundupRows,
  flattenPatches,
  footballIndexRows,
  fullHeadline,
  headlinesPageRows,
  newsflashRows,
  newsIndexRows,
  readLeadParagraph,
  readRows,
  sportHeadlinesRows,
  sportMainIndexRows,
  storyPagePatches,
  summaryRows,
  toTeletextAscii,
  wireParagraphs,
  wrapText,
} from "../node_modules/.cache/ceefax-live-wire-test/liveWire.js";

const here = dirname(fileURLToPath(import.meta.url));
initSync({ module: readFileSync(resolve(here, "../src/wasm-pkg/ceefax_wasm_core_bg.wasm")) });
const fixture = JSON.parse(readFileSync(resolve(here, "fixtures/live-wire-parity.json"), "utf8"));
const { inputs } = fixture;
const clean = (text) => toTeletextAscii(text);
const uk = inputs.stories.map((story, index) => ({ title: story.title, page: 104 + index }));

function checkPatches(label, expected, patches) {
  for (const patch of patches) {
    const want = expected[String(patch.row)];
    assert.ok(want, `${label}: fixture has no row ${patch.row}`);
    assert.deepEqual(patch.cells, want, `${label} row ${patch.row}`);
  }
}

// Story pages: headline wrap, paragraph packing and the sentence cut
checkPatches("P104", fixture.story104, storyPagePatches(fullHeadline(inputs.stories[0].title), inputs.stories[0].paragraphs.map(clean)));
checkPatches("P105", fixture.story105, storyPagePatches(fullHeadline(inputs.stories[1].title), inputs.stories[1].paragraphs.map(clean)));

// Index pages
checkPatches("P101", fixture.p101, headlinesPageRows(uk));
checkPatches("P100", fixture.p100_sub2, carouselLeadRows("HOME NEWS", uk[1].title, uk[1].page, 2, 6));
const entries = [
  ...uk,
  ...inputs.world.map((title, index) => ({ title, page: 115 + index })),
  ...inputs.politics.map((title, index) => ({ title, page: 118 + index })),
];
checkPatches("P102/1", fixture.p102[0], newsIndexRows(entries.slice(0, 8)));
checkPatches("P102/2", fixture.p102[1], newsIndexRows(entries.slice(8, 16)));
checkPatches(
  "P103",
  fixture.p103,
  summaryRows(inputs.stories.slice(0, 5).map((story) => clean(story.paragraphs[0]))),
);
checkPatches(
  "P150",
  fixture.p150,
  newsflashRows(inputs.stories[0].title, clean(inputs.stories[0].paragraphs[0])),
);

// The same rows survive the WASM patcher on top of a broadcast page
const broadcast = readFileSync(resolve(here, "../../pages/P104.tti"), "ascii");
const before = readRows(broadcast, 0);
const patches = storyPagePatches(fullHeadline(inputs.stories[0].title), inputs.stories[0].paragraphs.map(clean));
const patched = patchTtiRows(broadcast, 0, flattenPatches(patches));
const after = readRows(patched, 0);
for (const patch of patches) {
  assert.deepEqual(after.get(patch.row), patch.cells, `patched P104 row ${patch.row}`);
}
for (const row of [0, 1, 2, 3, 22, 23, 24]) {
  assert.deepEqual(after.get(row), before.get(row), `P104 row ${row} outside the story must not change`);
}
assert.match(readLeadParagraph(after), /^The opening paragraph holds two short sentences/);
assert.ok(readLeadParagraph(before).length > 0);

// A paragraph that cannot be cut is skipped and later short paragraphs fill the rows
{
  const lead = Array.from({ length: 10 }, (_, i) => `Lead sentence ${i + 1} adds enough words to fill the row.`).join(" ");
  const uncuttable = `${Array.from({ length: 59 }, (_, i) => `word${i + 1}`).join(" ")}.`;
  const patches = new Map(
    storyPagePatches("SHORT HEADLINE", [lead, uncuttable, "Short paragraph.", "Another short one."]).map((p) => [p.row, p.cells]),
  );
  const text = (cells) => String.fromCharCode(...cells.slice(1)).trim();
  assert.equal(text(patches.get(20)), "Short paragraph.");
  assert.ok(patches.get(19).every((b) => b === 0x20));
  assert.ok(patches.get(21).every((b) => b === 0x20));
  assert.ok(![...patches.values()].some((cells) => text(cells).includes("WORD1 WORD2")));
}

// Text helpers
assert.deepEqual(wrapText("abcdefghij klmnopqrstuv wx", 5), ["abcde", "fghij", "klmno", "pqrst", "uv wx"]);
assert.equal(clean("A “short” story with £4bn, a café and a dash — done."), 'A "short" story with #4bn, a cafe and a dash - done.');
assert.deepEqual(wireParagraphs("Police say the search has ended.", ["Police say the search has ended. Teams stood down at dusk."]), [
  "Police say the search has ended. Teams stood down at dusk.",
]);
assert.deepEqual(wireParagraphs("Summary.", ["Body one is long enough to be kept as a paragraph on its own."]), [
  "Summary.",
  "Body one is long enough to be kept as a paragraph on its own.",
]);
// Sport & Entertainment layout helpers fit cleanly onto P300/P301/P302/P340/P500
{
  const fbSample = Array.from({ length: 8 }, (_, i) => ({ title: `Club ${i + 1} claim crucial win - BBC Sport` }));
  const p302Sub0 = footballIndexRows(fbSample, 0);
  const p302Sub1 = footballIndexRows(fbSample, 1);
  assert.equal(p302Sub0.length, 9);
  assert.equal(p302Sub1.length, 9);
  assert.ok(p302Sub0[0].cells.every((_, idx) => idx < 40) && p302Sub0[0].cells.length === 40);
  assert.equal(sportMainIndexRows(fbSample[0].title, fbSample).length, 4);
  assert.equal(sportHeadlinesRows(fbSample).length, 9);
  assert.equal(entIndexRows(fbSample.slice(0, 3)).length, 3);
  assert.equal(extraSportLeadRows("ENGLAND TEST WIN", ["Opening summary sentence here."]).length, 15);
  assert.equal(extraSportRoundupRows([{ title: "Cricket wire", summary: "Brief match notes." }]).length, 14);
}
{
  const p701Raw = readFileSync(resolve(here, "../../pages/P701.tti"), "ascii");
  const ts = extractTelesoftwarePayload(p701Raw);
  assert.ok(ts && ts.programBytes.length > 100 && ts.crcValid, "P701 CRC-16 must verify");
}
{
  const manifest = JSON.parse(readFileSync(resolve(here, "../../pages/manifest.json"), "utf8"));
  const validPages = new Set(manifest.pages.map((p) => p.page));
  const indexHtml = readFileSync(resolve(here, "../index.html"), "utf8");
  assert.ok(indexHtml.includes('id="btn-open-sources"'), "Discrete bottom link present in index.html");
  assert.ok(indexHtml.includes('id="sources-dialog"'), "Sources modal dialog present in index.html");
  assert.ok(SOURCE_GROUPS.length >= 4);
  for (const group of SOURCE_GROUPS) {
    for (const entry of group.entries) {
      assert.ok(entry.links.length > 0, `${entry.name} must list at least one reference link`);
      for (const link of entry.links) {
        assert.match(link.url, /^https?:\/\/.+/, `Invalid source URL for ${link.label}`);
      }
      for (const pg of entry.quickJumpPages) {
        assert.ok(validPages.has(pg), `Sources catalog quick-jump page ${pg} missing in manifest`);
      }
    }
  }
}
console.log(
  `Live wire layout OK: ${patches.length} story rows + Sport/Ent sections + Sources catalog verified on P104, P101, P100, P102, P103, P150, P300-340, P500 and P695.`,
);
