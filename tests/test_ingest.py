from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from banrep_minutas import ingest, scrape
from banrep_minutas.config import load_config

FIXTURES = Path(__file__).parent / "fixtures"

PDF_BYTES = b"%PDF-1.4\n1 0 obj << /Type /Catalog >> endobj\ntrailer << >>\n%%EOF\n"
CANONICAL = "https://www.banrep.gov.co/es/noticias/junta-directiva/minutas-banrep-agosto-2018"


@pytest.fixture
def cfg(tmp_path):
    base = load_config()
    raw = {**base.raw, "paths": {**base.raw["paths"], "raw": "raw"}}
    return replace(base, raw=raw, root=tmp_path)


@pytest.fixture
def inbox(tmp_path):
    folder = tmp_path / "inbox"
    folder.mkdir()
    return folder


def copy_fixture(name: str, dest):
    dest.write_bytes((FIXTURES / name).read_bytes())
    return dest


def manifest_records(cfg):
    return list(scrape.read_manifest(cfg.path("raw") / scrape.MANIFEST_NAME).values())


# --------------------------------------------------------------------------
# Pure helpers
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "slug"),
    [
        ("minutas-banrep-julio-2019.html", "minutas-banrep-julio-2019"),
        (
            "Minutas BanRep_ julio de 2019 _ Banco de la República.html",
            "minutas-banrep-julio-de-2019-banco-de-la-republica",
        ),
        ("ACTA  N° 12 (2008).PDF", "acta-n-12-2008"),
    ],
)
def test_slug_from_filename(name, slug):
    assert ingest.slug_from_filename(name) == slug


def test_html_metadata_uses_canonical_url(fixture_text):
    meta = ingest.html_metadata(fixture_text("manual_saved_minute.html"))
    assert meta.url == CANONICAL
    assert meta.title.startswith("Minutas BanRep: La Junta Directiva")
    assert meta.listed_date == date(2018, 8, 10)


def test_html_metadata_without_canonical(fixture_text):
    meta = ingest.html_metadata(fixture_text("minute_page.html"))
    assert meta.url is None
    assert meta.listed_date == date(2024, 8, 5)


# --------------------------------------------------------------------------
# ingest_folder
# --------------------------------------------------------------------------


def test_ingest_html_with_canonical_matches_scrape_layout(cfg, inbox):
    copy_fixture("manual_saved_minute.html", inbox / "Minutas BanRep_ agosto 2018.html")

    result = ingest.ingest_folder(cfg, inbox)

    assert result.added == 1
    [rec] = manifest_records(cfg)
    assert rec["url"] == CANONICAL
    assert rec["slug"] == "minutas-banrep-agosto-2018"  # from the URL, not the file name
    assert rec["kind"] == "html"
    assert rec["status"] == "manual"
    assert rec["source"] == "manual"
    assert rec["fetched_at"] is None
    assert rec["ingested_at"]
    assert rec["listed_date"] == "2018-08-10"
    stored = cfg.path("raw") / "html" / "minutas-banrep-agosto-2018.html"
    assert stored.exists()
    assert rec["path"] == stored.as_posix()
    assert rec["sha256"] == scrape.sha256_file(stored)


def test_ingest_falls_back_to_filename_slug(cfg, inbox):
    copy_fixture("minute_page.html", inbox / "minutas-banrep-julio-2019.html")
    (inbox / "Acta 2007-03.pdf").write_bytes(PDF_BYTES)

    result = ingest.ingest_folder(cfg, inbox)

    assert result.added == 2
    by_slug = {r["slug"]: r for r in manifest_records(cfg)}
    assert set(by_slug) == {"minutas-banrep-julio-2019", "acta-2007-03"}
    pdf = by_slug["acta-2007-03"]
    assert pdf["kind"] == "pdf"
    assert pdf["url"] == "manual:pdf/acta-2007-03"
    assert pdf["listed_date"] is None
    assert (cfg.path("raw") / "pdf" / "acta-2007-03.pdf").read_bytes() == PDF_BYTES
    assert by_slug["minutas-banrep-julio-2019"]["listed_date"] == "2024-08-05"


def test_ingest_is_idempotent(cfg, inbox):
    copy_fixture("manual_saved_minute.html", inbox / "a.html")
    (inbox / "b.pdf").write_bytes(PDF_BYTES)
    ingest.ingest_folder(cfg, inbox)
    first = manifest_records(cfg)

    result = ingest.ingest_folder(cfg, inbox)

    assert result.added == 0
    assert result.duplicates == 2
    assert manifest_records(cfg) == first


def test_ingest_skips_same_content_under_another_name(cfg, inbox):
    copy_fixture("minute_page.html", inbox / "one.html")
    copy_fixture("minute_page.html", inbox / "two.html")

    result = ingest.ingest_folder(cfg, inbox)

    assert result.added == 1
    assert result.duplicates == 1
    assert len(manifest_records(cfg)) == 1


def test_ingest_does_not_duplicate_scraped_entry(cfg, inbox, fixture_text):
    # A scraped record for the same URL and content already exists.
    raw = cfg.path("raw")
    stored = raw / "html" / "minutas-banrep-agosto-2018.html"
    stored.parent.mkdir(parents=True)
    stored.write_bytes((FIXTURES / "manual_saved_minute.html").read_bytes())
    scraped = {
        "url": CANONICAL,
        "slug": "minutas-banrep-agosto-2018",
        "fetched_at": "2026-11-05T00:00:00+00:00",
        "status": "downloaded",
        "sha256": scrape.sha256_file(stored),
        "kind": "html",
        "path": stored.as_posix(),
        "title": "t",
        "listed_date": "2018-08-10",
    }
    scrape.write_manifest(raw / scrape.MANIFEST_NAME, [scraped])
    copy_fixture("manual_saved_minute.html", inbox / "saved.html")

    result = ingest.ingest_folder(cfg, inbox)

    assert result.added == 0
    assert result.duplicates == 1
    assert manifest_records(cfg) == [scraped]


def test_ingest_reports_conflict_and_keeps_existing(cfg, inbox):
    copy_fixture("manual_saved_minute.html", inbox / "first.html")
    ingest.ingest_folder(cfg, inbox)
    before = manifest_records(cfg)
    stored = cfg.path("raw") / "html" / "minutas-banrep-agosto-2018.html"
    original = stored.read_bytes()

    other = inbox.parent / "inbox2"
    other.mkdir()
    changed = original.replace(b"4,25%", b"4,50%")
    (other / "second.html").write_bytes(changed)
    result = ingest.ingest_folder(cfg, other)

    assert result.added == 0
    assert len(result.conflicts) == 1
    assert stored.read_bytes() == original
    assert manifest_records(cfg) == before


def test_ingest_rejects_bot_challenge_and_fake_pdf(cfg, inbox):
    copy_fixture("bot_challenge.html", inbox / "captcha.html")
    (inbox / "not-really.pdf").write_bytes(b"<html>error</html>")
    (inbox / "notes.txt").write_text("ignored", encoding="utf-8")

    result = ingest.ingest_folder(cfg, inbox)

    assert result.added == 0
    assert sorted(p.name for p, _ in result.rejected) == ["captcha.html", "not-really.pdf"]
    assert manifest_records(cfg) == []


def test_ingest_files_already_in_raw_dir(cfg):
    # Pages saved straight into data/raw/html/ are registered without copying.
    html_dir = cfg.path("raw") / "html"
    html_dir.mkdir(parents=True)
    target = copy_fixture("minute_page.html", html_dir / "minutas-banrep-julio-2019.html")

    result = ingest.ingest_folder(cfg, html_dir)

    assert result.added == 1
    [rec] = manifest_records(cfg)
    assert rec["path"] == target.as_posix()


def test_ingest_missing_folder(cfg, tmp_path):
    with pytest.raises(NotADirectoryError):
        ingest.ingest_folder(cfg, tmp_path / "nope")


def test_scrape_treats_ingested_file_as_cached(cfg, inbox):
    # A later scrape of the same URL must not re-download a manually ingested page.
    copy_fixture("manual_saved_minute.html", inbox / "x.html")
    ingest.ingest_folder(cfg, inbox)
    previous = scrape.read_manifest(cfg.path("raw") / scrape.MANIFEST_NAME)
    ref_url = CANONICAL
    stored = cfg.path("raw") / "html" / "minutas-banrep-agosto-2018.html"

    class Boom:
        def get(self, url):
            raise AssertionError(f"unexpected request to {url}")

    rec = scrape._download(ref_url, stored, Boom(), previous[ref_url])
    assert rec["status"] == "cached"
    assert rec["source"] == "manual"
