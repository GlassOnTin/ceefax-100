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
  carouselLeadRows,
  flattenPatches,
  fullHeadline,
  headlinesPageRows,
  newsflashRows,
  newsIndexRows,
  readLeadParagraph,
  readRows,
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
console.log(
  `Live wire layout OK: ${patches.length} story rows match the Python generator on P104, P101, P100, P102, P103 and P150.`,
);
