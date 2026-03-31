"""AMFI source clients — snapshot and historical daily fetchers."""

from __future__ import annotations

import hashlib
from datetime import date, datetime
from pathlib import Path

import httpx

from navall import config


def _date_to_amfi_fmt(d: date) -> str:
    """Convert a date to AMFI's DD-Mon-YYYY format, e.g. 15-Dec-2006."""
    return d.strftime("%d-%b-%Y")


# ---------------------------------------------------------------------------
# Response classification
# ---------------------------------------------------------------------------


def is_delimited_text(content: str) -> bool:
    """Return True if the response body looks like a semicolon-delimited AMFI dump."""
    return any(line.count(";") >= 3 for line in content.split("\n")[:20])


def is_html_fallback(content: str) -> bool:
    """Return True if the response body is HTML (legacy/non-data page)."""
    stripped = content.strip()[:500].lower()
    return "<html" in stripped or "<!doctype" in stripped


# ---------------------------------------------------------------------------
# Fetchers
# ---------------------------------------------------------------------------


class AMFIClient:
    """HTTP client for AMFI endpoints."""

    def __init__(self, timeout: float = 30.0) -> None:
        self._timeout = timeout

    def _client(self) -> httpx.Client:
        return httpx.Client(
            timeout=self._timeout,
            follow_redirects=True,
            headers={"User-Agent": "navall/0.1"},
        )

    def fetch_snapshot(self) -> httpx.Response:
        """Fetch the current NAVAll.txt snapshot."""
        with self._client() as client:
            return client.get(config.AMFI_SNAPSHOT_URL)

    def fetch_history(self, d: date) -> httpx.Response:
        """Fetch the historical all-fund dump for a single date."""
        url = config.AMFI_HISTORY_URL_TEMPLATE.format(date=_date_to_amfi_fmt(d))
        with self._client() as client:
            return client.get(url)

    def check_health(self) -> dict[str, object]:
        """Quick reachability and signature check for AMFI endpoints."""
        result: dict[str, object] = {"source": "amfi", "checked_at": datetime.now().isoformat()}
        try:
            resp = self.fetch_snapshot()
            body = resp.text[:2000]
            result["snapshot_status"] = resp.status_code
            result["snapshot_content_type"] = resp.headers.get("content-type", "")
            result["snapshot_is_delimited"] = is_delimited_text(body)
            result["snapshot_url"] = str(resp.url)
        except httpx.HTTPError as e:
            result["snapshot_error"] = str(e)
        return result


# ---------------------------------------------------------------------------
# Landing helpers
# ---------------------------------------------------------------------------


def save_raw(content: bytes, label: str, root: Path | None = None) -> tuple[Path, str]:
    """Save raw bytes to the AMFI raw directory. Returns (path, sha256)."""
    sha = hashlib.sha256(content).hexdigest()
    ts = datetime.now().strftime("%Y%m%dT%H%M%S")
    filename = f"{label}_{ts}.txt"
    dest = config.amfi_raw_dir(root) / filename
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(content)
    return dest, sha


def save_history_raw(
    content: bytes, d: date, root: Path | None = None
) -> tuple[Path, str]:
    """Save a historical daily dump to the AMFI history raw directory."""
    sha = hashlib.sha256(content).hexdigest()
    ts = datetime.now().strftime("%Y%m%dT%H%M%S")
    filename = f"{d.isoformat()}_{ts}.txt"
    dest = config.amfi_history_raw_dir(root) / filename
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(content)
    return dest, sha
