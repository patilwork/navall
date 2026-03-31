"""MFAPI source clients — catalog and scheme history fetchers."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

import httpx

from navall import config


class MFAPIClient:
    """HTTP client for MFAPI endpoints."""

    def __init__(self, timeout: float = 30.0) -> None:
        self._timeout = timeout

    def _client(self) -> httpx.Client:
        return httpx.Client(
            timeout=self._timeout,
            follow_redirects=True,
            headers={"User-Agent": "navall/0.1"},
        )

    def fetch_catalog(self) -> httpx.Response:
        """Fetch the full scheme catalog from MFAPI."""
        with self._client() as client:
            return client.get(config.MFAPI_CATALOG_URL)

    def fetch_scheme_history(self, scheme_code: int) -> httpx.Response:
        """Fetch full NAV history for a single scheme from MFAPI."""
        url = config.MFAPI_SCHEME_URL_TEMPLATE.format(scheme_code=scheme_code)
        with self._client() as client:
            return client.get(url)

    def check_health(self) -> dict[str, object]:
        """Quick reachability and signature check for MFAPI endpoints."""
        result: dict[str, object] = {"source": "mfapi", "checked_at": datetime.now().isoformat()}
        try:
            resp = self.fetch_catalog()
            result["catalog_status"] = resp.status_code
            result["catalog_content_type"] = resp.headers.get("content-type", "")
            try:
                data = resp.json()
                result["catalog_is_json_list"] = isinstance(data, list)
                result["catalog_count"] = len(data) if isinstance(data, list) else None
            except (json.JSONDecodeError, ValueError):
                result["catalog_is_json_list"] = False
        except httpx.HTTPError as e:
            result["catalog_error"] = str(e)
        return result


# ---------------------------------------------------------------------------
# Landing helpers
# ---------------------------------------------------------------------------


def save_catalog_raw(content: bytes, root: Path | None = None) -> tuple[Path, str]:
    """Save raw catalog JSON to the MFAPI raw directory."""
    sha = hashlib.sha256(content).hexdigest()
    ts = datetime.now().strftime("%Y%m%dT%H%M%S")
    filename = f"catalog_{ts}.json"
    dest = config.mfapi_raw_dir(root) / filename
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(content)
    return dest, sha


def save_scheme_raw(
    content: bytes, scheme_code: int, root: Path | None = None
) -> tuple[Path, str]:
    """Save raw scheme history JSON to the MFAPI raw directory."""
    sha = hashlib.sha256(content).hexdigest()
    ts = datetime.now().strftime("%Y%m%dT%H%M%S")
    filename = f"scheme_{scheme_code}_{ts}.json"
    dest = config.mfapi_raw_dir(root) / filename
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(content)
    return dest, sha
