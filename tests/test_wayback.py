import json
from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path

import pytest

from banrep_minutas import scrape, wayback
from banrep_minutas.config import load_config

FIXTURES = Path(__file__).parent / "fixtures"
SNAP = "https://web.archive.org/web"
URL_2016 = "http://www.banrep.gov.co/es/minutas-10-2016"
URL_2026 = "https://www.banrep.gov.co/es/noticias/minutas-banrep-abril-2026"


def fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def html(name: str) -> str:
    return fixture(name).decode("utf-8")


@dataclass
class FakeResponse:
    status_code: int
    url: str
    content: bytes

    @property
    def text(self) -> str:
        return self.content.decode("utf-8")


@dataclass
class FakeTransport:
    pages: dict[str, object]
    calls: list[str] = field(default_factory=list)

    def get(self, url, *, timeout):
        self.calls.append(url)
        item = self.pages.get(url, FakeResponse(404, url, b"not found"))
        if isinstance(item, Exception):
            raise item
        if isinstance(item, bytes):
            item = FakeResponse(200, url, item)
        return item


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.sleeps: list[float] = []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


@pytest.fixture
def cfg(tmp_path):
    base = load_config()
    raw = {**base.raw, "paths": {**base.raw["paths"], "raw": "raw"}}
    return replace(base, raw=raw, root=tmp_path)


@pytest.fixture
def settings(cfg):
    return wayback.WaybackSettings.from_config(cfg)


def make_client(settings, pages):
    clock = FakeClock()
    transport = FakeTransport(pages)
    client = wayback.ArchiveClient(settings, transport=transport, sleep=clock.sleep, clock=clock)
    return client, transport, clock


def raw(ts: str, original: str) -> str:
    return f"{SNAP}/{ts}id_/{original}"


def write_index(cfg, rows):
    path = cfg.path("raw") / "wayback_index.json"
    wayback.write_index(path, [wayback.Capture(t, o) for t, o in rows], ["p"])
    return path


def manifest(cfg):
    return scrape.read_manifest(cfg.path("raw") / scrape.MANIFEST_NAME)


# --------------------------------------------------------------------------
# Snapshot evaluation
# --------------------------------------------------------------------------


def test_good_capture_old_layout():
    v = wayback.evaluate_snapshot(html("wayback_good_2016.html"), 400)
    assert v.valid and v.reason is None
    assert v.body_chars >= 400
    assert not v.radware_script
    assert v.meeting_date == date(2016, 10, 28)
    assert v.publication_date is None


def test_good_capture_with_injected_radware_script_is_accepted():
    v = wayback.evaluate_snapshot(html("wayback_good_2026_radware.html"), 400)
    assert v.valid
    assert v.radware_script
    assert v.publication_date == date(2026, 5, 5)
    assert v.meeting_date == date(2026, 4, 30)  # from "El 30 de abril de 2026 se llevó a cabo"


@pytest.mark.parametrize("name", ["wayback_radware_no_body.html", "bot_challenge.html"])
def test_radware_capture_without_body_is_rejected(name):
    v = wayback.evaluate_snapshot(html(name), 400)
    assert not v.valid
    assert v.reason == "radware_challenge"


def test_page_without_body_is_rejected():
    shell = "<html><head><title>Minutas</title></head><body><p>" + "x " * 400 + "</p></body></html>"
    assert wayback.evaluate_snapshot(shell, 400).reason == "no_minute_body"  # no <body> fallback


def test_title_without_minuta_is_not_a_rejection_criterion():
    other = html("wayback_good_2016.html").replace("Minutas de la reunión", "Informe de la reunión")
    v = wayback.evaluate_snapshot(other, 400)
    assert v.valid and v.reason is None
    assert not v.title_has_minuta
    assert wayback.evaluate_snapshot(html("wayback_good_2016.html"), 400).title_has_minuta


# --------------------------------------------------------------------------
# URLs and index
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("url", "reason"),
    [
        ("https://www.banrep.gov.co/es/minutas-10-2016", None),
        ("https://www.banrep.gov.co/es/noticias/minutas-banrep-abril-2026", None),
        ("https://www.banrep.gov.co/es/noticias/junta-directiva/minutas-agosto-2012", None),
        ("https://www.banrep.gov.co/es/minutas", "listing_page"),
        (
            "https://www.banrep.gov.co/es/noticias/junta-directiva-modifica-minutas",
            "not_a_minute_url",
        ),
        ("https://www.banrep.gov.co/es/minutas%0d%0aip%20%20%3a%201.2.3.4", "garbage_url"),
    ],
)
def test_classify_url(url, reason):
    assert wayback.classify_url(url) == reason


def test_canonical_url_merges_variants():
    variants = [
        "http://banrep.gov.co/es/minutas-04-2019?hootPostID=ff5f",
        "https://www.banrep.gov.co/es/minutas-04-2019/",
        "https://www.banrep.gov.co/es/Minutas-04-2019",
    ]
    assert {wayback.canonical_url(v) for v in variants} == {
        "https://www.banrep.gov.co/es/minutas-04-2019"
    }


def test_load_index_accepts_exploratory_and_current_format(tmp_path):
    legacy = tmp_path / "legacy.json"
    legacy.write_text(
        json.dumps({"k": ["20161113165756", URL_2016, "200", "text/html"]}), encoding="utf-8"
    )
    assert wayback.load_index(legacy) == [wayback.Capture("20161113165756", URL_2016)]
    current = tmp_path / "current.json"
    wayback.write_index(current, [wayback.Capture("20161113165756", URL_2016)], ["p"])
    assert wayback.load_index(current) == wayback.load_index(legacy)


def test_group_captures_sorts_oldest_first_and_excludes():
    caps = [
        wayback.Capture("20200101000000", "https://www.banrep.gov.co/es/minutas-10-2016"),
        wayback.Capture("20161113165756", URL_2016),
        wayback.Capture("20131112213647", "http://banrep.gov.co/es/minutas"),
    ]
    groups, excluded = wayback.group_captures(caps)
    key = "https://www.banrep.gov.co/es/minutas-10-2016"
    assert [c.timestamp for c in groups[key]] == ["20161113165756", "20200101000000"]
    assert excluded == {"https://www.banrep.gov.co/es/minutas": "listing_page"}


def test_query_cdx_one_request_per_prefix(settings):
    body = json.dumps(
        [
            ["timestamp", "original", "statuscode", "mimetype"],
            ["20161113165756", URL_2016, "200", "text/html"],
        ]
    ).encode()
    pages = {wayback.cdx_query_url(settings, p): b"" for p in settings.prefixes}
    pages[wayback.cdx_query_url(settings, settings.prefixes[0])] = body
    client, transport, _ = make_client(settings, pages)
    assert wayback.query_cdx(settings, client) == [wayback.Capture("20161113165756", URL_2016)]
    assert len(transport.calls) == len(settings.prefixes)
    assert all("collapse" not in c and "statuscode%3A200" in c for c in transport.calls)


# --------------------------------------------------------------------------
# Client
# --------------------------------------------------------------------------


def test_client_refuses_non_archive_urls(settings):
    client, transport, _ = make_client(settings, {})
    with pytest.raises(ValueError):
        client.get("https://www.banrep.gov.co/es/minutas")
    assert transport.calls == []


@pytest.mark.parametrize("status", [429, 503])
def test_client_stops_on_rate_limit_without_retry(settings, status):
    url = raw("20161113165756", URL_2016)
    client, transport, _ = make_client(settings, {url: FakeResponse(status, url, b"")})
    with pytest.raises(wayback.RateLimitedError):
        client.get(url)
    assert transport.calls == [url]


def test_client_waits_between_requests_and_retries_5xx(settings):
    url = raw("20161113165756", URL_2016)
    client, transport, clock = make_client(settings, {url: FakeResponse(502, url, b"")})
    with pytest.raises(scrape.FetchError):
        client.get(url)
    assert len(transport.calls) == settings.max_retries + 1
    assert all(
        s >= settings.min_delay_seconds or s >= settings.backoff_seconds for s in clock.sleeps
    )


# --------------------------------------------------------------------------
# Selection among captures and end-to-end run
# --------------------------------------------------------------------------


def test_picks_oldest_valid_capture_and_logs_rejections(cfg, settings):
    caps = [
        wayback.Capture("20120901000000", URL_2016),  # challenge
        wayback.Capture("20130101000000", URL_2016),  # 404
        wayback.Capture("20161113165756", URL_2016),  # good  <- chosen
        wayback.Capture("20200101000000", URL_2016),  # good but newer: never requested
    ]
    pages = {
        raw("20120901000000", URL_2016): fixture("wayback_radware_no_body.html"),
        raw("20161113165756", URL_2016): fixture("wayback_good_2016.html"),
        raw("20200101000000", URL_2016): fixture("wayback_good_2016.html"),
    }
    client, transport, _ = make_client(settings, pages)
    cap, resp, verdict, rejected = wayback._pick_snapshot(caps, settings, client)
    assert cap.timestamp == "20161113165756"
    assert verdict.valid
    assert [r["reason"] for r in rejected] == ["radware_challenge", "http_404"]
    assert raw("20200101000000", URL_2016) not in transport.calls


def test_run_end_to_end_is_idempotent(cfg, settings):
    write_index(
        cfg,
        [
            ("20161113165756", URL_2016),
            ("20260507012954", URL_2026),
            (
                "20240101000000",
                "https://www.banrep.gov.co/es/noticias/junta-directiva/minutas-banrep-abril-2026",
            ),
            ("20131112213647", "http://banrep.gov.co/es/minutas"),
        ],
    )
    pages = {
        raw("20161113165756", URL_2016): fixture("wayback_good_2016.html"),
        raw("20260507012954", URL_2026): fixture("wayback_good_2026_radware.html"),
    }
    client, transport, _ = make_client(settings, pages)

    result = wayback.run_wayback(cfg, client)

    assert result.downloaded == 2
    m = manifest(cfg)
    rec = m["https://www.banrep.gov.co/es/minutas-10-2016"]
    assert rec["source"] == "wayback"
    assert rec["snapshot_timestamp"] == "20161113165756"
    assert rec["wayback_url"] == raw("20161113165756", URL_2016)
    assert rec["original_url"] == URL_2016
    assert rec["slug"] == "minutas-10-2016"
    assert rec["status"] == "downloaded"
    assert rec["sha256"] == scrape.sha256_file(Path(rec["path"]))
    assert m[URL_2026]["listed_date"] == "2026-05-05"

    report = json.loads((cfg.path("raw") / "wayback_report.json").read_text(encoding="utf-8"))
    statuses = {e["url"]: e["status"] for e in report["entries"]}
    alias = "https://www.banrep.gov.co/es/noticias/junta-directiva/minutas-banrep-abril-2026"
    assert statuses[alias] == "alias_skipped"  # tried first (older), 404, then covered by URL_2026
    assert report["summary"]["without_valid_snapshot"] == 0
    assert report["summary"]["minutes_per_year"] == {"2016": 1, "2026": 1}
    # 2026: snapshot 05-07 vs publication 05-05 (2 days); 2016: no <time>, so meeting 10-28 vs 11-13
    assert report["summary"]["lag_days_max"] == 16
    assert report["summary"]["lag_reference_basis"] == {"meeting_date": 1, "publication_date": 1}
    assert report["excluded_urls"] == [
        {"url": "https://www.banrep.gov.co/es/minutas", "reason": "listing_page"}
    ]

    # Second run: no requests at all (the index is on disk, files match their sha256).
    client2, transport2, _ = make_client(settings, pages)
    result2 = wayback.run_wayback(cfg, client2)
    assert transport2.calls == []
    assert result2.downloaded == 0 and result2.cached == 2
    assert {k: v["sha256"] for k, v in manifest(cfg).items()} == {
        k: v["sha256"] for k, v in m.items()
    }


def test_run_stops_on_429_and_keeps_partial_manifest(cfg, settings):
    later = "https://www.banrep.gov.co/es/minutas-11-2016"
    write_index(cfg, [("20161113165756", URL_2016), ("20161210133518", later)])
    pages = {
        raw("20161113165756", URL_2016): fixture("wayback_good_2016.html"),
        raw("20161210133518", later): FakeResponse(429, raw("20161210133518", later), b""),
    }
    client, _, _ = make_client(settings, pages)
    with pytest.raises(wayback.RateLimitedError):
        wayback.run_wayback(cfg, client)
    assert list(manifest(cfg)) == ["https://www.banrep.gov.co/es/minutas-10-2016"]
    report = json.loads((cfg.path("raw") / "wayback_report.json").read_text(encoding="utf-8"))
    assert report["stopped"].startswith("archive.org answered HTTP 429")


def test_run_reports_url_without_valid_snapshot(cfg, settings):
    write_index(cfg, [("20240817174309", "https://www.banrep.gov.co/es/minutas-08-2012")])
    pages = {
        raw("20240817174309", "https://www.banrep.gov.co/es/minutas-08-2012"): fixture(
            "wayback_radware_no_body.html"
        )
    }
    client, _, _ = make_client(settings, pages)
    result = wayback.run_wayback(cfg, client)
    assert result.no_valid == 1
    assert manifest(cfg) == {}
    [entry] = result.entries
    assert entry["status"] == "no_valid_snapshot"
    assert entry["year"] == 2012 and entry["year_basis"] == "url"
    assert entry["rejected"][0]["reason"] == "radware_challenge"


def test_run_does_not_touch_records_from_other_sources(cfg, settings):
    key = "https://www.banrep.gov.co/es/minutas-10-2016"
    scrape.write_manifest(
        cfg.path("raw") / scrape.MANIFEST_NAME,
        [
            {
                "url": key,
                "slug": "minutas-10-2016",
                "source": "manual",
                "status": "manual",
                "sha256": "x",
            }
        ],
    )
    write_index(cfg, [("20161113165756", URL_2016)])
    client, transport, _ = make_client(settings, {})
    result = wayback.run_wayback(cfg, client)
    assert transport.calls == []
    assert result.entries[0]["status"] == "in_manifest_from_manual"
    assert manifest(cfg)[key]["source"] == "manual"


def test_year_resolution_for_url_without_year(cfg, settings):
    url = "https://www.banrep.gov.co/es/noticias/minutas-banrep-sin-fecha"
    write_index(cfg, [("20260507012954", url)])
    client, _, _ = make_client(
        settings, {raw("20260507012954", url): fixture("wayback_good_2026_radware.html")}
    )
    result = wayback.run_wayback(cfg, client)
    [entry] = result.entries
    assert entry["year"] == 2026 and entry["year_basis"] == "meeting_date_in_text"
    assert "url_without_year" in entry["flags"]
    assert wayback.summarize(result.entries)["url_without_year"] == [
        {"url": url, "year": 2026, "year_basis": "meeting_date_in_text"}
    ]


def test_settings_reject_short_delay_and_foreign_hosts(cfg):
    for patch in ({"min_delay_seconds": 0.5}, {"cdx_url": "https://www.banrep.gov.co/cdx"}):
        raw_cfg = {**cfg.raw, "wayback": {**cfg.raw["wayback"], **patch}}
        with pytest.raises(ValueError):
            wayback.WaybackSettings.from_config(replace(cfg, raw=raw_cfg))


# --------------------------------------------------------------------------
# Rejected captures store and --only
# --------------------------------------------------------------------------

URL_2012 = "https://www.banrep.gov.co/es/minutas-08-2012"


def test_rejected_capture_is_stored_and_reevaluated_without_a_request(cfg, settings):
    write_index(cfg, [("20240817174309", URL_2012)])
    pages = {raw("20240817174309", URL_2012): fixture("wayback_radware_no_body.html")}
    client, _, _ = make_client(settings, pages)
    wayback.run_wayback(cfg, client)

    store_dir = cfg.path("raw") / "rejected"
    [line] = (store_dir / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
    rec = json.loads(line)
    assert rec["url"] == URL_2012 and rec["snapshot_timestamp"] == "20240817174309"
    assert rec["status"] == "rejected" and rec["reason"] == "radware_challenge"
    stored = Path(rec["path"])
    assert stored == store_dir / "minutas-08-2012" / "20240817174309.html"
    assert stored.read_bytes() == fixture("wayback_radware_no_body.html")
    assert rec["sha256"] == scrape.sha256_file(stored)
    report = json.loads((cfg.path("raw") / "wayback_report.json").read_text(encoding="utf-8"))
    assert report["entries"][0]["rejected"][0]["stored"] == rec["path"]

    # Same criterion: re-evaluated from disk, still rejected, no request.
    client2, transport2, _ = make_client(settings, pages)
    wayback.run_wayback(cfg, client2)
    assert transport2.calls == []
    assert manifest(cfg) == {}

    # New criterion that accepts it: taken from disk, no request, leaves the store.
    lax = replace(cfg, raw={**cfg.raw, "source": {**cfg.raw["source"], "min_body_chars": 1}})
    client3, transport3, _ = make_client(wayback.WaybackSettings.from_config(lax), pages)
    result = wayback.run_wayback(lax, client3)
    assert transport3.calls == []
    assert result.downloaded == 1
    assert manifest(cfg)[URL_2012]["snapshot_timestamp"] == "20240817174309"
    assert not stored.exists()
    assert (store_dir / "manifest.jsonl").read_text(encoding="utf-8") == ""
    assert "accepted_from_rejected_store" in result.entries[0]["flags"]


def test_http_errors_are_not_stored(cfg, settings):
    write_index(cfg, [("20240817174309", URL_2012)])
    client, _, _ = make_client(settings, {})  # 404
    wayback.run_wayback(cfg, client)
    assert not (cfg.path("raw") / "rejected" / "manifest.jsonl").exists()


def test_only_processes_one_slug_and_keeps_other_report_entries(cfg, settings):
    write_index(cfg, [("20161113165756", URL_2016), ("20260507012954", URL_2026)])
    first, _, _ = make_client(
        settings, {raw("20161113165756", URL_2016): fixture("wayback_good_2016.html")}
    )
    wayback.run_wayback(cfg, first)  # 2026 has no copy yet (404)

    pages = {raw("20260507012954", URL_2026): fixture("wayback_good_2026_radware.html")}
    client, transport, _ = make_client(settings, pages)
    result = wayback.run_wayback(cfg, client, only="minutas-banrep-abril-2026")

    assert transport.calls == [raw("20260507012954", URL_2026)]
    assert result.downloaded == 1 and result.cached == 0
    statuses = {e["url"]: e["status"] for e in result.entries}
    assert statuses == {
        "https://www.banrep.gov.co/es/minutas-10-2016": "downloaded",  # from the old report
        URL_2026: "downloaded",
    }
    report = json.loads((cfg.path("raw") / "wayback_report.json").read_text(encoding="utf-8"))
    assert report["summary"]["with_valid_snapshot"] == 2
    assert set(manifest(cfg)) == {"https://www.banrep.gov.co/es/minutas-10-2016", URL_2026}


def test_only_with_unknown_slug_fails_before_any_request(cfg, settings):
    write_index(cfg, [("20161113165756", URL_2016)])
    client, transport, _ = make_client(settings, {})
    with pytest.raises(ValueError, match="no-such-slug"):
        wayback.run_wayback(cfg, client, only="no-such-slug")
    assert transport.calls == []


URL_2025_07 = "https://www.banrep.gov.co/es/noticias/minutas-banrep-julio-2025"


def test_real_july_2025_capture_with_headline_title_is_accepted(cfg, settings):
    """Real copy rejected as not_a_minute_page before D20: body present, no 'minuta' in title."""
    v = wayback.evaluate_snapshot(html("minute_2025_07.html"), settings.min_body_chars)
    assert v.valid and v.reason is None
    assert not v.title_has_minuta
    assert v.title.startswith("La Junta Directiva del Banco de la República decidió por mayoría")

    write_index(cfg, [("20250806003700", URL_2025_07)])
    pages = {raw("20250806003700", URL_2025_07): fixture("minute_2025_07.html")}
    client, _, _ = make_client(settings, pages)
    result = wayback.run_wayback(cfg, client, only="minutas-banrep-julio-2025")
    assert result.downloaded == 1
    assert "title_without_minuta" in result.entries[0]["flags"]
    assert manifest(cfg)[URL_2025_07]["snapshot_timestamp"] == "20250806003700"
