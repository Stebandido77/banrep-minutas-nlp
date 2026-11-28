"""Chronological table around the focal member's exit (docs/decisiones.md D31).

One row per minute, from the last `n` minutes of the focal period to the first `n`
after it: date, format, the three main-spec metrics, and who held the office of
Minister of Finance and the codirector seats at that meeting. It is descriptive:
it lists coincident changes, it does not attribute anything.

Office holders come from `board_events`. A member whose status at a meeting
depends on a date with `verified: false` that lies within `margin_days` of the
meeting is not listed as certain: they go to a separate column with the
unverified date. The unverified dates in the config are known to the month or
the week (D30), so a meeting further away cannot be on the other side of them.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from banrep_minutas.config import BoardEvent, Config

ROLE = "descriptivo"


@dataclass(frozen=True)
class Holders:
    certain: list[str]  # in office, every relevant date verified or far enough
    uncertain: list[str]  # "Name (kind YYYY-MM-DD sin verificar; en el cargo según config: sí/no)"


def holders_at(d: date, events: Sequence[BoardEvent], role: str, margin_days: int) -> Holders:
    """Members of `role` in office on `d` (last event on or before `d` is an entry)."""
    by_member: dict[str, list[BoardEvent]] = {}
    for e in events:
        if e.role == role:
            by_member.setdefault(e.member, []).append(e)
    certain, uncertain = [], []
    for member, evs in by_member.items():
        evs = sorted(evs, key=lambda e: e.date)
        past = [e for e in evs if e.date <= d]
        in_office = bool(past) and past[-1].kind == "entry"
        close = [e for e in evs if not e.verified and abs((e.date - d).days) <= margin_days]
        if close:
            dates = ", ".join(f"{e.kind} {e.date.isoformat()}" for e in close)
            status = "sí" if in_office else "no"
            note = f"{dates} sin verificar; en el cargo según config: {status}"
            uncertain.append(f"{member} ({note})")
        elif in_office:
            certain.append(member)
    return Holders(sorted(certain), sorted(uncertain))


def window_minutes(minutes: Any, n: int) -> Any:
    """Last `n` focal minutes and first `n` minutes after the focal period."""
    df = minutes.sort_values("meeting_date")
    focal = df[df["regime"] == "focal"].tail(n)
    post = df[df["regime"] == "post"].head(n)
    return df.loc[[*focal.index, *post.index]]


def chronology_rows(cfg: Config, minutes: Any, segments: Any, n: int = 6) -> list[dict[str, Any]]:
    margin = int(cfg.raw["analysis"].get("unverified_date_margin_days", 30))
    seg = segments.groupby("minute_id")["ttr"].agg(["mean", "size"])
    rows = []
    for _, m in window_minutes(minutes, n).iterrows():
        d = m["meeting_date"]
        mins = holders_at(d, cfg.board_events, "minhacienda", margin)
        cods = holders_at(d, cfg.board_events, "codirector", margin)
        has_seg = m["minute_id"] in seg.index
        rows.append(
            {"meeting_date": d, "minute_id": m["minute_id"], "regime": m["regime"],
             "transition": bool(m["transition"]), "in_base_sample": bool(m["in_base_sample"]),
             "format_regime": m["format_regime"], "n_tokens_core_clean": m["n_tokens_core_clean"],
             "mtld_core_clean": m["mtld_core_clean"], "mattr_core_clean": m["mattr_core_clean"],
             "ttr_segment_mean": seg.loc[m["minute_id"], "mean"] if has_seg else float("nan"),
             "n_segments": int(seg.loc[m["minute_id"], "size"]) if has_seg else 0,
             "minister_of_finance": "; ".join(mins.certain),
             "codirectors": "; ".join(cods.certain),
             "n_codirectors_certain": len(cods.certain),
             "unverified_dates_nearby": "; ".join([*mins.uncertain, *cods.uncertain]),
             "role": ROLE}
        )  # fmt: skip
    return rows


def write_chronology(cfg: Config, minutes: Any, segments: Any, tables_dir: Path) -> Path:
    import pandas as pd

    path = tables_dir / "chronology_exit.csv"
    pd.DataFrame(chronology_rows(cfg, minutes, segments)).to_csv(
        path, index=False, float_format="%.6g", lineterminator="\n"
    )
    return path
