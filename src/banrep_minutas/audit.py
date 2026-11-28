"""Quality audit of the Wayback corpus (docs/auditoria_corpus.md, D17).

No network. For each Wayback record of the manifest it measures the lag between the
reference date of the minute and the date of the archived copy, and marks the record
with `provenance_risk: true` when the lag exceeds `wayback.provenance_risk_days`.

The reference date follows D16: the publication date of the page, unless it is
missing or is a later re-publication (more than 120 days after the meeting, as with
the 2024 site migration); then the meeting date. Both dates come from the Phase 2
parser, which also recovers the publication dates the Wayback report could not read
(2019-2020 `<span content>` and 2024-2026 plain-text dates).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

from banrep_minutas import parse, scrape
from banrep_minutas.config import Config


@dataclass(frozen=True)
class LagRow:
    url: str
    slug: str
    snapshot_date: date
    reference_date: date | None
    reference_basis: str | None
    lag_days: int | None
    provenance_risk: bool


def reference_date(pub: date | None, meeting: date | None) -> tuple[date | None, str | None]:
    """Publication date unless missing or a re-publication; else the meeting date."""
    if pub and (meeting is None or 0 <= (pub - meeting).days <= parse.REPUBLICATION_DAYS):
        return pub, "publication_date"
    if meeting:
        return meeting, "meeting_date"
    return None, None


def lag_row(rec: dict[str, Any], html: str, threshold_days: int) -> LagRow:
    snapshot = datetime.strptime(rec["snapshot_timestamp"][:8], "%Y%m%d").date()
    try:
        minute = parse.parse_minute_html(html, rec["url"])
        ref, basis = reference_date(minute.publication_date, minute.meeting_date)
    except parse.ParseError:
        ref, basis = None, None
    lag = (snapshot - ref).days if ref else None
    return LagRow(
        url=rec["url"],
        slug=rec["slug"],
        snapshot_date=snapshot,
        reference_date=ref,
        reference_basis=basis,
        lag_days=lag,
        provenance_risk=lag is not None and lag > threshold_days,
    )


def audit_manifest(cfg: Config) -> tuple[Path, list[LagRow]]:
    """Mark Wayback records with provenance_risk, snapshot_lag_days and the reference used.

    Records from other sources are left untouched. The manifest is rewritten atomically.
    A later `wayback` run keeps these fields for cached records; re-run `audit` after
    any new download.
    """
    threshold = int(cfg.raw["wayback"]["provenance_risk_days"])
    path = cfg.path("raw") / scrape.MANIFEST_NAME
    records = scrape.read_manifest(path)
    rows: list[LagRow] = []
    for rec in records.values():
        if rec.get("source") != "wayback" or not rec.get("snapshot_timestamp"):
            continue
        file = Path(rec.get("path") or "")
        if not file.is_file():
            file = cfg.path("raw") / "html" / f"{rec['slug']}.html"
        row = lag_row(rec, file.read_text(encoding="utf-8"), threshold)
        rows.append(row)
        rec["provenance_risk"] = row.provenance_risk
        rec["snapshot_lag_days"] = row.lag_days
        rec["lag_reference_date"] = row.reference_date.isoformat() if row.reference_date else None
        rec["lag_reference_basis"] = row.reference_basis
    scrape.write_manifest(path, sorted(records.values(), key=scrape._manifest_key))
    return path, sorted(rows, key=lambda r: (r.reference_date or date.max, r.slug))
