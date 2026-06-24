from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .dates import parse_optional_datetime, to_utc_iso


@dataclass
class RunState:
    last_successful_until_utc: datetime | None = None


def load_state(path: Path) -> RunState:
    if not path.exists():
        return RunState()
    data = json.loads(path.read_text())
    return RunState(last_successful_until_utc=parse_optional_datetime(data.get("last_successful_until_utc")))


def save_state(path: Path, state: RunState) -> None:
    payload = {
        "last_successful_until_utc": to_utc_iso(state.last_successful_until_utc)
        if state.last_successful_until_utc
        else None
    }
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
