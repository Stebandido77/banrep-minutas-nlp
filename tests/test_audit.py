"""Provenance-risk audit of Wayback records (D17), without network."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from banrep_minutas import audit, scrape
from banrep_minutas.config import load_config

FIXTURES = Path(__file__).parent / "fixtures"
SITE = "https://www.banrep.gov.co/es"


@pytest.fixture
def cfg(tmp_path):
    base = load_config()
    raw = {**base.raw, "paths": {**base.raw["paths"], "raw": "raw"}}
    return replace(base, raw=raw, root=tmp_path)


def test_reference_date_skips_republication():
    meeting = date(2013, 3, 22)
    assert audit.reference_date(date(2024, 8, 16), meeting) == (meeting, "meeting_date")
    assert audit.reference_date(date(2013, 3, 27), meeting) == (
        date(2013, 3, 27),
        "publication_date",
    )
    assert audit.reference_date(None, None) == (None, None)


def test_audit_marks_only_old_wayback_copies(cfg):
    raw = cfg.path("raw")
    (raw / "html").mkdir(parents=True)
    records = []
    for slug, name, ts, source in (
        ("minutas-marzo-2013", "minute_2013.html", "20240817000000", "wayback"),
        ("minutas-banrep-julio-2024", "minute_page.html", "20240805000000", "wayback"),
        ("minutas-10-2015", "minute_2015.html", None, "manual"),
    ):
        path = raw / "html" / f"{slug}.html"
        path.write_bytes((FIXTURES / name).read_bytes())
        records.append(
            {"url": f"{SITE}/{slug}", "slug": slug, "path": str(path), "kind": "html",
             "source": source, "snapshot_timestamp": ts}
        )  # fmt: skip
    manifest = raw / scrape.MANIFEST_NAME
    manifest.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")

    _, rows = audit.audit_manifest(cfg)

    by_slug = {r.slug: r for r in rows}
    old = by_slug["minutas-marzo-2013"]
    assert old.reference_basis == "meeting_date"
    assert old.lag_days == (date(2024, 8, 17) - date(2013, 3, 22)).days
    assert old.provenance_risk
    recent = by_slug["minutas-banrep-julio-2024"]
    assert (recent.reference_basis, recent.lag_days, recent.provenance_risk) == (
        "publication_date",
        0,
        False,
    )
    stored = {r["slug"]: r for r in scrape.read_manifest(manifest).values()}
    assert stored["minutas-marzo-2013"]["provenance_risk"] is True
    assert stored["minutas-banrep-julio-2024"]["provenance_risk"] is False
    assert "provenance_risk" not in stored["minutas-10-2015"]
