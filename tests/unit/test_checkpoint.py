"""Unit tests for checkpoint management."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from navall.storage.checkpoint import clear_checkpoint, read_checkpoint, write_checkpoint


class TestCheckpoint:
    def test_no_checkpoint(self, tmp_path: Path) -> None:
        assert read_checkpoint(tmp_path) is None

    def test_write_and_read(self, tmp_path: Path) -> None:
        write_checkpoint(date(2024, 6, 15), "run-001", tmp_path)
        ckpt = read_checkpoint(tmp_path)
        assert ckpt is not None
        assert ckpt["last_completed_date"] == "2024-06-15"
        assert ckpt["run_id"] == "run-001"

    def test_overwrite(self, tmp_path: Path) -> None:
        write_checkpoint(date(2024, 6, 15), "run-001", tmp_path)
        write_checkpoint(date(2024, 6, 16), "run-002", tmp_path)
        ckpt = read_checkpoint(tmp_path)
        assert ckpt is not None
        assert ckpt["last_completed_date"] == "2024-06-16"

    def test_clear(self, tmp_path: Path) -> None:
        write_checkpoint(date(2024, 6, 15), "run-001", tmp_path)
        clear_checkpoint(tmp_path)
        assert read_checkpoint(tmp_path) is None

    def test_clear_nonexistent(self, tmp_path: Path) -> None:
        # Should not raise
        clear_checkpoint(tmp_path)
