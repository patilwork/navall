"""Unit tests for AMFI text parser."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from navall.parsers.amfi import (
    CATEGORY_RE,
    AMFIParseResult,
    _parse_amfi_date,
    parse_amfi_text,
)

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


# ---------------------------------------------------------------------------
# Date parsing
# ---------------------------------------------------------------------------


class TestDateParsing:
    def test_dd_mon_yyyy(self) -> None:
        assert _parse_amfi_date("15-Dec-2006") == date(2006, 12, 15)

    def test_dd_mon_yyyy_with_spaces(self) -> None:
        assert _parse_amfi_date("  27-Mar-2026  ") == date(2026, 3, 27)

    def test_invalid_date(self) -> None:
        assert _parse_amfi_date("not-a-date") is None

    def test_empty(self) -> None:
        assert _parse_amfi_date("") is None


# ---------------------------------------------------------------------------
# Category regex
# ---------------------------------------------------------------------------


class TestCategoryRegex:
    def test_open_ended(self) -> None:
        m = CATEGORY_RE.match("Open Ended Schemes(Debt Scheme - Banking and PSU Fund)")
        assert m is not None
        assert m.group(1) == "Open Ended Schemes"
        assert m.group(2) == "Debt Scheme - Banking and PSU Fund"

    def test_close_ended(self) -> None:
        m = CATEGORY_RE.match("Close Ended Schemes(Equity Scheme - ELSS)")
        assert m is not None

    def test_with_spaces(self) -> None:
        m = CATEGORY_RE.match(
            "Open Ended Schemes ( Equity Scheme - Large Cap Fund )"
        )
        assert m is not None
        assert m.group(2).strip() == "Equity Scheme - Large Cap Fund"

    def test_fund_house_not_matched(self) -> None:
        assert CATEGORY_RE.match("Aditya Birla Sun Life Mutual Fund") is None

    def test_data_row_not_matched(self) -> None:
        assert CATEGORY_RE.match("119551;INF209KA12Z1;...") is None


# ---------------------------------------------------------------------------
# Snapshot parsing
# ---------------------------------------------------------------------------


class TestSnapshotParsing:
    def test_parse_snapshot_fixture(self) -> None:
        text = (FIXTURES / "amfi_snapshot_sample.txt").read_text()
        result = parse_amfi_text(text, source="amfi_snapshot", raw_file="test.txt")

        assert isinstance(result, AMFIParseResult)
        assert result.row_count == 4
        assert len(result.schemes) == 4
        assert len(result.nav_facts) == 4
        assert len(result.errors) == 0

    def test_fund_house_carried_forward(self) -> None:
        text = (FIXTURES / "amfi_snapshot_sample.txt").read_text()
        result = parse_amfi_text(text, source="amfi_snapshot", raw_file="test.txt")

        # First two schemes are under Aditya Birla
        assert result.schemes[0].fund_house == "Aditya Birla Sun Life Mutual Fund"
        assert result.schemes[1].fund_house == "Aditya Birla Sun Life Mutual Fund"
        # Third scheme is under HDFC
        assert result.schemes[2].fund_house == "HDFC Mutual Fund"

    def test_category_carried_forward(self) -> None:
        text = (FIXTURES / "amfi_snapshot_sample.txt").read_text()
        result = parse_amfi_text(text, source="amfi_snapshot", raw_file="test.txt")

        # First three are debt
        assert result.schemes[0].scheme_category == "Debt Scheme - Banking and PSU Fund"
        assert result.schemes[2].scheme_category == "Debt Scheme - Banking and PSU Fund"
        # Fourth is equity
        assert result.schemes[3].scheme_category == "Equity Scheme - Large Cap Fund"
        assert result.schemes[3].scheme_type == "Open Ended Schemes"

    def test_scheme_codes_correct(self) -> None:
        text = (FIXTURES / "amfi_snapshot_sample.txt").read_text()
        result = parse_amfi_text(text, source="amfi_snapshot", raw_file="test.txt")
        codes = [s.scheme_code for s in result.schemes]
        assert codes == [119551, 119552, 112090, 120587]

    def test_nav_values(self) -> None:
        text = (FIXTURES / "amfi_snapshot_sample.txt").read_text()
        result = parse_amfi_text(text, source="amfi_snapshot", raw_file="test.txt")
        assert result.nav_facts[0].nav == "342.4358"
        assert result.nav_facts[0].nav_date == date(2026, 3, 27)

    def test_isin_dash_normalized(self) -> None:
        text = (FIXTURES / "amfi_snapshot_sample.txt").read_text()
        result = parse_amfi_text(text, source="amfi_snapshot", raw_file="test.txt")
        # HDFC scheme has "-" for div reinvestment ISIN
        hdfc = result.schemes[2]
        assert hdfc.isin_div_reinvestment is None
        assert hdfc.isin_growth == "INF179KA1RZ7"

    def test_row_hashes_populated(self) -> None:
        text = (FIXTURES / "amfi_snapshot_sample.txt").read_text()
        result = parse_amfi_text(text, source="amfi_snapshot", raw_file="test.txt")
        for nf in result.nav_facts:
            assert len(nf.row_hash) == 16

    def test_source_tag(self) -> None:
        text = (FIXTURES / "amfi_snapshot_sample.txt").read_text()
        result = parse_amfi_text(text, source="amfi_snapshot", raw_file="test.txt")
        assert all(nf.source == "amfi_snapshot" for nf in result.nav_facts)


# ---------------------------------------------------------------------------
# History parsing
# ---------------------------------------------------------------------------


class TestHistoryParsing:
    def test_parse_history_fixture(self) -> None:
        text = (FIXTURES / "amfi_history_sample.txt").read_text()
        result = parse_amfi_text(text, source="amfi_history", raw_file="hist.txt")

        assert result.row_count == 2
        assert result.nav_facts[0].nav_date == date(2006, 12, 15)
        assert result.nav_facts[0].source == "amfi_history"

    def test_history_fund_house(self) -> None:
        text = (FIXTURES / "amfi_history_sample.txt").read_text()
        result = parse_amfi_text(text, source="amfi_history", raw_file="hist.txt")
        assert result.schemes[0].fund_house == "Aditya Birla Sun Life Mutual Fund"


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    def test_empty_text(self) -> None:
        result = parse_amfi_text("", source="amfi_snapshot", raw_file="empty.txt")
        assert result.row_count == 0
        assert len(result.errors) == 0

    def test_html_returns_no_rows(self) -> None:
        text = (FIXTURES / "amfi_html_fallback.html").read_text()
        result = parse_amfi_text(text, source="amfi_history", raw_file="html.txt")
        assert result.row_count == 0

    def test_na_nav_skipped(self) -> None:
        text = (
            "Scheme Code;ISIN Div Payout/ ISIN Growth;ISIN Div Reinvestment;"
            "Scheme Name;Net Asset Value;Repurchase Price;Sale Price;Date\n"
            "Test Fund House\n"
            "100;INF123;INF456;Test Fund;N.A.;;;27-Mar-2026\n"
        )
        result = parse_amfi_text(text, source="amfi_snapshot", raw_file="test.txt")
        assert result.row_count == 0
        assert len(result.errors) == 0
