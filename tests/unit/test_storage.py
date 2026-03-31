"""Unit tests for storage writers."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pyarrow.parquet as pq

from navall.contracts.nav_fact import NAVFact
from navall.contracts.scheme import Scheme
from navall.storage.writer import (
    write_nav_history_parquet,
    write_run_manifest,
    write_schemes_parquet,
    write_staging_jsonl,
)


def _sample_schemes() -> list[Scheme]:
    return [
        Scheme(
            scheme_code=100,
            scheme_name="Test Fund A - Growth",
            fund_house="Test AMC",
            scheme_type="Open Ended Schemes",
            scheme_category="Equity Scheme - Large Cap Fund",
        ),
        Scheme(
            scheme_code=200,
            scheme_name="Test Fund B - Growth",
            fund_house="Test AMC",
        ),
    ]


def _sample_facts() -> list[NAVFact]:
    return [
        NAVFact(
            scheme_code=100,
            nav_date=date(2024, 6, 15),
            nav="50.1234",
            source="amfi_snapshot",
            raw_file="data/raw/amfi/snap.txt",
        ),
        NAVFact(
            scheme_code=100,
            nav_date=date(2024, 7, 1),
            nav="51.0000",
            source="amfi_history",
            raw_file="data/raw/amfi/history/20240701.txt",
        ),
        NAVFact(
            scheme_code=200,
            nav_date=date(2024, 6, 15),
            nav="10.0000",
            source="amfi_snapshot",
            raw_file="data/raw/amfi/snap.txt",
        ),
    ]


class TestStagingJSONL:
    def test_write_and_read(self, tmp_path: Path) -> None:
        facts = _sample_facts()
        path = write_staging_jsonl(facts, "test_run", root=tmp_path)
        assert path.exists()
        lines = path.read_text().strip().splitlines()
        assert len(lines) == 3
        row = json.loads(lines[0])
        assert row["scheme_code"] == 100
        assert row["nav"] == "50.1234"

    def test_empty_list(self, tmp_path: Path) -> None:
        path = write_staging_jsonl([], "empty", root=tmp_path)
        assert path.exists()
        assert path.read_text() == ""


class TestSchemesParquet:
    def test_write_and_read(self, tmp_path: Path) -> None:
        schemes = _sample_schemes()
        path = write_schemes_parquet(schemes, root=tmp_path)
        assert path.exists()
        assert path.suffix == ".parquet"
        table = pq.read_table(path)
        assert table.num_rows == 2
        assert "scheme_code" in table.column_names
        assert "fund_house" in table.column_names


class TestNAVHistoryParquet:
    def test_partitioned_output(self, tmp_path: Path) -> None:
        facts = _sample_facts()
        paths = write_nav_history_parquet(facts, root=tmp_path)
        # 2 months: 2024-06 and 2024-07
        assert len(paths) == 2
        for p in paths:
            assert p.exists()
            assert p.suffix == ".parquet"
            table = pq.read_table(p)
            assert table.num_rows >= 1

    def test_partition_directory_structure(self, tmp_path: Path) -> None:
        facts = _sample_facts()
        write_nav_history_parquet(facts, root=tmp_path)
        nav_dir = tmp_path / "data" / "curated" / "nav_history"
        assert (nav_dir / "year=2024" / "month=06" / "data.parquet").exists()
        assert (nav_dir / "year=2024" / "month=07" / "data.parquet").exists()

    def test_empty_list(self, tmp_path: Path) -> None:
        paths = write_nav_history_parquet([], root=tmp_path)
        assert paths == []


class TestRunManifest:
    def test_write_manifest(self, tmp_path: Path) -> None:
        entries = [
            {"run_id": "run-001", "source": "amfi_snapshot", "status": 200},
            {"run_id": "run-001", "source": "mfapi_catalog", "status": 200},
        ]
        path = write_run_manifest(entries, "run-001", root=tmp_path)
        assert path.exists()
        data = json.loads(path.read_text())
        assert len(data) == 2
        assert data[0]["run_id"] == "run-001"
