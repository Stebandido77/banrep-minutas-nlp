"""Period and pandemic columns for the published tables (D40).

Two columns are appended to every published table whose rows can be placed in time:

- `soto_period`: "antes", "soto" or "después" (before, during or after Carolina Soto's
  period on the Board);
- `pandemic_window`: "sí" or "no" for a minute or a date inside or outside the health
  emergency (`controls.pandemic`, D29/D32); for a row that stands for a whole period,
  "no" (before) or "en parte" (the Soto period and the period after both overlap it).

Rows are placed by `minute_id` (the minute's `regime` and date in
metrics_by_minute.csv), else by `meeting_date` (or a placebo's `cut_date`), else by a
period column (`regime`,
`period`, `analysis_regime`) with values pre / focal / post. Tables that have none of
these (one row per estimate of the entry or the exit, for example) are left as they
are and listed as skipped.

The files are edited as text: every existing cell keeps its exact characters, so no
figure changes. Running it again replaces the two columns.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from banrep_minutas.config import Config

COLUMNS = ("soto_period", "pandemic_window")
SOTO_PERIOD = {"pre": "antes", "focal": "soto", "post": "después"}
PERIOD_PANDEMIC = {"pre": "no", "focal": "en parte", "post": "en parte"}
PERIOD_KEYS = ("regime", "period", "analysis_regime")
DATE_KEYS = ("meeting_date", "cut_date")
# data/processed tables with one row per minute or per period (long tables are left out)
PROCESSED = (
    "metrics_by_minute.csv",
    "function_words_by_minute.csv",
    "pandemic_by_minute.csv",
    "vote_counts_by_minute.csv",
    "core_v2_by_minute.csv",
    "text_stats_by_minute.csv",
    "pos_by_minute.csv",
    "vocab_fixed_n_core.csv",
)
DESCRIPTIONS = {
    "soto_period": "Periodo respecto de Carolina Soto en la Junta: antes, soto o después (D40).",
    "pandemic_window": "Reunión dentro de la emergencia sanitaria (controls.pandemic): sí o no "
    "(D40).",
}


@dataclass(frozen=True)
class Labeller:
    entry: date
    exit: date
    pandemic: tuple[date, date] | None
    minutes: dict[str, tuple[str, str]]  # minute_id -> (regime, meeting_date)

    def by_date(self, d: str) -> tuple[str, str]:
        if not d:
            return "", ""
        day = date.fromisoformat(d[:10])
        period = "antes" if day < self.entry else ("soto" if day < self.exit else "después")
        if self.pandemic is None:
            return period, ""
        inside = self.pandemic[0] <= day <= self.pandemic[1]
        return period, "sí" if inside else "no"

    def by_minute(self, minute_id: str) -> tuple[str, str]:
        if minute_id not in self.minutes:
            return "", ""
        regime, d = self.minutes[minute_id]
        _, pan = self.by_date(d)
        return SOTO_PERIOD.get(regime, ""), pan

    @staticmethod
    def by_period(value: str) -> tuple[str, str]:
        return SOTO_PERIOD.get(value, ""), PERIOD_PANDEMIC.get(value, "")


def labeller(cfg: Config) -> Labeller:
    events = sorted(cfg.focal_events(), key=lambda e: e.date)
    entry = next(e.date for e in events if e.kind == "entry")
    exit_ = next(e.date for e in events if e.kind == "exit")
    pan = cfg.raw.get("controls", {}).get("pandemic")
    window = (_as_date(pan["start"]), _as_date(pan["end"])) if pan else None
    minutes: dict[str, tuple[str, str]] = {}
    path = cfg.path("processed") / "metrics_by_minute.csv"
    with open(path, encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            minutes[row["minute_id"]] = (row["regime"], row["meeting_date"])
    return Labeller(entry, exit_, window, minutes)


def _as_date(v: object) -> date:
    return v if isinstance(v, date) else date.fromisoformat(str(v))


def label_rows(header: list[str], rows: list[list[str]], lab: Labeller) -> list[list[str]] | None:
    """The two label cells for every row, or None if the table cannot be placed in time."""
    keep = [i for i, c in enumerate(header) if c not in COLUMNS]
    header_k = [header[i] for i in keep]
    if "minute_id" in header_k:
        i = header.index("minute_id")
        return [list(lab.by_minute(r[i])) for r in rows]
    for key in DATE_KEYS:  # a placebo cut is placed where it falls
        if key in header_k:
            i = header.index(key)
            return [list(lab.by_date(r[i])) for r in rows]
    for key in PERIOD_KEYS:
        if key in header_k:
            i = header.index(key)
            cells = [list(lab.by_period(r[i])) for r in rows]
            return cells if any(c[0] for c in cells) else None
    return None


def label_file(path: Path, lab: Labeller) -> bool:
    """Append (or replace) the two columns in one CSV. False if it cannot be placed."""
    text = path.read_text(encoding="utf-8")
    reader = list(csv.reader(io.StringIO(text)))
    if not reader:
        return False
    header, rows = reader[0], reader[1:]
    cells = label_rows(header, rows, lab)
    if cells is None:
        return False
    keep = [i for i, c in enumerate(header) if c not in COLUMNS]
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow([header[i] for i in keep] + list(COLUMNS))
    for r, c in zip(rows, cells, strict=True):
        w.writerow([r[i] for i in keep] + c)
    path.write_text(out.getvalue(), encoding="utf-8", newline="")
    return True


def _document_columns(path: Path) -> None:
    """Describe the two columns in metrics_columns.csv (once)."""
    if not path.exists():
        return
    text = path.read_text(encoding="utf-8")
    rows = list(csv.reader(io.StringIO(text)))
    present = {r[0] for r in rows[1:] if r}
    header = rows[0]
    add = []
    for col in COLUMNS:
        if col not in present:
            row = dict.fromkeys(header, "")
            row.update({"column": col, "scope": "minute", "description": DESCRIPTIONS[col]})
            add.append([row[h] for h in header])
    if add:
        out = io.StringIO()
        csv.writer(out, lineterminator="\n").writerows(add)
        sep = "" if text.endswith("\n") else "\n"
        path.write_text(text + sep + out.getvalue(), encoding="utf-8", newline="")


def published_tables(cfg: Config) -> list[Path]:
    tables = cfg.root / cfg.raw["analysis"].get("tables_dir", "outputs/tables")
    processed = cfg.path("processed")
    return sorted(tables.glob("*.csv")) + [
        processed / n for n in PROCESSED if (processed / n).exists()
    ]


def label_tables(cfg: Config) -> tuple[list[Path], list[Path]]:
    """Label every published table; returns (labelled, skipped)."""
    lab = labeller(cfg)
    done, skipped = [], []
    for path in published_tables(cfg):
        (done if label_file(path, lab) else skipped).append(path)
    _document_columns(cfg.path("processed") / "metrics_columns.csv")
    return done, skipped
