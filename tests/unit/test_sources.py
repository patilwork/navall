"""Unit tests for source clients — classification, landing, and health checks."""

from __future__ import annotations

import json
from pathlib import Path

from navall.sources.amfi import is_delimited_text, is_html_fallback, save_history_raw, save_raw
from navall.sources.mfapi import save_catalog_raw, save_scheme_raw

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


# ---------------------------------------------------------------------------
# AMFI response classification
# ---------------------------------------------------------------------------


class TestAMFIClassification:
    def test_delimited_snapshot(self) -> None:
        text = (FIXTURES / "amfi_snapshot_sample.txt").read_text()
        assert is_delimited_text(text) is True

    def test_delimited_history(self) -> None:
        text = (FIXTURES / "amfi_history_sample.txt").read_text()
        assert is_delimited_text(text) is True

    def test_html_fallback(self) -> None:
        text = (FIXTURES / "amfi_html_fallback.html").read_text()
        assert is_html_fallback(text) is True
        assert is_delimited_text(text) is False

    def test_plain_text_is_not_html(self) -> None:
        text = (FIXTURES / "amfi_snapshot_sample.txt").read_text()
        assert is_html_fallback(text) is False

    def test_empty_string(self) -> None:
        assert is_delimited_text("") is False
        assert is_html_fallback("") is False


# ---------------------------------------------------------------------------
# Raw file landing
# ---------------------------------------------------------------------------


class TestAMFILanding:
    def test_save_raw(self, tmp_path: Path) -> None:
        content = b"some raw snapshot content"
        path, sha = save_raw(content, "snapshot", root=tmp_path)
        assert path.exists()
        assert path.read_bytes() == content
        assert len(sha) == 64
        assert "snapshot" in path.name

    def test_save_history_raw(self, tmp_path: Path) -> None:
        from datetime import date

        content = b"some historical content"
        d = date(2024, 6, 15)
        path, sha = save_history_raw(content, d, root=tmp_path)
        assert path.exists()
        assert "2024-06-15" in path.name
        assert len(sha) == 64


class TestMFAPILanding:
    def test_save_catalog_raw(self, tmp_path: Path) -> None:
        data = json.dumps([{"schemeCode": 1, "schemeName": "Test"}]).encode()
        path, sha = save_catalog_raw(data, root=tmp_path)
        assert path.exists()
        assert "catalog" in path.name
        assert path.suffix == ".json"

    def test_save_scheme_raw(self, tmp_path: Path) -> None:
        data = json.dumps({"meta": {}, "data": []}).encode()
        path, sha = save_scheme_raw(data, scheme_code=119551, root=tmp_path)
        assert path.exists()
        assert "119551" in path.name
        assert path.suffix == ".json"
