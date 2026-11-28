from dataclasses import dataclass, field, replace
from datetime import date
from pathlib import Path

import pytest

from banrep_minutas import scrape
from banrep_minutas.config import load_config
from banrep_minutas.schema import MinuteRef

BASE = "https://www.banrep.gov.co"
ROBOTS = """
User-agent: *
Disallow: /admin/
Disallow: /search/
Disallow: /user/login
"""


# --------------------------------------------------------------------------
# Fakes
# --------------------------------------------------------------------------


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
    """Serves canned responses by URL and records every request."""

    pages: dict[str, object]  # url -> str | bytes | FakeResponse | list (sequence) | Exception
    calls: list[str] = field(default_factory=list)

    def get(self, url, *, timeout):
        self.calls.append(url)
        item = self.pages.get(url, FakeResponse(404, url, b"not found"))
        if isinstance(item, list):
            item = item.pop(0) if len(item) > 1 else item[0]
        if isinstance(item, Exception):
            raise item
        if isinstance(item, str):
            item = item.encode("utf-8")
        if isinstance(item, bytes):
            item = FakeResponse(200, url, item)
        return item


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


@pytest.fixture
def cfg(tmp_path):
    base = load_config()
    raw = {**base.raw, "paths": {**base.raw["paths"], "raw": "raw"}}
    return replace(base, raw=raw, root=tmp_path)


def make_client(cfg, pages):
    clock = FakeClock()
    transport = FakeTransport(pages)
    client = scrape.HttpClient(
        scrape.ScrapeSettings.from_config(cfg), transport, sleep=clock.sleep, clock=clock
    )
    return client, transport, clock


# --------------------------------------------------------------------------
# robots.txt
# --------------------------------------------------------------------------


def test_robots_allows_minutes_paths():
    urls = [f"{BASE}/es/minutas?page=0", f"{BASE}/es/noticias/junta-directiva/minutas-banrep-x"]
    assert scrape.robots_allows(ROBOTS, "banrep-minutas-nlp", urls)


def test_robots_disallow_is_respected():
    assert not scrape.robots_allows("User-agent: *\nDisallow: /es/\n", "x", [f"{BASE}/es/minutas"])


def test_check_robots_uses_config_and_client(cfg):
    client, transport, _ = make_client(cfg, {f"{BASE}/robots.txt": ROBOTS})
    assert scrape.check_robots(cfg, client) is True
    assert transport.calls == [f"{BASE}/robots.txt"]


# --------------------------------------------------------------------------
# Listing
# --------------------------------------------------------------------------


def test_parse_listing_real_page_skips_working_papers(fixture_text):
    refs = scrape.parse_listing(fixture_text("listing_page0.html"), BASE)
    # The real page has 12 rows: 8 minutes and 4 working papers.
    assert len(refs) == 8
    assert all("documento-trabajo" not in r.url for r in refs)
    first = refs[0]
    assert first.url == f"{BASE}/es/noticias/junta-directiva/minutas-banrep-septiembre-2026"
    assert first.slug == "minutas-banrep-septiembre-2026"
    assert first.listed_date == date(2026, 10, 5)  # publication date, not meeting date
    assert first.title.startswith("Minutas BanRep: La Junta Directiva")
    assert refs[-1].listed_date == date(2025, 11, 6)


def test_parse_listing_handles_pdf_and_text_dates(fixture_text):
    refs = scrape.parse_listing(fixture_text("listing_last_page.html"), BASE)
    assert [r.slug for r in refs] == ["minutas-banrep-febrero-2007", "minuta-enero-2007"]
    pdf = refs[1]
    assert pdf.is_pdf
    assert pdf.listed_date == date(2007, 2, 2)  # parsed from Spanish text, no <time>


def test_parse_listing_empty_page(fixture_text):
    assert scrape.parse_listing(fixture_text("listing_empty.html"), BASE) == []


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Lunes, 5 de octubre de 2026", date(2026, 10, 5)),
        ("1 de Setiembre de 2010", date(2010, 9, 1)),
        ("sin fecha", None),
        ("3 de brumario de 2010", None),
    ],
)
def test_parse_spanish_date(text, expected):
    assert scrape.parse_spanish_date(text) == expected


@pytest.mark.parametrize(
    "title, url, expected",
    [
        ("Documento de trabajo revisado en la reunión", "/es/x", True),
        ("Documento de Trabajo", "/es/x", True),
        ("Minutas", "/es/junta-directiva/documento-trabajo-revisado-junta-mayo-2026", True),
        ("Minutas BanRep: ...", "/es/noticias/junta-directiva/minutas-banrep-julio-2026", False),
    ],
)
def test_is_working_paper(title, url, expected):
    assert scrape.is_working_paper(title, url) is expected


def test_has_next_page(fixture_text):
    assert scrape.has_next_page(fixture_text("listing_page0.html"))
    assert not scrape.has_next_page(fixture_text("listing_last_page.html"))


def listing(page: int) -> str:
    return f"{BASE}/es/minutas?page={page}"


def test_iter_listing_stops_when_no_next_link(cfg, fixture_text):
    pages = {listing(0): fixture_text("listing_page0.html")}
    pages[listing(1)] = fixture_text("listing_last_page.html")
    client, transport, _ = make_client(cfg, pages)
    assert len(list(scrape.iter_listing_pages(cfg, client))) == 2
    assert transport.calls == [listing(0), listing(1)]


def test_iter_listing_stops_on_empty_page(cfg, fixture_text):
    pages = {listing(0): fixture_text("listing_page0.html"), listing(1): "<html></html>"}
    client, transport, _ = make_client(cfg, pages)
    assert len(list(scrape.iter_listing_pages(cfg, client))) == 1
    assert transport.calls == [listing(0), listing(1)]


def test_iter_listing_respects_page_cap(cfg, fixture_text):
    raw = {**cfg.raw, "source": {**cfg.raw["source"], "max_listing_pages": 3}}
    cfg = replace(cfg, raw=raw)
    page0 = fixture_text("listing_page0.html")  # always has a "next" link
    client, _, _ = make_client(cfg, {listing(i): page0 for i in range(10)})
    assert len(list(scrape.iter_listing_pages(cfg, client))) == 3


# --------------------------------------------------------------------------
# HTTP client: delay, retries, bot manager
# --------------------------------------------------------------------------


def test_client_waits_min_delay_between_requests(cfg):
    client, _, clock = make_client(cfg, {"u1": b"a", "u2": b"b"})
    client.get("u1")
    client.get("u2")
    assert clock.sleeps == [pytest.approx(1.0)]


def test_min_delay_below_one_second_is_rejected(cfg):
    raw = {**cfg.raw, "source": {**cfg.raw["source"], "min_delay_seconds": 0.2}}
    with pytest.raises(ValueError):
        scrape.ScrapeSettings.from_config(replace(cfg, raw=raw))


def test_client_retries_with_backoff_then_succeeds(cfg):
    seq = [FakeResponse(503, "u", b""), ConnectionError("boom"), FakeResponse(200, "u", b"ok")]
    client, transport, clock = make_client(cfg, {"u": seq})
    assert client.get("u").content == b"ok"
    assert len(transport.calls) == 3
    # backoff 2 s then 4 s (min delay already covered by the backoff)
    assert clock.sleeps == [pytest.approx(2.0), pytest.approx(4.0)]


def test_client_gives_up_after_max_retries(cfg):
    client, transport, _ = make_client(cfg, {"u": FakeResponse(500, "u", b"")})
    with pytest.raises(scrape.FetchError):
        client.get("u")
    assert len(transport.calls) == 1 + cfg.raw["source"]["max_retries"]


def test_client_does_not_retry_404(cfg):
    client, transport, _ = make_client(cfg, {})
    assert client.get("u").status_code == 404
    assert len(transport.calls) == 1


def test_offsite_redirect_raises_blocked(cfg, fixture_text):
    challenge = FakeResponse(302, "https://validate.perfdrive.com/abc/?ssa=1", b"")
    client, transport, _ = make_client(cfg, {listing(0): challenge})
    with pytest.raises(scrape.BlockedError):
        client.get(listing(0))
    assert len(transport.calls) == 1  # no retries against a challenge


def test_challenge_body_raises_blocked(cfg, fixture_text):
    body = fixture_text("bot_challenge.html").encode()
    client, _, _ = make_client(cfg, {listing(0): FakeResponse(200, listing(0), body)})
    with pytest.raises(scrape.BlockedError):
        client.get(listing(0))


# --------------------------------------------------------------------------
# fetch_minute and PDFs
# --------------------------------------------------------------------------

MINUTE_URL = f"{BASE}/es/noticias/junta-directiva/minutas-banrep-julio-2019"
OLD_URL = f"{BASE}/es/noticias/junta-directiva/minutas-banrep-febrero-2007"
OLD_PDF = f"{BASE}/sites/default/files/minutas/minuta-febrero-2007.pdf"


def test_needs_pdf_only_for_wrapper_pages(fixture_text):
    assert scrape.needs_pdf(fixture_text("minute_page.html"), MINUTE_URL, 400) == []
    # footer PDF links are ignored: only links in the article body count
    assert scrape.needs_pdf(fixture_text("minute_pdf_only.html"), OLD_URL, 400) == [OLD_PDF]


def test_fetch_minute_writes_file_and_record(cfg, tmp_path, fixture_text):
    ref = MinuteRef("Minutas julio 2019", MINUTE_URL, date(2019, 8, 2))
    client, _, _ = make_client(cfg, {MINUTE_URL: fixture_text("minute_page.html")})
    [rec] = scrape.fetch_minute(ref, cfg, tmp_path, client)
    path = tmp_path / "html" / "minutas-banrep-julio-2019.html"
    assert path.exists()
    assert rec["status"] == "downloaded"
    assert rec["sha256"] == scrape.sha256_file(path)
    assert {"url", "slug", "fetched_at", "status", "sha256"} <= rec.keys()
    assert rec["listed_date"] == "2019-08-02"


def test_fetch_minute_skips_when_checksum_matches(cfg, tmp_path, fixture_text):
    ref = MinuteRef("Minutas julio 2019", MINUTE_URL)
    client, transport, _ = make_client(cfg, {MINUTE_URL: fixture_text("minute_page.html")})
    [first] = scrape.fetch_minute(ref, cfg, tmp_path, client)
    [second] = scrape.fetch_minute(ref, cfg, tmp_path, client, {MINUTE_URL: first})
    assert second["status"] == "cached"
    assert transport.calls == [MINUTE_URL]


def test_fetch_minute_redownloads_when_file_changed(cfg, tmp_path, fixture_text):
    ref = MinuteRef("Minutas julio 2019", MINUTE_URL)
    client, transport, _ = make_client(cfg, {MINUTE_URL: fixture_text("minute_page.html")})
    [first] = scrape.fetch_minute(ref, cfg, tmp_path, client)
    Path(first["path"]).write_text("corrupted", encoding="utf-8")
    [second] = scrape.fetch_minute(ref, cfg, tmp_path, client, {MINUTE_URL: first})
    assert second["status"] == "downloaded"
    assert len(transport.calls) == 2


def test_fetch_minute_downloads_pdf_for_wrapper_page(cfg, tmp_path, fixture_text):
    ref = MinuteRef("Minutas feb 2007", OLD_URL, date(2007, 3, 2))
    pages = {OLD_URL: fixture_text("minute_pdf_only.html"), OLD_PDF: b"%PDF-1.4 fake"}
    client, _, _ = make_client(cfg, pages)
    html_rec, pdf_rec = scrape.fetch_minute(ref, cfg, tmp_path, client)
    assert html_rec["kind"] == "html"
    assert pdf_rec["kind"] == "pdf"
    assert pdf_rec["slug"] == "minutas-banrep-febrero-2007"
    assert (tmp_path / "pdf" / "minutas-banrep-febrero-2007.pdf").read_bytes() == b"%PDF-1.4 fake"


def test_fetch_minute_direct_pdf_link(cfg, tmp_path):
    url = f"{BASE}/sites/default/files/minutas/minuta-enero-2007.pdf"
    client, _, _ = make_client(cfg, {url: b"%PDF-1.4"})
    [rec] = scrape.fetch_minute(MinuteRef("Minuta enero 2007", url), cfg, tmp_path, client)
    assert rec["kind"] == "pdf"
    assert (tmp_path / "pdf" / "minuta-enero-2007.pdf").exists()


def test_fetch_minute_records_http_error(cfg, tmp_path):
    client, _, _ = make_client(cfg, {})
    [rec] = scrape.fetch_minute(MinuteRef("x", MINUTE_URL), cfg, tmp_path, client)
    assert rec["status"] == "http_404"
    assert rec["sha256"] is None


# --------------------------------------------------------------------------
# End to end
# --------------------------------------------------------------------------


def site(fixture_text) -> dict[str, object]:
    refs = scrape.parse_listing(fixture_text("listing_page0.html"), BASE)
    pages: dict[str, object] = {
        f"{BASE}/robots.txt": ROBOTS,
        listing(0): fixture_text("listing_page0.html"),
        listing(1): fixture_text("listing_last_page.html"),
        OLD_URL: fixture_text("minute_pdf_only.html"),
        OLD_PDF: b"%PDF-1.4 old",
        f"{BASE}/sites/default/files/minutas/minuta-enero-2007.pdf": b"%PDF-1.4 jan",
    }
    for ref in refs:
        pages[ref.url] = fixture_text("minute_page.html")
    return pages


def test_scrape_all_end_to_end_and_idempotent(cfg, fixture_text):
    pages = site(fixture_text)
    client, transport, _ = make_client(cfg, pages)
    manifest = scrape.scrape_all(cfg, client)
    records = scrape.read_manifest(manifest)
    # 8 recent HTML minutes + 1 old HTML wrapper + its PDF + 1 direct PDF
    assert len(records) == 11
    assert {r["status"] for r in records.values()} == {"downloaded"}
    assert not any("documento-trabajo" in u for u in transport.calls)

    # Second run: only robots.txt and listing pages are requested; no minute is re-downloaded.
    client2, transport2, _ = make_client(cfg, pages)
    scrape.scrape_all(cfg, client2)
    assert transport2.calls == [f"{BASE}/robots.txt", listing(0), listing(1)]
    assert {r["status"] for r in scrape.read_manifest(manifest).values()} == {"cached"}


def test_scrape_all_keeps_partial_manifest_when_blocked(cfg, fixture_text):
    pages = site(fixture_text)
    pages[listing(1)] = FakeResponse(302, "https://validate.perfdrive.com/x", b"")
    client, _, _ = make_client(cfg, pages)
    with pytest.raises(scrape.BlockedError):
        scrape.scrape_all(cfg, client)
    records = scrape.read_manifest(cfg.path("raw") / scrape.MANIFEST_NAME)
    assert len(records) == 8  # everything from page 0 survives for the next run


def test_scrape_all_refuses_when_robots_disallows(cfg):
    pages = {f"{BASE}/robots.txt": "User-agent: *\nDisallow: /\n"}
    client, transport, _ = make_client(cfg, pages)
    with pytest.raises(PermissionError):
        scrape.scrape_all(cfg, client)
    assert transport.calls == [f"{BASE}/robots.txt"]
