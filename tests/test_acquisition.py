"""Offline acceptance tests for corpus acquisition."""

import json
import zipfile
from dataclasses import replace
from pathlib import Path

from test_scrape import BASE, FakeResponse, make_client

from banrep_minutas import acquisition, ingest, scrape
from banrep_minutas.config import load_config


def config_at(tmp_path):
    base = load_config()
    raw = {**base.raw, "paths": {**base.raw["paths"], "raw": "raw"}}
    return replace(base, raw=raw, root=tmp_path)


def test_local_listing_inventory_and_unknown_coverage(tmp_path, fixture_text):
    cfg = config_at(tmp_path)
    listings = tmp_path / "listings"
    listings.mkdir()
    (listings / "page.html").write_text(fixture_text("listing_last_page.html"), encoding="utf-8")
    inventory = acquisition.Inventory(cfg.path("raw") / "inventory.jsonl")
    assert inventory.add_listing_folder(listings, BASE) == 2
    assert inventory.add_listing_folder(listings, BASE) == 0
    rows = inventory.coverage(scrape.read_manifest(cfg.path("raw") / "manifest.jsonl"), 2007)
    assert rows[2007]["known"] == 2
    assert rows[2007]["missing"] == 2
    assert rows[2008]["unknown"] is True


def test_official_challenge_stops_source_but_bulk_continues(tmp_path):
    cfg = config_at(tmp_path)
    archive = tmp_path / "bulk.zip"
    document = b"%PDF-1.4\nexample\n%%EOF"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("minute.pdf", document)
        zf.writestr(
            "index.jsonl",
            json.dumps(
                {
                    "file": "minute.pdf",
                    "url": "https://archive.example/minute.pdf",
                    "kind": "pdf",
                    "slug": "minute-2007",
                    "listed_date": "2007-07-02",
                }
            ),
        )
    challenge = FakeResponse(302, "https://validate.perfdrive.com/x", b"")
    client, transport, _ = make_client(
        cfg,
        {f"{BASE}/robots.txt": "User-agent: *\nAllow: /\n", f"{BASE}/es/minutas?page=0": challenge},
    )
    result = acquisition.acquire(cfg, official_client=client, bulk_archives=[archive])
    assert result.sources["official"] == "blocked"
    assert transport.calls.count(f"{BASE}/es/minutas?page=0") == 1
    assert result.downloaded == 1
    [record] = scrape.read_manifest(cfg.path("raw") / "manifest.jsonl").values()
    assert record["kind"] == "pdf"
    assert record["acquisition_source"] == "bulk"


def test_bulk_resume_duplicate_and_invalid_rejection(tmp_path):
    cfg = config_at(tmp_path)
    archive = tmp_path / "bulk.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("one.pdf", b"%PDF-1.4\n%%EOF")
        zf.writestr("two.pdf", b"%PDF-1.4\n%%EOF")
        zf.writestr("bad.pdf", b"not pdf")
        for name in ("one", "two", "bad"):
            zf.writestr(
                f"index/{name}.json",
                json.dumps(
                    {
                        "file": f"{name}.pdf",
                        "url": f"https://archive.example/{name}.pdf",
                        "kind": "pdf",
                        "slug": name,
                    }
                ),
            )
    first = acquisition.acquire(cfg, enable_official=False, bulk_archives=[archive])
    second = acquisition.acquire(cfg, enable_official=False, bulk_archives=[archive])
    assert first.downloaded == 1
    assert first.duplicates == 1
    assert second.downloaded == 0
    assert second.cached >= 1
    assert any(f["category"] == "invalid_document" for f in second.failures)


def test_local_zip_ingests_documents_without_network(tmp_path, fixture_text):
    cfg = config_at(tmp_path)
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    with zipfile.ZipFile(inbox / "saved.zip", "w") as zf:
        zf.writestr("minute.html", fixture_text("manual_saved_minute.html"))
        zf.writestr("bad.pdf", b"error page")
    result = ingest.ingest_folder(cfg, inbox)
    assert result.added == 1
    assert len(result.rejected) == 1
    [record] = scrape.read_manifest(result.manifest).values()
    assert record["acquisition_source"] == "manual"


def test_configured_repository_respects_robots_and_downloads(tmp_path, fixture_text):
    cfg = config_at(tmp_path)
    host = "https://archive.example"
    minute = f"{host}/minute-2007.pdf"
    index = f"{host}/index"
    listing = (
        '<table><tbody><tr><td class="views-field-field-date-format">'
        '<time datetime="2007-07-02">2</time></td>'
        '<td class="views-field-title"><a href="/minute-2007.pdf">Minute</a></td>'
        "</tr></tbody></table>"
    )
    raw = {
        **cfg.raw,
        "acquisition": {
            "repositories": [
                {
                    "name": "archive",
                    "base_url": host,
                    "index_url": index,
                    "automated_access_verified": True,
                }
            ]
        },
    }
    cfg = replace(cfg, raw=raw)
    client, transport, _ = make_client(cfg, {})
    # The repository client must use the repository host for challenge checks.
    client.settings = replace(client.settings, base_url=host)
    transport.pages = {
        f"{host}/robots.txt": "User-agent: *\nAllow: /\n",
        index: listing,
        minute: b"%PDF-1.4\n%%EOF",
    }
    result = acquisition.acquire(cfg, enable_official=False, repository_clients={"archive": client})
    assert result.sources["archive"] == "complete"
    assert result.downloaded == 1
    assert transport.calls.count(minute) == 1


def test_official_pdf_wrapper_downloads_pdf(tmp_path, fixture_text):
    cfg = config_at(tmp_path)
    listing_url = f"{BASE}/es/minutas?page=0"
    minute_url = f"{BASE}/es/noticias/junta-directiva/minuta-enero-2007"
    pdf_url = f"{BASE}/sites/default/files/minutas/minuta-febrero-2007.pdf"
    listing = (
        '<table><tbody><tr><td class="views-field-field-date-format">'
        '<time datetime="2007-02-02">2</time></td>'
        f'<td class="views-field-title"><a href="{minute_url}">Minuta</a></td>'
        "</tr></tbody></table>"
    )
    client, _, _ = make_client(
        cfg,
        {
            f"{BASE}/robots.txt": "User-agent: *\nAllow: /\n",
            listing_url: listing,
            minute_url: fixture_text("minute_pdf_only.html"),
            pdf_url: b"%PDF-1.4\n%%EOF",
        },
    )
    result = acquisition.acquire(cfg, official_client=client)
    assert result.downloaded == 2
    assert {r["kind"] for r in scrape.read_manifest(result.manifest).values()} == {"html", "pdf"}


def test_corrupted_cached_file_is_repaired_from_bulk(tmp_path):
    cfg = config_at(tmp_path)
    archive = tmp_path / "bulk.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("minute.pdf", b"%PDF-1.4\n%%EOF")
        zf.writestr(
            "index.jsonl",
            json.dumps(
                {
                    "file": "minute.pdf",
                    "url": "https://archive.example/minute.pdf",
                    "kind": "pdf",
                    "slug": "minute",
                }
            ),
        )
    first = acquisition.acquire(cfg, enable_official=False, bulk_archives=[archive])
    [record] = scrape.read_manifest(first.manifest).values()
    path = Path(record["path"])
    path.write_bytes(b"corrupt")
    second = acquisition.acquire(cfg, enable_official=False, bulk_archives=[archive])
    assert second.downloaded == 1
    assert scrape.sha256_file(path) == record["sha256"]


def test_resume_pdf_wrapper_after_challenge(tmp_path, fixture_text):
    cfg = config_at(tmp_path)
    listing_url = f"{BASE}/es/minutas?page=0"
    minute_url = f"{BASE}/es/minuta-2007"
    pdf_url = f"{BASE}/sites/default/files/minutas/minuta-febrero-2007.pdf"
    listing = (
        '<table><tbody><tr><td class="views-field-field-date-format">'
        '<time datetime="2007-02-02">2</time></td>'
        f'<td class="views-field-title"><a href="{minute_url}">Minuta</a></td>'
        "</tr></tbody></table>"
    )
    pages = {
        f"{BASE}/robots.txt": "User-agent: *\nAllow: /\n",
        listing_url: listing,
        minute_url: fixture_text("minute_pdf_only.html"),
        pdf_url: FakeResponse(302, "https://validate.perfdrive.com/x", b""),
    }
    client, _, _ = make_client(cfg, pages)
    first = acquisition.acquire(cfg, official_client=client)
    assert first.sources["official"] == "blocked"
    assert first.downloaded == 1
    pages[pdf_url] = b"%PDF-1.4\n%%EOF"
    second_client, transport, _ = make_client(cfg, pages)
    second = acquisition.acquire(cfg, official_client=second_client)
    assert second.downloaded == 1
    assert minute_url not in transport.calls
    assert pdf_url in transport.calls


def test_unverified_repository_is_not_contacted(tmp_path):
    cfg = config_at(tmp_path)
    raw = {
        **cfg.raw,
        "acquisition": {
            "repositories": [
                {
                    "name": "unverified",
                    "base_url": "https://archive.example",
                    "index_url": "https://archive.example/index",
                }
            ]
        },
    }
    cfg = replace(cfg, raw=raw)
    client, transport, _ = make_client(cfg, {})
    result = acquisition.acquire(
        cfg, enable_official=False, repository_clients={"unverified": client}
    )
    assert result.sources["unverified"] == "unavailable"
    assert transport.calls == []
    assert result.failures[0]["category"] == "source_unavailable"
