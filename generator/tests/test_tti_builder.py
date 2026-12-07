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
        assert len(pages) == 91

        available_hex = {
            f"{parse_and_validate_tti(tti, source_name=name).page_number:03X}"
            for name, tti in pages.items()
        }
        # All 8 BBC Ceefax magazines (100s through 800s) must be populated
        magazines = {h[0] for h in available_hex}
        assert magazines == {"1", "2", "3", "4", "5", "6", "7", "8"}

        # Every Fastext link across all 91 pages must resolve to an existing page (or 8FF)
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
        assert len(p199.subpages) == 3
        for sub in p199.subpages:
            for r in range(5, 18):
                if r in sub.rows:
                    line = render_row_preview(sub.rows[r])
                    for m in re.findall(r"\b([1-8][0-9]{2})\b", line):
                        assert m in available_hex, f"Dead P199 A-Z link: {m}"

        # Magazine sub-indexes (P200, P300, P400, P500, P600, P700) directory rows must resolve
        for idx_page, row_span in [
            ("P300.tti", range(7, 14)),
            ("P400.tti", range(7, 18)),
            ("P500.tti", range(11, 18)),
            ("P600.tti", range(6, 12)),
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
