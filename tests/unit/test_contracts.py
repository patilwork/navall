"""Unit tests for canonical contract models."""

from datetime import date

from navall.contracts import FetchManifestEntry, GapEntry, NAVFact, Scheme


class TestScheme:
    def test_minimal_scheme(self) -> None:
        s = Scheme(
            scheme_code=119551,
            scheme_name="Aditya BSL FTP - Sr CY - DP-Growth",
            fund_house="Aditya Birla Sun Life Mutual Fund",
        )
        assert s.scheme_code == 119551
        assert s.is_active_guess is True
        assert s.isin_growth is None

    def test_scheme_with_isins(self) -> None:
        s = Scheme(
            scheme_code=100,
            scheme_name="Test Fund - Growth",
            fund_house="Test AMC",
            isin_growth="INF123456789",
            isin_div_reinvestment="INF987654321",
        )
        assert s.isin_growth == "INF123456789"
        assert s.isin_div_reinvestment == "INF987654321"


class TestNAVFact:
    def test_row_hash_computed(self) -> None:
        f = NAVFact(
            scheme_code=119551,
            nav_date=date(2024, 1, 15),
            nav="25.4321",
            source="amfi_snapshot",
            raw_file="data/raw/amfi/snapshot_20240115.txt",
        )
        assert len(f.row_hash) == 16
        assert f.row_hash != ""

    def test_deterministic_hash(self) -> None:
        kwargs = dict(
            scheme_code=100,
            nav_date=date(2024, 6, 1),
            nav="10.0000",
            source="amfi_history",
            raw_file="data/raw/amfi/history/20240601.txt",
        )
        a = NAVFact(**kwargs)
        b = NAVFact(**kwargs)
        assert a.row_hash == b.row_hash

    def test_nullable_prices(self) -> None:
        f = NAVFact(
            scheme_code=100,
            nav_date=date(2024, 1, 1),
            nav="50.00",
            repurchase_price="49.50",
            sale_price="50.50",
            source="amfi_history",
            raw_file="x.txt",
        )
        assert f.repurchase_price == "49.50"
        assert f.sale_price == "50.50"


class TestFetchManifest:
    def test_minimal_manifest(self) -> None:
        m = FetchManifestEntry(
            run_id="run-001",
            source="amfi_snapshot",
            request_url="https://portal.amfiindia.com/spages/NAVAll.txt",
        )
        assert m.run_id == "run-001"
        assert m.parse_status is None


class TestGapEntry:
    def test_gap_defaults(self) -> None:
        g = GapEntry(
            gap_id="gap-001",
            start_date=date(2005, 1, 1),
            end_date=date(2006, 12, 14),
            reason="AMFI history endpoint returns HTML before 2006-12-15",
            source_attempted="amfi_history",
        )
        assert g.status == "open"
        assert g.scheme_code is None
