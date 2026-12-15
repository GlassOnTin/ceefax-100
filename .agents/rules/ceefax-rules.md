# Ceefax Level 1 Teletext & VBIT2 Workspace Rules

All code, templates, prompts, and generated `.tti` pages in this repository MUST obey these World System Teletext (ETS 300 706 Level 1 / Mullard SAA5050) and VBIT2 constraints.

## 1. Strict 40×25 Level 1 Teletext Grid
- Every display row is **40 columns** (`0`–`39`) across **25 rows** (`0`–`24`):
  - **Row `0` (`OL,0`)**: Page header row — columns `0`–`7` reserved for decoder page/hunt status (`  P100  `), followed by `CEEFAX 1 <ppp> <Day> <dd> <Mon>` and yellow clock `HH:MM/SS` at columns `32`–`39` (preceded by Alpha Yellow `0x03` at column `31`).
  - **Rows `1`–`23` (`OL,1`–`OL,23`)**: Page body (`23 × 40` cells; combined with `OL,24`, the transmitted page packets occupy `24 × 40 = 960` bytes).
  - **Row `24` (`OL,24`)**: Four-colour Fastext bar using **Alpha Red (`0x01`)**, **Alpha Green (`0x02`)**, **Alpha Yellow (`0x03`)**, and **Alpha Cyan (`0x06`)** (never dark Alpha Blue `0x04` on black background, matching BBC Ceefax / ETS 300 706 legibility practice).
- No decoded `OL` row (`0`–`24`) may ever exceed **40 bytes**. Short lines are right-padded with `0x20` spaces to column `39` by decoders, and builder output pads explicitly to 40 decoded cells for deterministic layout.

## 2. Authentic SAA5050 Spacing Attributes & Double-Height Rules
- Every Level 1 control byte (`0x00`–`0x1F`) is a **spacing attribute**: it consumes **1 character cell** on screen, rendered as a space in the current background colour (or the held mosaic sixel when `Hold Mosaics` `0x1E` is active).
- In `.tti` files, control bytes `0x00`–`0x1F` MUST be escaped as two ASCII bytes: `ESC` (`0x1B`) followed by `byte + 0x40` (`0x40`–`0x5F`, i.e. `@`–`_`), matching VBIT2 `TTXLine` (`ch = line[i] & 0x3f`). Raw control bytes `< 0x20` (other than `0x1B` escape prefix and line terminators) are forbidden inside `OL` payloads.
- **Row Start Defaults**: At column `0` of every row, the decoder resets to Alpha White (`0x07`), Steady (`0x09`), Normal Size (`0x0C`), Contiguous Mosaics (`0x19`), Black Background (`0x1C`), and Release Mosaics (`0x1F`).
- **Colour Separation**: Two adjacent words or graphic runs of different colours MUST have at least one spacing control cell between them (the colour-change byte itself provides the 1-cell space).
- **Double-Height (`0x0D` / `ESC M`) Pair Rule**: Any row `N` containing Double Height (`0x0D`) stretches onto row `N+1` (`N <= 22`; `0x0D` is forbidden on rows `23` and `24`). Row `N+1` MUST NOT contain printable foreground text underneath double-height characters (it may be blank or carry matching background colour attributes only).
- **Mosaic Mode (`0x11`–`0x17`) & Blast-Through Alpha**: Sixel mosaic bytes occupy `0x20`–`0x3F` and `0x60`–`0x7F` (`b0`..`b4`, `b6`). Uppercase ASCII `0x40`–`0x5F` (`@`–`_`) remain blast-through alphanumeric characters in mosaic mode; digits `0`–`9` (`0x30`–`0x39`) require switching back to an Alpha colour (`0x01`–`0x07`) first.
- **UK National Option Character Set (`RE,0`)**: Bear in mind SAA5050 UK G0 mappings when encoding ASCII: `#` (`0x23`) renders as `£`, `[` `\` `]` `^` `_` render as `←` `½` `→` `↑` `#`, `` ` `` (`0x60`) renders as horizontal bar `—`, and `{` `|` `}` `~` render as `¼` `‖` `¾` `÷`.

## 3. VBIT2 `.tti` Compliance
- Every `.tti` file MUST be pure 7-bit ASCII (`0x00`–`0x7F`) using standard VBIT2 directives:
  - File preamble: `DE,<description>`, `DS,inserter`, `SP,<filename>`
  - Per-subpage header (with `PN` first so VBIT2 instantiates the `Subpage` before per-subpage flags):
    - `PN,<mppss>` — 5-digit page + 2-digit subpage (`10000` for single-page, `30201`..`30299` for carousels; magazine `1`–`8`)
    - `SC,<ssss>` — 4-digit subcode (`0000` for single-page; sequential BCD-hex `0001`..`0079` for multi-subpage carousels per ETS 300 706 Annex A.1)
    - `PS,8000` (or `8040` etc. — bit `0x8000` `TRANSMITPAGE` MUST be set or VBIT2 skips transmission)
    - `CT,<seconds>,T` (or `,C`) — cycle timer (`1`–`255`)
    - `RE,0` — UK region / G0 character table (`0`)
  - Body lines: `OL,0,<header>` through `OL,24,<fastext>`
  - Fastext packet `X/27/0`: `FL,<red>,<green>,<yellow>,<cyan>,<link5>,<index>` — MUST always contain **all 6 comma-separated hex page numbers** (use `8FF` for unused slots, `100` for index) because VBIT2 `File::LoadTTI` reads 6 fields unconditionally.

## 4. Authentic 1980s BBC Ceefax Editorial Style & Aesthetic
- **Typography & Copy**:
  - **Story pages** (one article per page: `P104`–`P119`, `P154`, `P201`–`P203`, `P303`–`P310`, `P501`–`P526`): single-height **Yellow (`0x03`) ALL CAPS headline wrapped at 39 characters** from `OL,4` (3 rows maximum), with body copy starting on the very next row — no blank row and no mosaic divider under the headline. The headline is never cut to fit; up to 117 characters (3 x 39) are kept, ending on a whole word.
  - Story copy wraps at **39 characters after one colour cell**. The lead paragraph is White, the rest Cyan, with one blank row between paragraphs. Whole paragraphs are packed in reading order down to `OL,21`; a paragraph that will not fit whole is cut after its leading whole sentences. Paragraph count is limited by the screen, not a fixed cap. Rows `22`–`23` carry the footer banners.
  - **Index pages** (`P100`, `P101`, `P300`, `P302`, `P500`, ...) keep the lead headline in **Double-Height White (`0x0D`)** or **Yellow (`0x03` + `0x0D`)** ALL CAPS (1–2 double-height pairs max); the 35-character index lead line is for these pages and the headline lists.
  - Strict **38-character** maximum text wrap on indented, boxed, or two-column directory lines.
  - **Zero emojis, zero Markdown, zero curly quotes/Unicode punctuation**, and dry, concise BBC Ceefax sub-editor phrasing (active verbs, UK spelling, numerals for figures, `£` via `#` `0x23`).
- **Colour Discipline**:
  -BBC1 Ceefax signature palette: White/Blue/Yellow mastheads, Yellow section labels & index titles, White body copy and 3-digit page numbers, Cyan secondary info (scorers, sub-notes, weather map), Green sport mastheads, Red urgent/Fastext accents.

## 5. Safe Client-Side Live Mode
- Never embed a cloud `GEMINI_API_KEY` or secret in `/web` or committed files.
- Browser-side AI generation runs strictly through Chrome's on-device `LanguageModel` API when `LanguageModel.availability()` allows it, constrained by JSON Schema (`responseConstraint`) and validated through the WASM `.tti` generator before display.
- Live news in the browser (`web/src/liveWire.ts`) fetches BBC pages through public web relays and keeps their text in `localStorage`. It sends only public BBC addresses, embeds no key, never shortens a story the broadcast already carries, and patches a page only in the rows that carry live copy.
