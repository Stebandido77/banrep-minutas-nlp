"""Phase 1: download every minute from banrep.gov.co.

Rules (see CLAUDE.md): generic User-Agent, honor robots.txt, >= 1 s delay,
backoff on errors, idempotent via sha256, write manifest.jsonl.

The site sits behind a bot manager (Radware). When it answers with a challenge
instead of the page, the scraper raises `BlockedError` and stops. It never tries
to bypass the challenge (see docs/decisiones.md, D10).
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

from bs4 import BeautifulSoup

from banrep_minutas.config import Config
from banrep_minutas.schema import MinuteRef

MANIFEST_NAME = "manifest.jsonl"
RETRY_STATUSES = {429, 500, 502, 503, 504}
CHALLENGE_MARKERS = ("validate.perfdrive.com", "__uzdbm_", "stormcaster.js")
WORKING_PAPER_RE = re.compile(r"documento[\s-]+de[\s-]+trabajo|documento-trabajo", re.IGNORECASE)

SPANISH_MONTHS = {
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "septiembre": 9,
    "setiembre": 9,
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12,
}
_SPANISH_DATE_RE = re.compile(r"(\d{1,2})\s+de\s+([a-záéíóú]+)\s+de\s+(\d{4})", re.IGNORECASE)


class BlockedError(RuntimeError):
    """The site answered with a bot-manager challenge instead of content."""


class FetchError(RuntimeError):
    """A request failed after all retries."""


# --------------------------------------------------------------------------
# Settings and HTTP client
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class ScrapeSettings:
    base_url: str
    listing_path: str
    user_agent: str
    min_delay_seconds: float
    timeout_seconds: float
    max_retries: int
    backoff_seconds: float
    max_listing_pages: int
    min_body_chars: int

    @classmethod
    def from_config(cls, cfg: Config) -> ScrapeSettings:
        src = cfg.raw["source"]
        delay = float(src["min_delay_seconds"])
        if delay < 1.0:
            raise ValueError("source.min_delay_seconds must be >= 1.0 (scraping rules)")
        return cls(
            base_url=src["base_url"].rstrip("/"),
            listing_path=src["listing_path"],
            user_agent=src["user_agent"],
            min_delay_seconds=delay,
            timeout_seconds=float(src["timeout_seconds"]),
            max_retries=int(src["max_retries"]),
            backoff_seconds=float(src.get("backoff_seconds", 2.0)),
            max_listing_pages=int(src.get("max_listing_pages", 60)),
            min_body_chars=int(src.get("min_body_chars", 400)),
        )

    @property
    def host(self) -> str:
        return urlsplit(self.base_url).hostname or ""

    def listing_url(self, page: int) -> str:
        return f"{self.base_url}{self.listing_path}?page={page}"


class Response(Protocol):
    status_code: int
    url: str
    content: bytes
    text: str


class Transport(Protocol):
    def get(self, url: str, *, timeout: float) -> Response: ...


class SameSiteTransport:
    """requests-based transport that follows redirects only within the site.

    An off-site redirect (the bot manager sends one to validate.perfdrive.com) is
    returned as-is, so the challenge page itself is never requested.
    """

    max_redirects = 5

    def __init__(self, user_agent: str, host: str) -> None:
        import requests

        self.session = requests.Session()
        self.session.headers["User-Agent"] = user_agent
        self.host = host

    def get(self, url: str, *, timeout: float) -> Response:
        resp = self.session.get(url, timeout=timeout, allow_redirects=False)
        for _ in range(self.max_redirects):
            location = resp.headers.get("Location")
            if not (resp.is_redirect and location):
                break
            target = urljoin(resp.url, location)
            if urlsplit(target).hostname != self.host:
                resp.url = target  # surface the off-site target to the caller
                break
            resp = self.session.get(target, timeout=timeout, allow_redirects=False)
        return resp


class HttpClient:
    """Polite GET client: fixed User-Agent, minimum delay, retries with backoff.

    `transport`, `sleep` and `clock` are injectable so tests never touch the network
    or wait in real time.
    """

    def __init__(
        self,
        settings: ScrapeSettings,
        transport: Transport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.settings = settings
        self.transport = transport or SameSiteTransport(settings.user_agent, settings.host)
        self._sleep = sleep
        self._clock = clock
        self._last_request: float | None = None
        self.n_requests = 0

    def _wait_turn(self) -> None:
        if self._last_request is not None:
            elapsed = self._clock() - self._last_request
            remaining = self.settings.min_delay_seconds - elapsed
            if remaining > 0:
                self._sleep(remaining)
        self._last_request = self._clock()

    def _check_challenge(self, resp: Response) -> None:
        final_host = urlsplit(resp.url).hostname or ""
        own_host = self.settings.host.removeprefix("www.")
        if final_host and not final_host.endswith(own_host):
            raise BlockedError(f"Redirected off-site to {final_host} (bot manager challenge)")
        head = resp.content[:4096].decode("utf-8", errors="ignore")
        if any(marker in head for marker in CHALLENGE_MARKERS):
            raise BlockedError(f"Bot manager challenge returned for {resp.url}")

    def get(self, url: str) -> Response:
        last_error: str = ""
        for attempt in range(self.settings.max_retries + 1):
            if attempt > 0:
                self._sleep(self.settings.backoff_seconds * 2 ** (attempt - 1))
            self._wait_turn()
            self.n_requests += 1
            try:
                resp = self.transport.get(url, timeout=self.settings.timeout_seconds)
            except BlockedError:
                raise
            except Exception as exc:  # network errors: retry
                last_error = f"{type(exc).__name__}: {exc}"
                continue
            self._check_challenge(resp)
            if resp.status_code in RETRY_STATUSES:
                last_error = f"HTTP {resp.status_code}"
                continue
            return resp
        raise FetchError(
            f"GET {url} failed after {self.settings.max_retries + 1} tries: {last_error}"
        )


# --------------------------------------------------------------------------
# robots.txt
# --------------------------------------------------------------------------


def robots_allows(robots_txt: str, user_agent: str, urls: Iterable[str]) -> bool:
    """Pure check: does robots.txt allow `user_agent` to fetch every URL?"""
    parser = RobotFileParser()
    parser.parse(robots_txt.splitlines())
    return all(parser.can_fetch(user_agent, u) for u in urls)


def check_robots(cfg: Config, client: HttpClient | None = None) -> bool:
    """Return True if robots.txt allows fetching the listing and minute pages."""
    settings = ScrapeSettings.from_config(cfg)
    client = client or HttpClient(settings)
    resp = client.get(f"{settings.base_url}/robots.txt")
    if resp.status_code == 404:
        return True  # no robots.txt means no restrictions
    if resp.status_code != 200:
        raise FetchError(f"robots.txt returned HTTP {resp.status_code}")
    sample = [
        settings.listing_url(0),
        f"{settings.base_url}/es/noticias/junta-directiva/minutas-banrep-julio-2019",
        f"{settings.base_url}/sites/default/files/minuta.pdf",
    ]
    return robots_allows(resp.text, settings.user_agent, sample)


# --------------------------------------------------------------------------
# Listing
# --------------------------------------------------------------------------


def parse_spanish_date(text: str) -> date | None:
    """Parse '5 de octubre de 2026' (optionally preceded by the weekday)."""
    m = _SPANISH_DATE_RE.search(text)
    if not m:
        return None
    month = SPANISH_MONTHS.get(m.group(2).lower())
    if month is None:
        return None
    return date(int(m.group(3)), month, int(m.group(1)))


def is_working_paper(title: str, url: str) -> bool:
    return bool(WORKING_PAPER_RE.search(title) or WORKING_PAPER_RE.search(url))


def _row_date(cell: Any) -> date | None:
    if cell is None:
        return None
    time_tag = cell.find("time")
    if time_tag is not None and time_tag.get("datetime"):
        return date.fromisoformat(time_tag["datetime"][:10])
    return parse_spanish_date(cell.get_text(" ", strip=True))


def parse_listing(html: str, base_url: str) -> list[MinuteRef]:
    """Extract (date, title, url) from one listing page.

    Skips working-paper entries ("documento de trabajo ...") that share the listing.
    The listed date is the publication date, not the meeting date.
    """
    soup = BeautifulSoup(html, "lxml")
    refs: list[MinuteRef] = []
    for row in soup.select("table tbody tr"):
        link = row.select_one("td.views-field-title a[href]")
        if link is None:
            continue
        title = " ".join(link.get_text(" ", strip=True).split())
        url = urljoin(base_url + "/", link["href"])
        if is_working_paper(title, url):
            continue
        listed = _row_date(row.select_one("td.views-field-field-date-format"))
        refs.append(MinuteRef(title=title, url=url, listed_date=listed))
    return refs


def has_next_page(html: str) -> bool:
    soup = BeautifulSoup(html, "lxml")
    return soup.select_one("nav.pager a[rel=next], li.pager__item--next a") is not None


def iter_listing_pages(cfg: Config, client: HttpClient | None = None) -> Iterator[str]:
    """Yield the HTML of /es/minutas?page=0,1,... until a page has no entries.

    Also stops when the pager has no "next" link or at `max_listing_pages`.
    """
    settings = ScrapeSettings.from_config(cfg)
    client = client or HttpClient(settings)
    for page in range(settings.max_listing_pages):
        resp = client.get(settings.listing_url(page))
        if resp.status_code != 200:
            raise FetchError(f"Listing page {page} returned HTTP {resp.status_code}")
        html = resp.text
        soup = BeautifulSoup(html, "lxml")
        if not soup.select("table tbody tr"):
            return
        yield html
        if not has_next_page(html):
            return


# --------------------------------------------------------------------------
# Minutes
# --------------------------------------------------------------------------


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def _now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat()


def body_text_and_pdfs(html: str, page_url: str) -> tuple[str, list[str]]:
    """Return the main body text of a minute page and the PDF links inside it."""
    soup = BeautifulSoup(html, "lxml")
    body = (
        soup.select_one("article .field--name-body")
        or soup.select_one("article")
        or soup.select_one("main")
        or soup.body
        or soup
    )
    pdfs = []
    for a in body.select("a[href]"):
        href = urljoin(page_url, a["href"])
        if urlsplit(href).path.lower().endswith(".pdf") and href not in pdfs:
            pdfs.append(href)
    for a in body.select("a"):
        a.decompose()
    text = " ".join(body.get_text(" ", strip=True).split())
    return text, pdfs


def needs_pdf(html: str, page_url: str, min_body_chars: int) -> list[str]:
    """PDF links to download when the HTML body is too short to be the minute itself."""
    text, pdfs = body_text_and_pdfs(html, page_url)
    return pdfs if len(text) < min_body_chars else []


def _download(
    url: str,
    path: Path,
    client: HttpClient,
    previous: dict[str, Any] | None,
) -> dict[str, Any]:
    """Download `url` to `path` unless it is cached with a matching checksum."""
    if previous and path.exists() and previous.get("sha256") == sha256_file(path):
        return {**previous, "status": "cached"}
    resp = client.get(url)
    record: dict[str, Any] = {"url": url, "fetched_at": _now(), "path": path.as_posix()}
    if resp.status_code != 200:
        return {**record, "status": f"http_{resp.status_code}", "sha256": None}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(resp.content)
    return {**record, "status": "downloaded", "sha256": sha256_bytes(resp.content)}


def fetch_minute(
    ref: MinuteRef,
    cfg: Config,
    out_dir: Path,
    client: HttpClient | None = None,
    previous: dict[str, dict[str, Any]] | None = None,
) -> list[dict]:
    """Download one minute to `out_dir`, skipping if already present with same checksum.

    Returns manifest records (url, slug, fetched_at, status, sha256, ...): one for
    the HTML page, plus one per PDF when the page is only a wrapper for a PDF or the
    listing points straight to a PDF. `previous` maps url -> earlier manifest record.
    """
    settings = ScrapeSettings.from_config(cfg)
    client = client or HttpClient(settings)
    previous = previous or {}
    common = {
        "slug": ref.slug,
        "title": ref.title,
        "listed_date": ref.listed_date.isoformat() if ref.listed_date else None,
    }

    if ref.is_pdf:
        rec = _download(ref.url, out_dir / "pdf" / f"{ref.slug}.pdf", client, previous.get(ref.url))
        return [{**rec, **common, "kind": "pdf"}]

    html_path = out_dir / "html" / f"{ref.slug}.html"
    rec = _download(ref.url, html_path, client, previous.get(ref.url))
    records = [{**rec, **common, "kind": "html"}]
    if rec["status"] not in ("downloaded", "cached"):
        return records

    html = html_path.read_text(encoding="utf-8", errors="replace")
    for i, pdf_url in enumerate(needs_pdf(html, ref.url, settings.min_body_chars)):
        suffix = "" if i == 0 else f"-{i + 1}"
        pdf_path = out_dir / "pdf" / f"{ref.slug}{suffix}.pdf"
        pdf_rec = _download(pdf_url, pdf_path, client, previous.get(pdf_url))
        records.append({**pdf_rec, **common, "kind": "pdf"})
    return records


# --------------------------------------------------------------------------
# Manifest and orchestration
# --------------------------------------------------------------------------


def read_manifest(path: Path) -> dict[str, dict[str, Any]]:
    """Map url -> record. Later lines win."""
    if not path.exists():
        return {}
    records: dict[str, dict[str, Any]] = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rec = json.loads(line)
                records[rec["url"]] = rec
    return records


def write_manifest(path: Path, records: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".jsonl.tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        for rec in records:
            fh.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
    tmp.replace(path)


def scrape_all(cfg: Config, client: HttpClient | None = None) -> Path:
    """Run the whole scrape and return the path to manifest.jsonl.

    The manifest is rewritten even when the run stops early (blocked or failing),
    so a later run resumes and skips what is already on disk.
    """
    settings = ScrapeSettings.from_config(cfg)
    client = client or HttpClient(settings)
    out_dir = cfg.path("raw")
    manifest_path = out_dir / MANIFEST_NAME
    previous = read_manifest(manifest_path)
    merged = dict(previous)

    if not check_robots(cfg, client):
        raise PermissionError("robots.txt disallows the minutes pages")

    try:
        seen: set[str] = set()
        for html in iter_listing_pages(cfg, client):
            for ref in parse_listing(html, settings.base_url):
                if ref.url in seen:
                    continue
                seen.add(ref.url)
                for rec in fetch_minute(ref, cfg, out_dir, client, previous):
                    merged[rec["url"]] = rec
    finally:
        write_manifest(manifest_path, sorted(merged.values(), key=_manifest_key))
    return manifest_path


def _manifest_key(rec: dict[str, Any]) -> tuple[str, str]:
    return (rec.get("listed_date") or "", rec["url"])
