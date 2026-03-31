"""Configuration and path management for NAVAll."""

from __future__ import annotations

from pathlib import Path

# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------

AMFI_SNAPSHOT_URL = "https://portal.amfiindia.com/spages/NAVAll.txt"
AMFI_HISTORY_URL_TEMPLATE = (
    "https://portal.amfiindia.com/DownloadNAVHistoryReport_Po.aspx?frmdt={date}"
)
MFAPI_CATALOG_URL = "https://api.mfapi.in/mf"
MFAPI_SCHEME_URL_TEMPLATE = "https://api.mfapi.in/mf/{scheme_code}"

# Earliest date where AMFI history endpoint returns parseable delimited text.
AMFI_HISTORY_EARLIEST_DATE = "2006-12-15"

# ---------------------------------------------------------------------------
# Paths — all relative to a configurable project root
# ---------------------------------------------------------------------------


def project_root() -> Path:
    """Return the project root directory.

    Walks up from this file's location to find pyproject.toml.
    Falls back to cwd if not found.
    """
    anchor = Path(__file__).resolve().parent
    for parent in [anchor, *anchor.parents]:
        if (parent / "pyproject.toml").exists():
            return parent
    return Path.cwd()


def data_dir(root: Path | None = None) -> Path:
    return (root or project_root()) / "data"


def raw_dir(root: Path | None = None) -> Path:
    return data_dir(root) / "raw"


def staging_dir(root: Path | None = None) -> Path:
    return data_dir(root) / "staging"


def curated_dir(root: Path | None = None) -> Path:
    return data_dir(root) / "curated"


def state_dir(root: Path | None = None) -> Path:
    return (root or project_root()) / "state"


def reports_dir(root: Path | None = None) -> Path:
    return (root or project_root()) / "reports"


# ---------------------------------------------------------------------------
# Convenience sub-paths
# ---------------------------------------------------------------------------


def amfi_raw_dir(root: Path | None = None) -> Path:
    return raw_dir(root) / "amfi"


def mfapi_raw_dir(root: Path | None = None) -> Path:
    return raw_dir(root) / "mfapi"


def amfi_history_raw_dir(root: Path | None = None) -> Path:
    return amfi_raw_dir(root) / "history"


def schemes_parquet(root: Path | None = None) -> Path:
    return curated_dir(root) / "schemes.parquet"


def nav_history_dir(root: Path | None = None) -> Path:
    return curated_dir(root) / "nav_history"


def gaps_report(root: Path | None = None) -> Path:
    return reports_dir(root) / "gaps" / "latest.json"


def ensure_dirs(root: Path | None = None) -> None:
    """Create all standard output directories if they don't exist."""
    r = root or project_root()
    for fn in [
        raw_dir, staging_dir, curated_dir, state_dir, reports_dir,
        amfi_raw_dir, mfapi_raw_dir, amfi_history_raw_dir, nav_history_dir,
    ]:
        fn(r).mkdir(parents=True, exist_ok=True)
    (reports_dir(r) / "gaps").mkdir(parents=True, exist_ok=True)
    (reports_dir(r) / "runs").mkdir(parents=True, exist_ok=True)
