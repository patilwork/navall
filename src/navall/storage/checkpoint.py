"""Checkpoint management for resumable backfill runs."""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

from navall import config

CHECKPOINT_FILE = "backfill_checkpoint.json"


def _checkpoint_path(root: Path | None = None) -> Path:
    return config.state_dir(root) / CHECKPOINT_FILE


def read_checkpoint(root: Path | None = None) -> dict[str, str] | None:
    """Read the backfill checkpoint. Returns None if no checkpoint exists."""
    path = _checkpoint_path(root)
    if not path.exists():
        return None
    return json.loads(path.read_text())  # type: ignore[no-any-return]


def write_checkpoint(
    last_completed_date: date,
    run_id: str,
    root: Path | None = None,
) -> Path:
    """Write a backfill checkpoint after successfully processing a date."""
    path = _checkpoint_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "last_completed_date": last_completed_date.isoformat(),
        "run_id": run_id,
        "updated_at": datetime.now().isoformat(),
    }
    path.write_text(json.dumps(data, indent=2))
    return path


def clear_checkpoint(root: Path | None = None) -> None:
    """Remove the checkpoint file."""
    path = _checkpoint_path(root)
    if path.exists():
        path.unlink()
