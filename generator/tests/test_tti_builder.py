"""Phase 1 verification suite for Level 1 Teletext, VBIT2 .tti, and starter templates."""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from generator.tti_builder import (
    COLS,
    P401_TEMP_SLOTS,
    Ctrl,
    FastextLinks,
    PageSpec,
    SubpageSpec,
    TTIValidationError,
    bcd_subcode,
    bitmap_to_mosaics,
    build_tti,
    decode_tti_ol,
    encode_cells_to_ol,
    esc,
    format_banner_row,
    format_coloured_text_row,
    format_fastext_ol24,
    format_header_ol0,
    inject_p401_temperatures,
    parse_and_validate_tti,
    render_row_preview,
    sanitize_teletext_text,
    sixel_byte,
    wrap_ceefax_text,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TEMPLATES_DIR = REPO_ROOT / "templates"
PAGES_DIR = REPO_ROOT / "pages"


class TestSpacingControlAndEscapes:
    def test_all_32_control_codes_round_trip_vbit2_mask(self) -> None:
        for code in range(0x00, 0x20):
            escaped = esc(code)
            assert len(escaped) == 2
            assert ord(escaped[0]) == 0x1B
            assert 0x40 <= ord(escaped[1]) <= 0x5F
            # Matches VBIT2 ttxline.cpp: ch = line[i] & 0x3f
            assert (ord(escaped[1]) & 0x3F) == code
            decoded = decode_tti_ol(escaped, pad=False)
            assert decoded == [code]

    def test_spacing_attributes_consume_one_column_cell(self) -> None:
        # 1 (Yellow) + 4 ("NEWS") + 1 (White) + 3 ("101") = 9 cells
        payload = f"{esc(Ctrl.ALPHA_YELLOW)}NEWS{esc(Ctrl.ALPHA_WHITE)}101"
        raw_cells = decode_tti_ol(payload, pad=False)
        assert len(raw_cells) == 9
        assert raw_cells[0] == Ctrl.ALPHA_YELLOW
        assert raw_cells[5] == Ctrl.ALPHA_WHITE
        padded = decode_tti_ol(payload, pad=True)
        assert len(padded) == COLS

    def test_41_decoded_cells_rejected(self) -> None:
        too_wide = f"{esc(Ctrl.ALPHA_YELLOW)}" + ("A" * 40)  # 1 + 40 = 41 cells
        with pytest.raises(TTIValidationError, match="41 cells wide"):
            decode_tti_ol(too_wide)

    def test_40_decoded_cells_with_multiple_escapes_accepted(self) -> None:
        # 5 escaped attributes (10 ASCII bytes -> 5 cells) + 35 printable chars = 40 cells
        exact_40 = (esc(Ctrl.ALPHA_CYAN) * 5) + ("X" * 35)
        assert len(exact_40) == 45  # raw ASCII length > 40 due to ESC pairs
        cells = decode_tti_ol(exact_40, pad=False)
        assert len(cells) == COLS

    @pytest.mark.parametrize(
        "bad_payload",
        [
            "Hello\x1b",          # dangling ESC
            "Hello\x1b!",         # invalid follower 0x21 outside 0x40..0x5F
            "Hello\x1b`",         # invalid follower 0x60 outside 0x40..0x5F
            "Hello\x07World",     # unescaped raw control byte < 0x20
            "Price \u00a35",      # unmapped raw non-ASCII in OL
        ],
    )
    def test_malformed_escapes_and_non_ascii_rejected(self, bad_payload: str) -> None:
        with pytest.raises(TTIValidationError):
            decode_tti_ol(bad_payload)


class TestSixelsAndUKCharacterSet:
    def test_sixel_bit_encoding(self) -> None:
        assert sixel_byte(0, 0, 0, 0, 0, 0) == 0x20
        assert sixel_byte(1, 1, 0, 0, 0, 0) == 0x23  # '#' top bar
        assert sixel_byte(0, 0, 1, 1, 0, 0) == 0x2C  # ',' middle bar
        assert sixel_byte(0, 0, 0, 0, 1, 1) == 0x70  # 'p' bottom bar (b4 | b6)
        assert sixel_byte(1, 1, 1, 1, 1, 1) == 0x7F  # full 2x3 block

    def test_bitmap_to_mosaics_round_trip(self) -> None:
        mosaics = bitmap_to_mosaics(["##..", "..##", "####"])
        assert len(mosaics) == 2
        assert ord(mosaics[0]) == sixel_byte(1, 1, 0, 0, 1, 1)
        assert ord(mosaics[1]) == sixel_byte(0, 0, 1, 1, 1, 1)

    def test_uk_g0_sanitization_and_emoji_rejection(self) -> None:
        assert sanitize_teletext_text(" Ticket £12½ — “fast” ") == ' Ticket #12\\ - "fast" '
        with pytest.raises(TTIValidationError, match="Forbidden"):
            sanitize_teletext_text("Breaking news \U0001f525")

    def test_wrap_ceefax_text_enforces_38_col_budget(self) -> None:
        para = (
            "Strong north-westerly gales will sweep across northern Scotland "
            "overnight before easing by dawn tomorrow."
        )
        wrapped = wrap_ceefax_text(para, width=38)
        assert len(wrapped) == 3
        assert all(len(line) <= 38 for line in wrapped)


class TestLevel1HardwareAndVBIT2Validation:
    def _minimal_valid_spec(self, rows_override: dict[int, str] | None = None) -> PageSpec:
        rows = {
            0: format_header_ol0(0x101),
            1: format_coloured_text_row(Ctrl.ALPHA_WHITE, "BBC CEEFAX TEST LINE"),
            24: format_fastext_ol24("News", "Sport", "Weather", "Index"),
        }
        if rows_override:
            rows.update(rows_override)
        return PageSpec(
            page_number=0x101,
            description="Unit Test Page",
            subpages=[
                SubpageSpec(
                    rows=rows,
                    fastext=FastextLinks(0x102, 0x302, 0x401, 0x100),
                )
            ],
        )

    def test_double_height_requires_blank_following_row(self) -> None:
        bad_spec = self._minimal_valid_spec(
            {
                4: format_coloured_text_row(Ctrl.DOUBLE_HEIGHT, "HEADLINE"),
                5: format_coloured_text_row(Ctrl.ALPHA_WHITE, "Collision on N+1"),
            }
        )
        with pytest.raises(TTIValidationError, match="beneath double-height row 4"):
            build_tti(bad_spec)

    def test_double_height_forbidden_on_row_23(self) -> None:
        bad_spec = self._minimal_valid_spec(
            {23: format_coloured_text_row(Ctrl.DOUBLE_HEIGHT, "TOO LOW")}
        )
        with pytest.raises(TTIValidationError, match="overflows body grid"):
            build_tti(bad_spec)

    def test_vbit2_requires_6_fastext_links_and_transmit_bit(self) -> None:
        valid_tti = build_tti(self._minimal_valid_spec())

        # 4-link FL would cause VBIT2 getline(',', ...) to swallow subsequent lines
        four_link_tti = valid_tti.replace(
            "FL,102,302,401,100,8FF,100", "FL,102,302,401,100"
        )
        with pytest.raises(TTIValidationError, match="exactly 6 hex links"):
            parse_and_validate_tti(four_link_tti)

        # Missing 0x8000 TRANSMITPAGE bit causes VBIT2 to skip subpage transmission
        no_tx_tti = valid_tti.replace("PS,8000", "PS,0040")
        with pytest.raises(TTIValidationError, match="0x8000 TRANSMITPAGE"):
            parse_and_validate_tti(no_tx_tti)

    def test_bcd_subcode_follows_ets_300_706_annex_a1(self) -> None:
        assert bcd_subcode(1, 1) == "0000"
        assert bcd_subcode(1, 12) == "0001"
        assert bcd_subcode(9, 12) == "0009"
        assert bcd_subcode(10, 12) == "0010"  # BCD tens, NOT hex 000A!
        assert bcd_subcode(12, 12) == "0012"


class TestStarterTemplatesAndPages:
    EXPECTED_TEMPLATES = [
        "P100_index.tti",
        "P302_football.tti",
        "P401_uk_weather_map.tti",
        "P888_tribute.tti",
    ]

    @pytest.mark.parametrize("filename", EXPECTED_TEMPLATES)
    def test_starter_template_valid_40_col_and_fastext_cyan(self, filename: str) -> None:
        path = TEMPLATES_DIR / filename
        assert path.is_file(), f"Missing template {path}"
        raw_bytes = path.read_bytes()
        assert all(b <= 0x7F for b in raw_bytes), "Template must be pure 7-bit ASCII"

        parsed = parse_and_validate_tti(raw_bytes.decode("ascii"), source_name=filename)
        for sub in parsed.subpages:
            assert sub.page_status & 0x8000
            assert sub.fastext is not None
            assert len(sub.fastext) == 6
            for row_num, cells in sub.rows.items():
                assert 0 <= row_num <= 24
                assert len(cells) == COLS
            # Verify Row 24 uses Red (1), Green (2), Yellow (3), and Cyan (6) - never Blue (4)
            row24_ctrls = [c for c in sub.rows[24] if c < 0x20]
            assert row24_ctrls == [
                Ctrl.ALPHA_RED,
                Ctrl.ALPHA_GREEN,
                Ctrl.ALPHA_YELLOW,
                Ctrl.ALPHA_CYAN,
            ]

    def test_p100_index_links_match_spec(self) -> None:
        parsed = parse_and_validate_tti(
            (TEMPLATES_DIR / "P100_index.tti").read_text(encoding="ascii"),
            source_name="P100_index.tti",
        )
        assert parsed.page_number == 0x100
        assert len(parsed.subpages) == 1
        assert parsed.subpages[0].fastext == (0x101, 0x302, 0x401, 0x550, 0x8FF, 0x100)

    def test_p302_football_is_two_subpage_carousel(self) -> None:
        parsed = parse_and_validate_tti(
            (TEMPLATES_DIR / "P302_football.tti").read_text(encoding="ascii"),
            source_name="P302_football.tti",
        )
        assert parsed.page_number == 0x302
        assert [s.subcode for s in parsed.subpages] == ["0001", "0002"]

    def test_p401_weather_map_separated_cyan_mosaics_and_11_slots(self) -> None:
        raw_p401 = (TEMPLATES_DIR / "P401_uk_weather_map.tti").read_text(encoding="ascii")
        parsed = parse_and_validate_tti(raw_p401, source_name="P401_uk_weather_map.tti")
        assert parsed.page_number == 0x401
        assert len(P401_TEMP_SLOTS) == 11

        rows = parsed.subpages[0].rows
        # Every map row (2..22) activates MOSAIC_CYAN + SEPARATED_MOSAICS, with HOLD_MOSAICS seams
        for map_row in range(2, 23):
            assert Ctrl.MOSAIC_CYAN in rows[map_row]
            assert Ctrl.SEPARATED_MOSAICS in rows[map_row]
        assert any(Ctrl.HOLD_MOSAICS in rows[r] for r in range(2, 23))

        # Test injecting negative, single-digit, and double-digit temperatures across all 11 cities
        new_temps = {
            "inverness": -3,
            "aberdeen": 0,
            "edinburgh": 2,
            "belfast": 7,
            "newcastle": 6,
            "manchester": 11,
            "stafford": 9,
            "cambridge": 12,
            "cardiff": 14,
            "london": 16,
            "exeter": 15,
        }
        updated_tti = inject_p401_temperatures(raw_p401, new_temps)
        updated = parse_and_validate_tti(updated_tti, source_name="P401_updated")
        updated_rows = updated.subpages[0].rows

        for region, expected_temp in new_temps.items():
            r, c = P401_TEMP_SLOTS[region]
            assert Ctrl.ALPHA_WHITE in (updated_rows[r][c - 1], updated_rows[r][c - 2])
            slot_text = chr(updated_rows[r][c]) + chr(updated_rows[r][c + 1])
            assert slot_text == f"{expected_temp:2d}"
            assert updated_rows[r][c + 2] == Ctrl.MOSAIC_CYAN

    def test_p888_tribute_conceal_reveal_and_8085_rom(self) -> None:
        raw_p888 = (TEMPLATES_DIR / "P888_tribute.tti").read_text(encoding="ascii")
        parsed = parse_and_validate_tti(raw_p888, source_name="P888_tribute.tti")
        assert parsed.page_number == 0x888
        assert [s.subcode for s in parsed.subpages] == ["0001", "0002"]

        # Subpage 1 row 19 uses CONCEAL (0x18): hidden until REVEAL is pressed
        row19 = parsed.subpages[0].rows[19]
        assert Ctrl.CONCEAL in row19
        hidden_view = render_row_preview(row19, reveal=False)
        revealed_view = render_row_preview(row19, reveal=True)
        assert "STILL ON AIR" not in hidden_view
        assert "STILL ON AIR" in revealed_view

        # Subpage 2 documents the 960-byte (03C0H) 8085 VRAM copy routine
        sub2_text = "\n".join(
            render_row_preview(parsed.subpages[1].rows[r]) for r in range(10, 19)
        )
        assert "03C0H" in sub2_text
        assert "SAA5050" in sub2_text

    def test_pages_directory_and_manifest_in_sync(self) -> None:
        manifest = json.loads((PAGES_DIR / "manifest.json").read_text(encoding="utf-8"))
        assert len(manifest["pages"]) >= 4
        for entry in manifest["pages"]:
            tti_file = PAGES_DIR / entry["file"]
            assert tti_file.is_file()
            parsed = parse_and_validate_tti(
                tti_file.read_text(encoding="ascii"), source_name=entry["file"]
            )
            assert f"{parsed.page_number:03X}" == entry["page"]
            assert len(parsed.subpages) == entry["subpages"]

    def test_offline_broadcast_generates_full_zero_dead_link_carousel(self) -> None:
        import re
        from generator.broadcast import generate_full_carousel

        pages = generate_full_carousel(offline=True, use_llm=False)
        assert len(pages) == 118

        available_hex = {
            f"{parse_and_validate_tti(tti, source_name=name).page_number:03X}"
            for name, tti in pages.items()
        }
        # All 8 BBC Ceefax magazines (100s through 800s) must be populated
        magazines = {h[0] for h in available_hex}
        assert magazines == {"1", "2", "3", "4", "5", "6", "7", "8"}

        # Every Fastext link across all 109 pages must resolve to an existing page (or 8FF)
        for name, tti in pages.items():
            parsed = parse_and_validate_tti(tti, source_name=name)
            for sub in parsed.subpages:
                assert sub.fastext is not None
                for link in sub.fastext[:4]:
                    hex_code = f"{link:03X}"
                    if hex_code != "8FF":
                        assert hex_code in available_hex, (
                            f"{name} Fastext link {hex_code} missing from carousel"
                        )

        # Every 3-digit page listed on P100 directory rows (9..21) and P199 A-Z rows (5..17) must exist
        p100 = parse_and_validate_tti(pages["P100.tti"], source_name="P100.tti")
        assert len(p100.subpages) == 6
        for r in range(9, 22):
            line = render_row_preview(p100.subpages[0].rows[r])
            for m in re.findall(r"\b([1-8][0-9]{2})\b", line):
                assert m in available_hex, f"Dead P100 directory link: {m}"

        p199 = parse_and_validate_tti(pages["P199.tti"], source_name="P199.tti")
        assert len(p199.subpages) == 4
        for sub in p199.subpages:
            for r in range(5, 18):
                if r in sub.rows:
                    line = render_row_preview(sub.rows[r])
                    for m in re.findall(r"\b([1-8][0-9]{2})\b", line):
                        assert m in available_hex, f"Dead P199 A-Z link: {m}"

        # Magazine sub-indexes (P300, P400, P500, P600) directory rows must resolve
        for idx_page, row_span in [
            ("P300.tti", range(7, 14)),
            ("P400.tti", range(7, 19)),
            ("P500.tti", range(11, 20)),
            ("P600.tti", range(6, 13)),
        ]:
            parsed_idx = parse_and_validate_tti(pages[idx_page], source_name=idx_page)
            for r in row_span:
                if r in parsed_idx.subpages[0].rows:
                    line = render_row_preview(parsed_idx.subpages[0].rows[r])
                    for m in re.findall(r"\b([1-8][0-9]{2})\b", line):
                        assert m in available_hex, f"Dead {idx_page} link: {m}"

        # Verify Brainbox Fastext Quiz (P540->P541->P542->P543->P544, wrong->P545->P540)
        quiz_chain = [
            ("P540.tti", 1, 0x541),  # Green
            ("P541.tti", 2, 0x542),  # Yellow
            ("P542.tti", 0, 0x543),  # Red
            ("P543.tti", 3, 0x544),  # Cyan
        ]
        for q_file, win_btn, next_hex in quiz_chain:
            q_parsed = parse_and_validate_tti(pages[q_file], source_name=q_file)
            fl = q_parsed.subpages[0].fastext
            assert fl is not None
            assert fl[win_btn] == next_hex
            for btn in range(4):
                if btn != win_btn:
                    assert fl[btn] == 0x545
        p545 = parse_and_validate_tti(pages["P545.tti"], source_name="P545.tti")
        assert p545.subpages[0].fastext[0] == 0x540

        # Verify Jokes (P546), Mosaic Art Gallery (P560), Chess (P568), Shipping (P404), Telesoftware (P700/701)
        p546 = parse_and_validate_tti(pages["P546.tti"], source_name="P546.tti")
        assert len(p546.subpages) == 3
        assert any(Ctrl.CONCEAL in row for row in p546.subpages[0].rows.values())

        p560 = parse_and_validate_tti(pages["P560.tti"], source_name="P560.tti")
        assert len(p560.subpages) == 4
        assert "OL,28," in pages["P560.tti"]

        p568 = parse_and_validate_tti(pages["P568.tti"], source_name="P568.tti")
        assert "1.Qh6!" not in render_row_preview(p568.subpages[0].rows[17], reveal=False)
        assert "1.Qh6!" in render_row_preview(p568.subpages[0].rows[17], reveal=True)
        assert "OL,28," in pages["P568.tti"]
        assert "OL,26," in pages["P568.tti"]

        p561 = parse_and_validate_tti(pages["P561.tti"], source_name="P561.tti")
        assert len(p561.subpages) == 6
        assert p561.subpages[0].cycle_time == 2
        assert Ctrl.FLASH in p561.subpages[0].rows[19]

        p420 = parse_and_validate_tti(pages["P420.tti"], source_name="P420.tti")
        assert len(p420.subpages) == 2

        p403 = parse_and_validate_tti(pages["P403.tti"], source_name="P403.tti")
        assert len(p403.subpages) == 4

        p141 = parse_and_validate_tti(pages["P141.tti"], source_name="P141.tti")
        p142 = parse_and_validate_tti(pages["P142.tti"], source_name="P142.tti")
        assert len(p141.subpages) >= 2 and len(p142.subpages) >= 2

        p559 = parse_and_validate_tti(pages["P559.tti"], source_name="P559.tti")
        assert len(p559.subpages) == 1

        p551 = parse_and_validate_tti(pages["P551.tti"], source_name="P551.tti")
        assert len(p551.subpages) == 1

        p589 = parse_and_validate_tti(pages["P589.tti"], source_name="P589.tti")
        p590 = parse_and_validate_tti(pages["P590.tti"], source_name="P590.tti")
        assert len(p589.subpages) == 3 and len(p590.subpages) == 2

        p606 = parse_and_validate_tti(pages["P606.tti"], source_name="P606.tti")
        assert len(p606.subpages) == 2

        p404 = parse_and_validate_tti(pages["P404.tti"], source_name="P404.tti")
        assert len(p404.subpages) == 2

        assert "|ACEEFAX1|" in pages["P701.tti"]

        p550 = parse_and_validate_tti(pages["P550.tti"], source_name="P550.tti")
        assert len(p550.subpages) == 12
        assert p550.subpages[9].subcode == "0010"
        assert p550.subpages[11].subcode == "0012"

        # Verify Level 2.5 OL,28 + OL,26 packets on P402 and ws_relay Hamming encoders
        assert "OL,28," in pages["P402.tti"]
        assert "OL,26," in pages["P402.tti"]
        from generator.ws_relay import encode_x27_0_packet, hamming_24_18_encode

        h24 = hamming_24_18_encode(0x2C30F)
        assert len(h24) == 3
        x27 = encode_x27_0_packet(1, (0x101, 0x302, 0x401, 0x550, 0x8FF, 0x100))
        assert len(x27) == 40


class TestStoryPageDensity:
    """Story pages: single-height headline at row 4 and whole-paragraph copy to row 21."""

    # Shape of a current BBC News article page: body copy in rich-text blocks,
    # captions inside <figcaption>, navigation outside <article>.
    BBC_ARTICLE = (
        "<html><body><header><nav><p>BBC Homepage Skip to content</p></nav></header>"
        "<article><header><p>Published 9 December 2026</p></header>"
        "<figure><figcaption><p>Image caption, the court where it happened</p></figcaption></figure>"
        '<div data-block="text"><div data-testid="rich-text"><div class="RichText">'
        "<p>The opening paragraph of the story, long enough to be kept as real body copy.</p>"
        "<p>The second paragraph mentions an off-site link "
        '<a href="/x">with a hidden label</a><span class="visually-hidden">, external</span>'
        " before the sentence ends.</p>"
        "<p>Sign up for our weekly newsletter and more headlines from the newsroom.</p>"
        "<p>Short.</p>"
        "<p>A third paragraph of body copy follows the boilerplate and the stub.</p>"
        "</div></div></div>"
        '<div data-block="image"><figure><figcaption><p>Image caption, a file photo</p>'
        "</figcaption></figure></div></article>"
        "<footer><p>Follow BBC on Google News and Instagram</p></footer></body></html>"
    )

    STORY_PAGES = (
        [f"P{n}.tti" for n in range(104, 120)]
        + [f"P{n}.tti" for n in range(201, 204)]
        + [f"P{n}.tti" for n in range(303, 311)]
        + [f"P{n}.tti" for n in range(501, 504)]
        + ["P526.tti"]
    )

    def _row_text(self, cells: list[int]) -> str:
        return render_row_preview(cells, reveal=True).replace("£", "#").strip()

    def test_bbc_extractor_reads_body_blocks_and_skips_chrome_and_captions(self) -> None:
        from generator.sub_editor import extract_bbc_paragraphs

        paras = extract_bbc_paragraphs(self.BBC_ARTICLE)
        assert paras == [
            "The opening paragraph of the story, long enough to be kept as real body copy.",
            "The second paragraph mentions an off-site link with a hidden label before the sentence ends.",
            "A third paragraph of body copy follows the boilerplate and the stub.",
        ]

        # Legacy pages wrapped paragraphs in data-component="text-block" divs
        legacy = (
            "<article><p>Navigation text that predates the article body wrapper.</p>"
            '<div data-component="text-block" class="x"><p>Legacy text block paragraph, '
            'long enough to count as body copy for the page.</p></div></article>'
        )
        assert extract_bbc_paragraphs(legacy) == [
            "Legacy text block paragraph, long enough to count as body copy for the page."
        ]

        # Unmarked markup falls back to <p> inside <article>, still skipping captions
        unmarked = (
            "<p>Page chrome outside the article, long enough to look like a paragraph.</p>"
            "<article><figcaption><p>Caption text inside the article, long enough too.</figcaption>"
            "<p>Unmarked article paragraph that is long enough to be body copy here.</p></article>"
        )
        assert extract_bbc_paragraphs(unmarked) == [
            "Unmarked article paragraph that is long enough to be body copy here."
        ]

    def test_bbc_fetch_never_falls_back_to_page_chrome(self, monkeypatch: pytest.MonkeyPatch) -> None:
        import io
        import urllib.request

        from generator import sub_editor

        class _Resp(io.BytesIO):
            def __enter__(self) -> "_Resp":
                return self

            def __exit__(self, *exc: object) -> None:
                return None

        def fake_urlopen(req: object, timeout: float = 0) -> _Resp:
            page = "<html><body><p>BBC Homepage Skip to content News Sport</p></body></html>"
            return _Resp(page.encode("utf-8"))

        monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
        assert sub_editor.fetch_bbc_article_paragraphs("https://www.bbc.co.uk/news/articles/x1y2") == []

    def test_wire_paragraphs_are_uncapped_and_de_duplicated(self) -> None:
        from generator.sub_editor import split_wire_paragraphs

        words = [
            "ferry", "harbour", "tide", "gull", "pier", "sunset", "wind", "herring", "buoy", "deck",
            "cabin", "net", "sailor", "fog", "horn", "mast", "rope", "engine", "compass", "wave",
            "skipper", "quay", "lighthouse", "anchorage",
        ]
        # Six paragraphs with disjoint vocabulary, each longer than the old 148-char cap
        body = [" ".join(words[4 * i : 4 * i + 4] * 7).strip() for i in range(6)]
        out = split_wire_paragraphs("Summary sentence.", extra_sentences=body)
        assert out == ["Summary sentence."] + body  # summary plus all six, in order
        assert len(out[1]) > 148  # no 148-character cap either

        # The BBC often repeats the RSS summary as the article's opening paragraph:
        # the fuller article paragraph replaces the summary in place.
        assert split_wire_paragraphs(
            "Police say the search has ended.",
            extra_sentences=["Police say the search has ended. Teams stood down at dusk."],
        ) == ["Police say the search has ended. Teams stood down at dusk."]
        assert split_wire_paragraphs(
            "Police say the search has ended.",
            extra_sentences=["Police say the search has ended.", "Crews left the site."],
        ) == ["Police say the search has ended.", "Crews left the site."]

    def test_full_headline_keeps_whole_words_within_three_rows(self) -> None:
        from generator.sub_editor import STORY_HEADLINE_MAX, full_headline

        assert (
            full_headline("Police reveal name of boy, 4, found dead in pond")
            == "POLICE REVEAL NAME OF BOY, 4, FOUND DEAD IN POND"
        )
        assert (
            full_headline("Councils warn adding BBC levy to council tax could see non-payment rise - BBC News")
            == "COUNCILS WARN ADDING BBC LEVY TO COUNCIL TAX COULD SEE NON-PAYMENT RISE"
        )
        huge = full_headline("word " * 40)
        assert len(huge) <= STORY_HEADLINE_MAX
        assert huge.endswith("WORD")
        assert len(wrap_ceefax_text(huge, 39)) <= 3

    def test_story_rows_fill_the_page_in_reading_order(self) -> None:
        from generator.feeds.news import build_story_rows

        lead = "Lead sentence one. Lead sentence two runs on for a while longer than one row of copy."
        long_para = " ".join(f"Sentence number {n} carries the story forward a little." for n in range(1, 15))
        rows = build_story_rows(
            "COUNCILS WARN ADDING BBC LEVY TO COUNCIL TAX COULD SEE NON-PAYMENT RISE",
            [lead, long_para],
        )

        assert set(rows) == set(range(4, 22))  # every row from the masthead to the footer is used
        assert self._row_text(decode_tti_ol(rows[4])).startswith("COUNCILS WARN")
        assert self._row_text(decode_tti_ol(rows[5])).endswith("NON-PAYMENT RISE")
        for r in range(4, 22):
            cells = decode_tti_ol(rows[r])
            assert len(cells) == COLS
            assert Ctrl.DOUBLE_HEIGHT not in cells
            if cells[0] == 0x20:
                assert cells == [0x20] * COLS  # the only uncoloured rows are blank gaps
            elif cells[0] != Ctrl.ALPHA_YELLOW:
                assert cells[0] in (Ctrl.ALPHA_WHITE, Ctrl.ALPHA_CYAN)

        assert decode_tti_ol(rows[6])[0] == Ctrl.ALPHA_WHITE  # lead paragraph under the headline
        gap = next(r for r in range(6, 22) if decode_tti_ol(rows[r]) == [0x20] * COLS)
        assert decode_tti_ol(rows[gap + 1])[0] == Ctrl.ALPHA_CYAN
        assert self._row_text(decode_tti_ol(rows[21])).endswith(".")  # cut at a sentence

    def test_story_rows_keep_a_short_story_whole(self) -> None:
        from generator.feeds.news import build_story_rows

        rows = build_story_rows("SHORT HEADLINE", ["One sentence.", "Another sentence."])
        assert set(rows) == {4, 5, 6, 7}  # headline, lead, one blank gap, follow-up
        assert decode_tti_ol(rows[5])[0] == Ctrl.ALPHA_WHITE
        assert decode_tti_ol(rows[6]) == [0x20] * COLS
        assert self._row_text(decode_tti_ol(rows[7])) == "Another sentence."
        assert decode_tti_ol(rows[7])[0] == Ctrl.ALPHA_CYAN

    def test_later_short_paragraphs_fill_rows_a_long_sentence_cannot(self) -> None:
        from generator.feeds.news import build_story_rows

        lead = " ".join(f"Lead sentence {n} adds enough words to fill the row." for n in range(1, 11))
        uncuttable = " ".join(f"word{n}" for n in range(1, 60)) + "."  # one sentence, far too long to fit
        rows = build_story_rows("SHORT HEADLINE", [lead, uncuttable, "Short paragraph.", "Another short one."])
        # The lead ends on row 18, the gap follows, and the short paragraph that
        # comes after the uncuttable one takes the last free row.
        assert self._row_text(decode_tti_ol(rows[20])) == "Short paragraph."
        assert decode_tti_ol(rows[19]) == [0x20] * COLS
        assert 21 not in rows
        all_text = " ".join(self._row_text(decode_tti_ol(c)) for c in rows.values())
        assert "WORD1 WORD2" not in all_text

    def test_lead_story_rewrites_keep_every_paragraph(self) -> None:
        from generator.feeds.news import FALLBACK_STORIES, apply_lead_story_rewrites
        from generator.sub_editor import WireArticle

        base = [
            WireArticle(
                title=fb.title,
                headline_35=fb.headline_35,
                short_index_35=fb.short_index_35,
                category=fb.category,
                paragraphs=list(fb.paragraphs),
                url="https://www.bbc.co.uk/news/articles/abc",
            )
            for fb in FALLBACK_STORIES[:2]
        ]
        rewritten = apply_lead_story_rewrites(
            base,
            {
                "stories": [
                    {
                        "headline": "A full headline that runs well past the old 35 character lead line",
                        "headline_35": "A FULL HEADLINE THAT RUNS",
                        "short_index_35": "A full headline that runs",
                        "paragraphs": [f"Paragraph {i} of the rewrite." for i in range(6)] + ["", "   "],
                    }
                ]
            },
        )
        assert rewritten[0].paragraphs == [f"Paragraph {i} of the rewrite." for i in range(6)]
        assert (
            rewritten[0].story_headline()
            == "A FULL HEADLINE THAT RUNS WELL PAST THE OLD 35 CHARACTER LEAD LINE"
        )
        assert rewritten[0].headline_35 == "A FULL HEADLINE THAT RUNS"
        assert rewritten[0].url == base[0].url
        assert rewritten[1] is base[1]
        assert apply_lead_story_rewrites(base, None) == base
        assert apply_lead_story_rewrites(base, {"stories": [{"paragraphs": []}]})[0] is base[0]

    def test_offline_story_pages_use_the_single_height_layout(self) -> None:
        from generator.broadcast import generate_full_carousel

        pages = generate_full_carousel(offline=True, use_llm=False)
        for name in self.STORY_PAGES:
            parsed = parse_and_validate_tti(pages[name], source_name=name)
            rows = parsed.subpages[0].rows
            assert rows[4][0] == Ctrl.ALPHA_YELLOW, name
            for r in range(4, 22):
                assert Ctrl.DOUBLE_HEIGHT not in rows.get(r, []), f"{name} row {r}"
            text = " ".join(self._row_text(rows[r]) for r in range(4, 22) if r in rows)
            assert "BBC Homepage" not in text and "Skip to content" not in text


class TestOtherChannelTribute:
    """P571-P588: the daily colour-button quiz chain and the tribute feature pages."""

    QUESTION_PAGES = [f"P{n}.tti" for n in range(572, 584)]

    @staticmethod
    def _text(cells: list[int]) -> str:
        preview = render_row_preview(cells, reveal=True)
        for arrow, bracket in ("\u2190[", "\u2192]"):  # UK G0 renders [ and ] as arrows
            preview = preview.replace(arrow, bracket)
        return " ".join(preview.replace("\u00a3", "#").split())

    def test_daily_quiz_is_fixed_per_day_and_changes_with_the_date(self) -> None:
        from datetime import date

        from generator.feeds.other_channels import (
            QUIZ_POOL,
            QUIZ_QUESTION_COUNT,
            daily_quiz,
        )

        first = daily_quiz(date(2026, 12, 9))
        assert first == daily_quiz(date(2026, 12, 9))
        assert len(first) == QUIZ_QUESTION_COUNT == 12
        assert len({question for question, _, _ in first}) == 12
        pool = {question: (options, correct) for question, options, correct in QUIZ_POOL}
        assert len(pool) == len(QUIZ_POOL) >= 36
        for question, options, correct in first:
            original, right = pool[question]
            assert sorted(options) == sorted(original)
            assert options[correct] == original[right]
        assert len({correct for _, _, correct in first}) == 4  # right answers use every colour
        assert first != daily_quiz(date(2026, 12, 10))

    def test_quiz_pages_advance_only_on_the_colour_of_the_right_answer(self) -> None:
        from generator.broadcast import generate_full_carousel
        from generator.feeds.other_channels import QUIZ_POOL, QUIZ_SCORE, QUIZ_WRONG

        pages = generate_full_carousel(offline=True, use_llm=False)
        pool = {question: (options, correct) for question, options, correct in QUIZ_POOL}
        for name in self.QUESTION_PAGES:
            sub = parse_and_validate_tti(pages[name], source_name=name).subpages[0]
            rows = sub.rows
            question = " ".join(self._text(rows[r]) for r in (7, 8, 9) if r in rows)
            options, correct = pool[question]
            shown = []
            for row in (10, 12, 14, 16):
                colour, option = self._text(rows[row])[1:].split("]", 1)
                shown.append((colour, option.strip()))
            assert [colour for colour, _ in shown] == ["RED", "GREEN", "YELLOW", "CYAN"]
            assert sorted(option for _, option in shown) == sorted(options)

            forward = QUIZ_SCORE if name == "P583.tti" else int(str(int(name[1:4]) + 1), 16)
            winners = [i for i in range(4) if sub.fastext[i] == forward]
            assert len(winners) == 1, name
            assert shown[winners[0]][1] == options[correct], name
            assert all(sub.fastext[i] == QUIZ_WRONG for i in range(4) if i != winners[0]), name
            # the Fastext bar repeats the four answers, cut on a whole word if needed
            spans = ((1, 9), (10, 19), (20, 29), (30, 40))
            for (_, option), (a, b) in zip(shown, spans):
                label = "".join(chr(c) for c in rows[24][a:b] if c >= 0x20).strip()
                assert label and option.startswith(label), name

    def test_quiz_end_pages_and_tribute_pages_link_together(self) -> None:
        from generator.broadcast import generate_full_carousel
        from generator.feeds.other_channels import (
            PIXEL_PRESS,
            QUIZ_FIRST,
            QUIZ_WRONG,
            SOUND_CHECK,
            TELETEXT_HISTORY,
            TRIBUTE_INDEX,
        )

        pages = generate_full_carousel(offline=True, use_llm=False)
        wrong = parse_and_validate_tti(pages["P584.tti"], source_name="P584.tti").subpages[0]
        assert wrong.fastext[0] == QUIZ_FIRST
        assert any(Ctrl.CONCEAL in row for row in wrong.rows.values())
        score = parse_and_validate_tti(pages["P585.tti"], source_name="P585.tti").subpages[0]
        assert score.fastext[0] == QUIZ_FIRST

        index = parse_and_validate_tti(pages["P571.tti"], source_name="P571.tti").subpages[0]
        assert index.rows[0][2:6] == [ord(c) for c in "P571"]  # header preview names the page
        index_text = " ".join(self._text(index.rows[r]) for r in range(3, 22) if r in index.rows)
        for dialled in ("572", "586", "587", "588"):
            assert dialled in index_text
        assert index.fastext[:4] == (QUIZ_FIRST, PIXEL_PRESS, SOUND_CHECK, TELETEXT_HISTORY)

        for name in ("P586.tti", "P587.tti", "P588.tti"):
            parsed = parse_and_validate_tti(pages[name], source_name=name)
            assert len(parsed.subpages) == 3
            for sub in parsed.subpages:  # every subpage carries its own footer
                assert {22, 23, 24} <= set(sub.rows)
        hidden = parse_and_validate_tti(pages["P586.tti"], source_name="P586.tti").subpages[2]
        assert any(Ctrl.CONCEAL in row for row in hidden.rows.values())

        # Both directory indexes lead to the tribute index
        p100 = parse_and_validate_tti(pages["P100.tti"], source_name="P100.tti").subpages[0]
        assert "571" in self._text(p100.rows[20])
        p500 = parse_and_validate_tti(pages["P500.tti"], source_name="P500.tti").subpages[0]
        assert "571" in self._text(p500.rows[17])
        assert pages["P571.tti"].count(f"FL,{TRIBUTE_INDEX:03X}") == 0  # no page links to itself needlessly


# Inputs for the browser "live wire" port of the news layouts. The expected rows
# are stored in web/scripts/fixtures/live-wire-parity.json, which the Node test
# scripts/live-wire-test.ts checks the TypeScript builders against.
LIVE_WIRE_FIXTURE = REPO_ROOT / "web" / "scripts" / "fixtures" / "live-wire-parity.json"
LIVE_WIRE_INPUTS: dict = {
    "stories": [
        {
            "title": "Councils warn adding BBC levy to council tax could see non-payment rise - BBC News",
            "paragraphs": [
                "The opening paragraph holds two short sentences. Both are kept whole.",
                " ".join(f"Sentence number {n} carries the story forward a little." for n in range(1, 15)),
            ],
        },
        {
            "title": "Police reveal name of boy, 4, found dead in pond",
            "paragraphs": [
                "A “short” story with £4bn, a café and a dash — done.",
                "The second paragraph is also short.",
            ],
        },
    ]
    + [
        {
            "title": title,
            "paragraphs": [f"First paragraph of the story about {title.lower()[:20]}.", "Second paragraph follows."],
        }
        for title in (
            "Man City judgement: clubs face new rules on related-party loans",
            "Andrew Tate charged in UK",
            "NI numbers stolen in Hargreaves Lansdown cyber attack",
            "Mother of Henry Nowak's killer refused bail",
            "Winter gales sweep northern Britain",
            "Rare winter geese arrive on Solway Firth in record numbers",
            "Coastal defences completed in Kent",
            "Universities launch open chip lab scheme",
            "Sleeper carriages finish refit",
        )
    ],
    "world": [
        "Israel's Eisenkot expands coalition ahead of vote as deal agreed with ultra-Orthodox party",
        "Iran in public shutdown over flu outbreak and gas shortages",
        "Diana's iconic 'revenge dress' sells for $5.8m at New York auction",
    ],
    "politics": [
        "Prime Minister's questions: Burnham says “no” to household levy",
        "Commons debates regional grid upgrade plan",
    ],
}


def live_wire_expected_rows() -> dict:
    """Rows the Python generator lays out for `LIVE_WIRE_INPUTS`, keyed like the fixture."""
    from generator.broadcast import _build_p100_carousel
    from generator.feeds.news import build_news_pages
    from generator.sub_editor import (
        WireArticle,
        compress_headline_35,
        full_headline,
        shorten_index_title,
        to_ceefax_ascii,
    )
    from generator.tti_builder import parse_and_validate_tti

    def article(title: str, paragraphs: list[str], category: str) -> WireArticle:
        return WireArticle(
            title=to_ceefax_ascii(title),
            headline_35=compress_headline_35(title, 35),
            headline=full_headline(title),
            short_index_35=shorten_index_title(title, 35),
            category=category,
            paragraphs=[to_ceefax_ascii(p) for p in paragraphs],
        )

    stories = LIVE_WIRE_INPUTS["stories"]
    uk = [article(s["title"], s["paragraphs"], "HOME NEWS") for s in stories]
    world = [article(t, ["World paragraph one is kept whole."], "WORLD NEWS") for t in LIVE_WIRE_INPUTS["world"]]
    politics = [article(t, ["Politics paragraph one is kept whole."], "POLITICS") for t in LIVE_WIRE_INPUTS["politics"]]
    # P154 and P160 need at least one story each but are not part of the fixture
    filler = [article(f"Filler story {n}", ["Filler paragraph."], "SCI-TECH") for n in range(4)]
    pages = build_news_pages(
        {"uk": uk, "world": world, "politics": politics, "scitech": filler[:2], "regions": filler}
    )

    def rows_of(tti: str, subpage: int, wanted: list[int]) -> dict:
        parsed = parse_and_validate_tti(tti)
        sub = parsed.subpages[subpage]
        return {str(r): list(sub.rows.get(r, [0x20] * COLS)) for r in wanted}

    p100 = _build_p100_carousel((TEMPLATES_DIR / "P100_index.tti").read_text(encoding="ascii"), uk)
    return {
        "inputs": LIVE_WIRE_INPUTS,
        "story104": rows_of(pages["P104.tti"], 0, list(range(4, 22))),
        "story105": rows_of(pages["P105.tti"], 0, list(range(4, 22))),
        "p101": rows_of(pages["P101.tti"], 0, [4] + list(range(7, 20))),
        "p100_sub2": rows_of(p100, 1, [5, 6]),
        "p102": [rows_of(pages["P102.tti"], sub, list(range(6, 21))) for sub in (0, 1)],
        "p103": rows_of(pages["P103.tti"], 0, list(range(6, 21))),
        "p150": rows_of(pages["P150.tti"], 0, [19, 20, 21]),
    }


def write_live_wire_fixture() -> None:
    """Regenerate web/scripts/fixtures/live-wire-parity.json after a deliberate layout change."""
    import json

    LIVE_WIRE_FIXTURE.parent.mkdir(parents=True, exist_ok=True)
    LIVE_WIRE_FIXTURE.write_text(json.dumps(live_wire_expected_rows(), separators=(",", ":")) + "\n", encoding="utf-8")


class TestLiveWireFixture:
    def test_live_wire_fixture_matches_the_generator(self) -> None:
        import json

        assert LIVE_WIRE_FIXTURE.is_file(), (
            "live-wire-parity.json is missing; run "
            "python -c 'from generator.tests.test_tti_builder import write_live_wire_fixture; write_live_wire_fixture()'"
        )
        stored = json.loads(LIVE_WIRE_FIXTURE.read_text(encoding="utf-8"))
        assert stored == live_wire_expected_rows(), (
            "The generator's news layout changed; regenerate the live-wire fixture so the "
            "TypeScript port in web/src/liveWire.ts is checked against the new rows"
        )


class TestEnhancementsGroups1To4:
    """Verify rotating banks, Acorn BBC BASIC II CRC, and X/26 colour helpers."""

    def test_rotating_banks_and_telesoftware_crc(self) -> None:
        from datetime import date, timedelta
        from generator.feeds.features import (
            _CHESS_BANK,
            _JOKE_SETS,
            _RECIPE_BANK,
            _build_p546_jokes_and_riddles,
            _build_p558_recipe,
            _build_p568_chess,
        )
        from generator.feeds.heritage import (
            _P701_PROGRAM_LINES,
            _build_p701_telesoftware_block,
            _ccitt_crc16,
            _encode_bbc_basic_ii,
        )
        from generator.feeds.other_channels import _build_p589_megazine, _build_p590_park_avenue

        # All joke, recipe & chess banks validate cleanly via date rotation
        assert len(_JOKE_SETS) >= 4
        assert len(_RECIPE_BANK) >= 7
        assert len(_CHESS_BANK) >= 8
        p546 = parse_and_validate_tti(_build_p546_jokes_and_riddles(offline=False))
        p558 = parse_and_validate_tti(_build_p558_recipe(offline=False))
        p568 = parse_and_validate_tti(_build_p568_chess(offline=False))
        assert len(p546.subpages) == 3 and len(p558.subpages) == 1 and len(p568.subpages) == 1

        # Consecutive days on Mega-Zine & Park Avenue remain valid & rotate content
        d1 = date(2026, 12, 15)
        d2 = d1 + timedelta(days=1)
        assert _build_p589_megazine(d1) != _build_p589_megazine(d2)
        assert _build_p590_park_avenue(d1) != _build_p590_park_avenue(d2)

        # P701 Acorn BBC BASIC II tokenized bytecode starts/ends with 0x0D..0x0DFF and verifies CCITT CRC-16
        raw = _encode_bbc_basic_ii(_P701_PROGRAM_LINES)
        assert raw[0] == 0x0D and raw[-2:] == b"\x0d\xff"
        crc_hex = f"{_ccitt_crc16(raw):04X}"
        p701_txt = _build_p701_telesoftware_block()
        assert f"|Z|CRC={crc_hex}|EOF|" in p701_txt
        parsed = parse_and_validate_tti(p701_txt)
        assert len(parsed.subpages) == 2

    def test_grok_structured_output_dispatch(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from unittest.mock import patch
        from generator.feeds.horoscopes import ZODIAC_SIGNS, build_horoscope_pages
        from generator.sub_editor import _to_openai_json_schema

        sample = {
            "type": "OBJECT",
            "properties": {
                "predictions": {
                    "type": "ARRAY",
                    "items": {
                        "type": "OBJECT",
                        "properties": {"sign": {"type": "STRING"}},
                        "required": ["sign"],
                    },
                }
            },
            "required": ["predictions"],
        }
        converted = _to_openai_json_schema(sample)
        assert converted["type"] == "object"
        assert converted["additionalProperties"] is False
        assert converted["properties"]["predictions"]["items"]["type"] == "object"

        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        monkeypatch.delenv("XAI_API_KEY", raising=False)
        monkeypatch.setenv("GROK_API_KEY", "xai-test-key")
        monkeypatch.setenv("CEEFAX_LLM_PROVIDER", "auto")

        mock_reply = {
            "predictions": [
                {
                    "sign": sign,
                    "prediction": f"{sign.title()} readers should check tea stocks and tidy the radio shack.",
                }
                for sign, _, _ in ZODIAC_SIGNS
            ]
        }

        class _FakeResp:
            def __init__(self, body: bytes) -> None:
                self._body = body

            def __enter__(self) -> "_FakeResp":
                return self

            def __exit__(self, *args: object) -> None:
                return None

            def read(self) -> bytes:
                return self._body

        captured_auth: list[str] = []

        def fake_urlopen(req: object, timeout: float = 20.0) -> _FakeResp:
            captured_auth.append(getattr(req, "headers", {}).get("Authorization", ""))
            payload = json.dumps(
                {"choices": [{"message": {"content": json.dumps(mock_reply)}}]}
            ).encode("utf-8")
            return _FakeResp(payload)

        with patch("generator.sub_editor.urllib.request.urlopen", side_effect=fake_urlopen):
            pages = build_horoscope_pages(use_llm=True)

        assert captured_auth == ["Bearer xai-test-key"]
        p550 = parse_and_validate_tti(pages["P550.tti"], source_name="P550.tti")
        assert len(p550.subpages) == 12
        assert "tea stocks" in render_row_preview(p550.subpages[0].rows[8])

    def test_p695_includes_data_sources_subpage(self) -> None:
        from generator.feeds.heritage import _build_p695_bbc_info

        p695 = parse_and_validate_tti(_build_p695_bbc_info(), source_name="P695.tti")
        assert len(p695.subpages) == 2
        sub2_txt = "\n".join(
            render_row_preview(row) for row in p695.subpages[1].rows.values()
        )
        for token in ("BBC RSS", "ESPN", "Open-Meteo", "Env Agency", "Grok", "Bedstead", "VBIT2"):
            assert token in sub2_txt
