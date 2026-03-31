"""Unit tests for config and path management."""

from pathlib import Path

from navall.config import (
    amfi_history_raw_dir,
    amfi_raw_dir,
    curated_dir,
    data_dir,
    gaps_report,
    mfapi_raw_dir,
    nav_history_dir,
    project_root,
    raw_dir,
    reports_dir,
    schemes_parquet,
    staging_dir,
    state_dir,
)


class TestPaths:
    def test_project_root_finds_pyproject(self) -> None:
        root = project_root()
        assert (root / "pyproject.toml").exists()

    def test_data_dir_structure(self) -> None:
        root = project_root()
        assert data_dir(root) == root / "data"
        assert raw_dir(root) == root / "data" / "raw"
        assert staging_dir(root) == root / "data" / "staging"
        assert curated_dir(root) == root / "data" / "curated"

    def test_amfi_paths(self) -> None:
        root = Path("/tmp/test-navall")
        assert amfi_raw_dir(root) == root / "data" / "raw" / "amfi"
        assert amfi_history_raw_dir(root) == root / "data" / "raw" / "amfi" / "history"

    def test_mfapi_path(self) -> None:
        root = Path("/tmp/test-navall")
        assert mfapi_raw_dir(root) == root / "data" / "raw" / "mfapi"

    def test_curated_paths(self) -> None:
        root = Path("/tmp/test-navall")
        assert schemes_parquet(root) == root / "data" / "curated" / "schemes.parquet"
        assert nav_history_dir(root) == root / "data" / "curated" / "nav_history"

    def test_state_and_reports(self) -> None:
        root = Path("/tmp/test-navall")
        assert state_dir(root) == root / "state"
        assert reports_dir(root) == root / "reports"
        assert gaps_report(root) == root / "reports" / "gaps" / "latest.json"
