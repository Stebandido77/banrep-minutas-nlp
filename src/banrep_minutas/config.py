"""Load and validate config/config.yaml."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "config.yaml"

VALID_EVENT_KINDS = {"entry", "exit"}
VALID_ROLES = {"codirector", "gerente", "minhacienda"}


@dataclass(frozen=True)
class BoardEvent:
    member: str
    kind: str  # "entry" or "exit"
    date: date
    role: str = "codirector"  # "codirector", "gerente" or "minhacienda"
    confidence: str = ""  # quality of the source: high / medium / low
    source: str = ""
    note: str = ""
    verified: bool = False


@dataclass(frozen=True)
class Config:
    raw: dict[str, Any]
    random_seed: int
    focal_member: str
    transition_meetings: int
    board_events: tuple[BoardEvent, ...]
    root: Path = PROJECT_ROOT

    def path(self, key: str) -> Path:
        """Resolve one of the `paths:` entries relative to the project root."""
        return self.root / self.raw["paths"][key]

    def focal_events(self) -> tuple[BoardEvent, ...]:
        return tuple(
            e for e in self.board_events if e.member == self.focal_member and e.role == "codirector"
        )


def _parse_event(item: dict[str, Any]) -> BoardEvent:
    kind = item["kind"]
    if kind not in VALID_EVENT_KINDS:
        raise ValueError(f"Invalid board event kind: {kind!r}")
    event_date = item["date"]
    if not isinstance(event_date, date):
        raise ValueError(f"Board event date must be YYYY-MM-DD, got {event_date!r}")
    role = item.get("role", "codirector")
    if role not in VALID_ROLES:
        raise ValueError(f"Invalid board event role: {role!r}")
    return BoardEvent(
        member=item["member"],
        kind=kind,
        date=event_date,
        role=role,
        confidence=str(item.get("confidence", "")),
        source=item.get("source", ""),
        note=item.get("note", ""),
        verified=bool(item.get("verified", False)),
    )


def load_config(path: Path | str = DEFAULT_CONFIG_PATH) -> Config:
    with open(path, encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)
    events = tuple(_parse_event(e) for e in raw.get("board_events", []))
    return Config(
        raw=raw,
        random_seed=int(raw["random_seed"]),
        focal_member=raw["focal_member"],
        transition_meetings=int(raw.get("transition_meetings", 1)),
        board_events=events,
    )
