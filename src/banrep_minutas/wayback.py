"""Phase 1 fallback: download minutes from the Internet Archive (Wayback Machine).

banrep.gov.co blocks automated clients with a bot manager (docs/decisiones.md D10).
This module never contacts banrep.gov.co: it reads the Wayback CDX index and the raw
captures ("id_" URLs, original bytes without the Wayback banner) from archive.org.

Rules (D16): one connection at a time, >= 1 s between requests, project User-Agent,
timeout and backoff. HTTP 429 or 503 stops the run (`RateLimitedError`) and the
partial manifest is kept. For each minute URL the oldest capture that holds the body
of the minute is kept; every rejected capture is logged in the report with a reason.

Rejected captures that returned HTML are stored under `data/raw/rejected/` with their
own manifest (`rejected/manifest.jsonl`, one line per URL and timestamp, with the
reason). A later run re-evaluates them from disk instead of downloading them again, so
a change of criterion does not cost requests (D20). The page title is recorded but is
not a rejection criterion: since 2023 the <h1> is a headline that may lack "minuta".
"""

from __future__ import annotations

import json
import re
import statistics
import time
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlencode, urlsplit

from bs4 import BeautifulSoup

from banrep_minutas import scrape
from banrep_minutas.config import Config
from banrep_minutas.schema import MinuteRef

ARCHIVE_HOST = "web.archive.org"
SITE_ROOT = "https://www.banrep.gov.co"
STOP_STATUSES = {429, 503}
RETRY_STATUSES = {500, 502, 504}
BODY_SELECTORS = (".field--name-body", ".field-name-body", "article", "main")
MINUTE_PARENTS = ("/es", "/es/noticias", "/es/noticias/junta-directiva")
LISTING_PATHS = {"/es/minutas"}
_SNAPSHOT_TS_RE = re.compile(r"/web/(\d{14})id_/")
_YEAR_RE = re.compile(r"(?<!\d)(20[0-3]\d)(?!\d)")
_MEETING_RE = re.compile(
    r"(\d{1,2})\s+de\s+([a-záéíóú]+)\s+de\s+(\d{4})\s+se\s+llev", re.IGNORECASE
)


class RateLimitedError(RuntimeError):
    """archive.org answered 429 or 503: stop and keep the partial manifest."""


# --------------------------------------------------------------------------
# Settings and HTTP client
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class WaybackSettings:
    cdx_url: str
    snapshot_base: str
    prefixes: tuple[str, ...]
    user_agent: str
    min_delay_seconds: float
    timeout_seconds: float
    max_retries: int
    backoff_seconds: float
    max_candidates_per_url: int
    min_body_chars: int
    index_file: str
    report_file: str
    first_year: int
    rejected_dir: str = "rejected"

    @classmethod
    def from_config(cls, cfg: Config) -> WaybackSettings:
        wb = cfg.raw["wayback"]
        src = cfg.raw["source"]
        delay = float(wb["min_delay_seconds"])
        if delay < 1.0:
            raise ValueError("wayback.min_delay_seconds must be >= 1.0")
        for url in (wb["cdx_url"], wb["snapshot_base"]):
            if urlsplit(url).hostname != ARCHIVE_HOST:
                raise ValueError(f"wayback URLs must point to {ARCHIVE_HOST}, got {url}")
        return cls(
            cdx_url=wb["cdx_url"],
            snapshot_base=wb["snapshot_base"].rstrip("/"),
            prefixes=tuple(wb["prefixes"]),
            user_agent=src["user_agent"],
            min_delay_seconds=delay,
            timeout_seconds=float(wb["timeout_seconds"]),
            max_retries=int(wb["max_retries"]),
            backoff_seconds=float(wb["backoff_seconds"]),
            max_candidates_per_url=int(wb["max_candidates_per_url"]),
            min_body_chars=int(src.get("min_body_chars", 400)),
            index_file=wb.get("index_file", "wayback_index.json"),
            report_file=wb.get("report_file", "wayback_report.json"),
            first_year=int(wb.get("first_year", 2012)),
            rejected_dir=wb.get("rejected_dir", "rejected"),
        )


class ArchiveClient:
    """Sequential GET client for archive.org with delay, retries and hard stops."""

    def __init__(
        self,
        settings: WaybackSettings,
        transport: scrape.Transport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.settings = settings
        self.transport = transport or scrape.SameSiteTransport(settings.user_agent, ARCHIVE_HOST)
        self._sleep = sleep
        self._clock = clock
        self._last_request: float | None = None
        self.n_requests = 0

    def _wait_turn(self) -> None:
        if self._last_request is not None:
            remaining = self.settings.min_delay_seconds - (self._clock() - self._last_request)
            if remaining > 0:
                self._sleep(remaining)
        self._last_request = self._clock()

    def get(self, url: str) -> scrape.Response:
        if urlsplit(url).hostname != ARCHIVE_HOST:
            raise ValueError(f"Refusing to request a non-archive.org URL: {url}")
        last_error = ""
        for attempt in range(self.settings.max_retries + 1):
            if attempt > 0:
                self._sleep(self.settings.backoff_seconds * 2 ** (attempt - 1))
            self._wait_turn()
            self.n_requests += 1
            try:
                resp = self.transport.get(url, timeout=self.settings.timeout_seconds)
            except Exception as exc:  # network errors: retry
                last_error = f"{type(exc).__name__}: {exc}"
                continue
            if urlsplit(resp.url).hostname not in (None, "", ARCHIVE_HOST):
                raise scrape.FetchError(f"archive.org redirected off-site to {resp.url}")
            if resp.status_code in STOP_STATUSES:
                raise RateLimitedError(f"archive.org answered HTTP {resp.status_code} for {url}")
            if resp.status_code in RETRY_STATUSES:
                last_error = f"HTTP {resp.status_code}"
                continue
            return resp
        raise scrape.FetchError(
            f"GET {url} failed after {self.settings.max_retries + 1} tries: {last_error}"
        )


# --------------------------------------------------------------------------
# Index (CDX)
# --------------------------------------------------------------------------


@dataclass(frozen=True, order=True)
class Capture:
    timestamp: str  # YYYYMMDDhhmmss
    original: str

    @property
    def captured_on(self) -> date:
        return datetime.strptime(self.timestamp[:8], "%Y%m%d").date()

    def raw_url(self, snapshot_base: str) -> str:
        return f"{snapshot_base}/{self.timestamp}id_/{self.original}"


def parse_cdx_json(text: str) -> list[Capture]:
    """CDX `output=json`: header row then rows; an empty body means no results."""
    if not text.strip():
        return []
    rows = json.loads(text)
    if not rows:
        return []
    header = rows[0]
    ts_i, orig_i = header.index("timestamp"), header.index("original")
    return [Capture(r[ts_i], r[orig_i]) for r in rows[1:]]


def cdx_query_url(settings: WaybackSettings, prefix: str) -> str:
    params = [
        ("url", prefix),
        ("matchType", "prefix"),
        ("output", "json"),
        ("fl", "timestamp,original,statuscode,mimetype"),
        ("filter", "statuscode:200"),
        ("filter", "mimetype:text/html"),
    ]
    return f"{settings.cdx_url}?{urlencode(params)}"


def query_cdx(settings: WaybackSettings, client: ArchiveClient) -> list[Capture]:
    """One CDX query per configured prefix; all captures, not collapsed."""
    captures: set[Capture] = set()
    for prefix in settings.prefixes:
        resp = client.get(cdx_query_url(settings, prefix))
        if resp.status_code != 200:
            raise scrape.FetchError(f"CDX query for {prefix} returned HTTP {resp.status_code}")
        captures.update(parse_cdx_json(resp.text))
    return sorted(captures)


def load_index(path: Path) -> list[Capture]:
    """Read the index. Accepts the current format and the first exploratory dump.

    Current: {"captures": [[timestamp, original], ...], ...}.
    Exploratory (2026-11-05): {normalized_url: [timestamp, original, status, mime]}.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and "captures" in data:
        rows: Iterable[Any] = data["captures"]
    elif isinstance(data, dict):
        rows = data.values()
    else:
        rows = data
    return sorted({Capture(str(r[0]), str(r[1])) for r in rows})


def write_index(path: Path, captures: list[Capture], prefixes: Iterable[str]) -> None:
    payload = {
        "generated_at": scrape._now(),
        "source": "web.archive.org CDX API (statuscode:200, mimetype:text/html)",
        "prefixes": list(prefixes),
        "captures": [[c.timestamp, c.original] for c in captures],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")


# --------------------------------------------------------------------------
# URL classification
# --------------------------------------------------------------------------


def canonical_url(original: str) -> str:
    """http/https, with or without www, query and trailing slash -> one key."""
    path = urlsplit(original).path.rstrip("/").lower()
    return f"{SITE_ROOT}{path}"


def classify_url(url: str) -> str | None:
    """None if `url` looks like a minute page, else the reason it is excluded."""
    path = urlsplit(url).path
    decoded = unquote(path)
    if any(ch.isspace() for ch in decoded) or "%" in path:
        return "garbage_url"  # e.g. bot-manager block text pasted into the URL
    if path in LISTING_PATHS:
        return "listing_page"
    parent, _, last = path.rpartition("/")
    if parent not in MINUTE_PARENTS or not last.startswith("minuta"):
        return "not_a_minute_url"
    if scrape.is_working_paper("", url):
        return "working_paper"
    return None


def year_from_url(url: str) -> int | None:
    years = _YEAR_RE.findall(urlsplit(url).path.rsplit("/", 1)[-1])
    return int(years[-1]) if years else None


def group_captures(
    captures: Iterable[Capture],
) -> tuple[dict[str, list[Capture]], dict[str, str]]:
    """Split captures into minute URLs (oldest first) and excluded URLs with reasons."""
    minutes: dict[str, set[Capture]] = defaultdict(set)
    excluded: dict[str, str] = {}
    for cap in captures:
        key = canonical_url(cap.original)
        reason = classify_url(key)
        if reason:
            excluded[key] = reason
        else:
            minutes[key].add(cap)
    return {k: sorted(v) for k, v in sorted(minutes.items())}, excluded


# --------------------------------------------------------------------------
# Snapshot evaluation (pure)
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Verdict:
    valid: bool
    reason: str | None
    body_chars: int
    radware_script: bool
    title: str
    publication_date: date | None
    meeting_date: date | None
    title_has_minuta: bool = True


def has_radware_markers(html: str) -> bool:
    return any(marker in html for marker in scrape.CHALLENGE_MARKERS)


def minute_body_text(soup: BeautifulSoup) -> str:
    """Longest text among the body containers used by the site over time.

    Links, scripts, styles and navigation are dropped, as in D11. There is no
    fallback to <body>: a page without one of these containers has no minute body.
    """
    best = ""
    for selector in BODY_SELECTORS:
        el = soup.select_one(selector)
        if el is None:
            continue
        el = BeautifulSoup(str(el), "lxml")
        for tag in el.select("a, script, style, nav, noscript"):
            tag.decompose()
        text = " ".join(el.get_text(" ", strip=True).split())
        if len(text) > len(best):
            best = text
    return best


def _page_title(soup: BeautifulSoup) -> str:
    heading = soup.select_one("h1.page-title") or soup.select_one("h1") or soup.title
    return " ".join(heading.get_text(" ", strip=True).split()) if heading else ""


def _publication_date(soup: BeautifulSoup) -> date | None:
    scope = soup.select_one("article") or soup.select_one("main") or soup
    tag = scope.find("time")
    if tag is None:
        return None
    if tag.get("datetime"):
        try:
            return date.fromisoformat(tag["datetime"][:10])
        except ValueError:
            return None
    return scrape.parse_spanish_date(tag.get_text(" ", strip=True))


def meeting_date_hint(title: str, body: str) -> date | None:
    """Meeting date stated in the title, else '<d> de <mes> de <yyyy> se llevó a cabo'."""
    found = scrape.parse_spanish_date(title)
    if found:
        return found
    m = _MEETING_RE.search(body)
    if m is None:
        return None
    day, month, year = m.groups()
    return scrape.parse_spanish_date(f"{day} de {month} de {year}")


def evaluate_snapshot(html: str, min_body_chars: int) -> Verdict:
    """Is this capture the minute itself, and not the Radware challenge?

    The site injects the Radware script in every page since about 2024, so the
    markers alone do not disqualify a capture: it is a challenge page when the
    markers are present and the minute body is missing.

    The title is not a criterion (D20): since 2023 the <h1> is a headline such as
    "Minutas BanRep: la Junta ..." and some captures carry another one. A title
    without "minuta" only sets `title_has_minuta = False`, reported as a flag. The
    URL was already classified as a minute URL by `classify_url`.
    """
    soup = BeautifulSoup(html, "lxml")
    radware = has_radware_markers(html)
    body = minute_body_text(soup)
    title = _page_title(soup)
    pub = _publication_date(soup)
    meeting = meeting_date_hint(title, body)
    reason: str | None = None
    if len(body) < min_body_chars:
        reason = "radware_challenge" if radware else "no_minute_body"
    has_minuta = "minuta" in title.lower()
    return Verdict(reason is None, reason, len(body), radware, title, pub, meeting, has_minuta)


# --------------------------------------------------------------------------
# Store of rejected captures
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class StoredResponse:
    """A capture read back from disk; same shape as `scrape.Response`."""

    status_code: int
    url: str
    content: bytes

    @property
    def text(self) -> str:
        return self.content.decode("utf-8", errors="replace")


class RejectedStore:
    """Rejected captures on disk plus `manifest.jsonl` keyed by (url, snapshot_timestamp).

    Only captures that came back as HTTP 200 are stored: they are the ones a new
    criterion could accept. HTTP and fetch errors are logged in the report without a
    file and are requested again on a later run.
    """

    MANIFEST = "manifest.jsonl"

    def __init__(self, root: Path) -> None:
        self.root = root
        self.manifest_path = root / self.MANIFEST
        self.records: dict[tuple[str, str], dict[str, Any]] = {}
        if self.manifest_path.exists():
            for line in self.manifest_path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rec = json.loads(line)
                    self.records[(rec["url"], rec["snapshot_timestamp"])] = rec

    def load(self, url: str, timestamp: str) -> StoredResponse | None:
        """The stored capture, if its file exists and matches its sha256."""
        rec = self.records.get((url, timestamp))
        if rec is None or not rec.get("path"):
            return None
        path = Path(rec["path"])
        if not path.exists() or scrape.sha256_file(path) != rec.get("sha256"):
            return None
        return StoredResponse(200, rec["wayback_url"], path.read_bytes())

    def save(
        self, url: str, cap: Capture, resp: scrape.Response, reason: str, body_chars: int
    ) -> str:
        slug = MinuteRef(title="", url=url).slug
        dest = self.root / slug / f"{cap.timestamp}.html"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(resp.content)
        self.records[(url, cap.timestamp)] = {
            "url": url,
            "slug": slug,
            "snapshot_timestamp": cap.timestamp,
            "original_url": cap.original,
            "wayback_url": resp.url,
            "fetched_at": scrape._now(),
            "status": "rejected",
            "reason": reason,
            "body_chars": body_chars,
            "path": dest.as_posix(),
            "sha256": scrape.sha256_bytes(resp.content),
        }
        return dest.as_posix()

    def update_reason(self, url: str, timestamp: str, reason: str, body_chars: int) -> str:
        rec = self.records[(url, timestamp)]
        rec.update(reason=reason, body_chars=body_chars, reevaluated_at=scrape._now())
        return str(rec["path"])

    def drop(self, url: str, timestamp: str) -> None:
        """A stored capture accepted under the current criterion leaves the store."""
        rec = self.records.pop((url, timestamp), None)
        if rec and rec.get("path"):
            Path(rec["path"]).unlink(missing_ok=True)

    def write(self) -> None:
        if not self.records and not self.manifest_path.exists():
            return
        scrape.write_manifest(self.manifest_path, [self.records[k] for k in sorted(self.records)])


# --------------------------------------------------------------------------
# Orchestration
# --------------------------------------------------------------------------


@dataclass
class WaybackResult:
    manifest: Path
    report: Path
    downloaded: int = 0
    cached: int = 0
    no_valid: int = 0
    entries: list[dict[str, Any]] = field(default_factory=list)
    excluded: dict[str, str] = field(default_factory=dict)
    stopped: str | None = None


def _resolve_year(
    url_year: int | None, meeting: date | None, pub: date | None, captured: date | None
) -> tuple[int | None, str | None]:
    if meeting:
        return meeting.year, "meeting_date_in_text"
    if url_year:
        return url_year, "url"
    if pub:
        return pub.year, "publication_date"
    if captured:
        return captured.year, "snapshot_date"
    return None, None


def _reference_date(pub: date | None, meeting: date | None) -> tuple[date | None, str | None]:
    """Publication date unless it is missing or a later re-publication (site migration)."""
    if pub and (meeting is None or 0 <= (pub - meeting).days <= 120):
        return pub, "publication_date"
    if meeting:
        return meeting, "meeting_date"
    return None, None


def _entry_for(
    url: str,
    caps: list[Capture],
    verdict: Verdict | None,
    chosen: dict[str, Any] | None,
    rejected: list[dict[str, Any]],
    status: str,
) -> dict[str, Any]:
    url_year = year_from_url(url)
    captured = (
        datetime.strptime(chosen["snapshot_timestamp"][:8], "%Y%m%d").date() if chosen else None
    )
    pub = verdict.publication_date if verdict else None
    meeting = verdict.meeting_date if verdict else None
    year, basis = _resolve_year(url_year, meeting, pub, captured)
    ref, ref_basis = _reference_date(pub, meeting)
    flags = []
    if url_year is None:
        flags.append("url_without_year")
    if url_year and meeting and url_year != meeting.year:
        flags.append("url_year_differs_from_text")
    if pub and meeting and ref_basis == "meeting_date":
        flags.append("publication_date_is_republication")
    if chosen and chosen.get("radware_script"):
        flags.append("radware_script_in_page")
    if chosen and verdict and not verdict.title_has_minuta:
        flags.append("title_without_minuta")
    if chosen and chosen.get("from_rejected_store"):
        flags.append("accepted_from_rejected_store")
    return {
        "url": url,
        "status": status,
        "n_captures": len(caps),
        "original_urls": sorted({c.original for c in caps}),
        "chosen": chosen,
        "rejected": rejected,
        "title": verdict.title if verdict else None,
        "publication_date": pub.isoformat() if pub else None,
        "meeting_date_hint": meeting.isoformat() if meeting else None,
        "year": year,
        "year_basis": basis,
        "reference_date_basis": ref_basis,
        "days_snapshot_after_reference": (captured - ref).days if (captured and ref) else None,
        "flags": flags,
    }


def _pick_snapshot(
    caps: list[Capture],
    settings: WaybackSettings,
    client: ArchiveClient,
    store: RejectedStore | None = None,
) -> tuple[Capture | None, scrape.Response | None, Verdict | None, list[dict[str, Any]]]:
    """Try captures oldest first; return the first valid one and the rejections.

    With a `store`, a capture rejected in an earlier run is re-evaluated from disk
    (no request). New rejections with an HTML body are saved to the store; a stored
    capture that is now valid is returned and removed from the store.
    """
    rejected: list[dict[str, Any]] = []
    for cap in caps[: settings.max_candidates_per_url]:
        url = canonical_url(cap.original)
        stored = store.load(url, cap.timestamp) if store else None
        resp: scrape.Response
        if stored is not None:
            resp = stored
        else:
            try:
                resp = client.get(cap.raw_url(settings.snapshot_base))
            except scrape.FetchError as exc:
                rejected.append({"timestamp": cap.timestamp, "reason": f"fetch_error: {exc}"})
                continue
            if resp.status_code != 200:
                rejected.append({"timestamp": cap.timestamp, "reason": f"http_{resp.status_code}"})
                continue
        verdict = evaluate_snapshot(
            resp.content.decode("utf-8", errors="replace"), settings.min_body_chars
        )
        if verdict.valid:
            if stored is not None and store is not None:
                store.drop(url, cap.timestamp)
            return cap, resp, verdict, rejected
        entry: dict[str, Any] = {
            "timestamp": cap.timestamp,
            "reason": verdict.reason,
            "body_chars": verdict.body_chars,
        }
        if store is not None:
            reason = verdict.reason or ""
            if stored is None:
                entry["stored"] = store.save(url, cap, resp, reason, verdict.body_chars)
            else:
                entry["stored"] = store.update_reason(
                    url, cap.timestamp, reason, verdict.body_chars
                )
        rejected.append(entry)
    skipped = len(caps) - settings.max_candidates_per_url
    if skipped > 0:
        rejected.append({"timestamp": None, "reason": f"not_tried: {skipped} newer captures"})
    return None, None, None, rejected


def _load_report(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {e["url"]: e for e in data.get("entries", [])}


def run_wayback(
    cfg: Config,
    client: ArchiveClient | None = None,
    refresh_index: bool = False,
    only: str | None = None,
) -> WaybackResult:
    """Download the oldest valid capture of every minute URL in the index.

    The manifest and the report are written even when the run stops early, so a
    later run resumes. Records already in the manifest from this source with a
    matching sha256 are not requested again.

    `only` restricts the run to the minute URLs whose slug equals it; the report
    keeps the previous entries of every other URL.
    """
    settings = WaybackSettings.from_config(cfg)
    client = client or ArchiveClient(settings)
    out_dir = cfg.path("raw")
    manifest_path = out_dir / scrape.MANIFEST_NAME
    index_path = out_dir / settings.index_file
    report_path = out_dir / settings.report_file
    result = WaybackResult(manifest=manifest_path, report=report_path)

    if refresh_index or not index_path.exists():
        write_index(index_path, query_cdx(settings, client), settings.prefixes)
    groups, result.excluded = group_captures(load_index(index_path))

    merged = scrape.read_manifest(manifest_path)
    old_report = _load_report(report_path)
    slugs = {r["slug"]: r["url"] for r in merged.values() if r.get("slug")}
    order = sorted(groups, key=lambda u: (groups[u][0].timestamp, u))
    if only is not None:
        order = [u for u in order if MinuteRef(title="", url=u).slug == only]
        if not order:
            raise ValueError(f"No minute URL in the index has slug {only!r}")
    store = RejectedStore(out_dir / settings.rejected_dir)

    try:
        for url in order:
            caps = groups[url]
            slug = MinuteRef(title="", url=url).slug
            existing = merged.get(url)
            if existing is not None and existing.get("source") == "wayback":
                path = Path(existing["path"])
                if path.exists() and scrape.sha256_file(path) == existing.get("sha256"):
                    merged[url] = {**existing, "status": "cached"}
                    prior = old_report.get(url) or _entry_for(url, caps, None, None, [], "cached")
                    result.entries.append({**prior, "status": "cached"})
                    result.cached += 1
                    continue
            elif existing is not None:
                result.entries.append(
                    _entry_for(
                        url,
                        caps,
                        None,
                        None,
                        [],
                        f"in_manifest_from_{existing.get('source', 'scrape')}",
                    )
                )
                continue
            if slugs.get(slug, url) != url:
                entry = _entry_for(url, caps, None, None, [], "alias_skipped")
                entry["flags"].append(f"same_slug_as {slugs[slug]}")
                result.entries.append(entry)
                continue

            cap, resp, verdict, rejected = _pick_snapshot(caps, settings, client, store)
            if cap is None or resp is None or verdict is None:
                result.entries.append(
                    _entry_for(url, caps, None, None, rejected, "no_valid_snapshot")
                )
                result.no_valid += 1
                continue

            match = _SNAPSHOT_TS_RE.search(resp.url)
            timestamp = match.group(1) if match else cap.timestamp
            dest = out_dir / "html" / f"{slug}.html"
            if dest.exists() and scrape.sha256_file(dest) != scrape.sha256_bytes(resp.content):
                entry = _entry_for(url, caps, verdict, None, rejected, "conflict")
                entry["flags"].append(f"{dest.as_posix()} exists with other content")
                result.entries.append(entry)
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(resp.content)
            chosen = {
                "snapshot_timestamp": timestamp,
                "wayback_url": resp.url,
                "body_chars": verdict.body_chars,
                "radware_script": verdict.radware_script,
                "from_rejected_store": isinstance(resp, StoredResponse),
            }
            merged[url] = {
                "url": url,
                "slug": slug,
                "title": verdict.title,
                "listed_date": verdict.publication_date.isoformat()
                if verdict.publication_date
                else None,
                "kind": "html",
                "path": dest.as_posix(),
                "sha256": scrape.sha256_bytes(resp.content),
                "status": "downloaded",
                "fetched_at": scrape._now(),
                "source": "wayback",
                "snapshot_timestamp": timestamp,
                "wayback_url": resp.url,
                "original_url": cap.original,
            }
            slugs[slug] = url
            result.entries.append(_entry_for(url, caps, verdict, chosen, rejected, "downloaded"))
            result.downloaded += 1
    except RateLimitedError as exc:
        result.stopped = str(exc)
        raise
    finally:
        _relabel_aliases(result, slugs)
        if only is not None:
            done = {e["url"] for e in result.entries}
            result.entries = [e for u, e in old_report.items() if u not in done] + result.entries
        store.write()
        scrape.write_manifest(manifest_path, sorted(merged.values(), key=scrape._manifest_key))
        _write_report(report_path, index_path, result)
    return result


def _relabel_aliases(result: WaybackResult, slugs: dict[str, str]) -> None:
    """A URL without a valid copy whose slug was downloaded under another URL is an alias."""
    for entry in result.entries:
        if entry["status"] != "no_valid_snapshot":
            continue
        owner = slugs.get(MinuteRef(title="", url=entry["url"]).slug)
        if owner and owner != entry["url"]:
            entry["status"] = "alias_skipped"
            entry["flags"].append(f"same_slug_as {owner}")
            result.no_valid -= 1


def _write_report(path: Path, index_path: Path, result: WaybackResult) -> None:
    payload = {
        "generated_at": scrape._now(),
        "index": index_path.name,
        "stopped": result.stopped,
        "summary": summarize(result.entries),
        "entries": result.entries,
        "excluded_urls": [{"url": u, "reason": r} for u, r in sorted(result.excluded.items())],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")


def summarize(entries: list[dict[str, Any]]) -> dict[str, Any]:
    """Counts per year, minutes without a valid copy, and capture lag in days."""
    have = [e for e in entries if e["status"] in ("downloaded", "cached")]
    per_year = Counter(e["year"] for e in have if e.get("year"))
    meetings: dict[str, list[str]] = defaultdict(list)
    for e in have:
        if e.get("meeting_date_hint"):
            meetings[e["meeting_date_hint"]].append(e["url"])
    lags = [e["days_snapshot_after_reference"] for e in have]
    lags = [d for d in lags if d is not None]
    return {
        "minutes_per_year": dict(sorted(per_year.items())),
        "with_valid_snapshot": len(have),
        "without_valid_snapshot": sum(e["status"] == "no_valid_snapshot" for e in entries),
        "possible_duplicates": {d: u for d, u in sorted(meetings.items()) if len(u) > 1},
        "url_without_year": [
            {"url": e["url"], "year": e.get("year"), "year_basis": e.get("year_basis")}
            for e in entries
            if "url_without_year" in e.get("flags", [])
        ],
        "lag_days_median": statistics.median(lags) if lags else None,
        "lag_days_max": max(lags) if lags else None,
        "lag_reference_basis": dict(Counter(e.get("reference_date_basis") for e in have)),
    }
