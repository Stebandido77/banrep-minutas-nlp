"""Inventory and permitted, resumable Phase 1 acquisition adapters."""

from __future__ import annotations

import json
import os
import tempfile
import zipfile
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from banrep_minutas import scrape
from banrep_minutas.config import Config
from banrep_minutas.schema import MinuteRef


def _write_jsonl(path: Path, records: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False
    ) as handle:
        temporary = Path(handle.name)
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    os.replace(temporary, path)


class Inventory:
    """Observed listing entries; absent years remain unknown, never inferred."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.entries: dict[str, dict[str, Any]] = {}
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    item = json.loads(line)
                    self.entries[item["url"]] = item

    def add_refs(self, refs: Iterable[MinuteRef], source: str) -> int:
        added = 0
        for ref in refs:
            if ref.url in self.entries:
                continue
            self.entries[ref.url] = {
                "url": ref.url,
                "slug": ref.slug,
                "title": ref.title,
                "listed_date": ref.listed_date.isoformat() if ref.listed_date else None,
                "source": source,
            }
            added += 1
        self.save()
        return added

    def add_listing_folder(self, folder: Path, base_url: str) -> int:
        if not folder.is_dir():
            raise NotADirectoryError(folder)
        count = 0
        for page in sorted((*folder.rglob("*.html"), *folder.rglob("*.htm"))):
            count += self.add_refs(
                scrape.parse_listing(page.read_text(encoding="utf-8"), base_url),
                f"local_listing:{page.name}",
            )
        return count

    def save(self) -> None:
        _write_jsonl(self.path, sorted(self.entries.values(), key=lambda x: x["url"]))

    def coverage(self, manifest: dict[str, dict[str, Any]], first_year: int) -> dict[int, dict]:
        today = datetime.now(UTC).year
        years = range(first_year, today + 1)
        result = {y: {"known": 0, "acquired": 0, "missing": 0, "unknown": True} for y in years}
        for entry in self.entries.values():
            date = entry.get("listed_date")
            if not date or not str(date)[:4].isdigit():
                continue
            year = int(str(date)[:4])
            if year not in result:
                continue
            result[year]["known"] += 1
            record = manifest.get(entry["url"])
            if record and _record_valid(record):
                result[year]["acquired"] += 1
            else:
                result[year]["missing"] += 1
            result[year]["unknown"] = False
        return result


def _record_valid(record: dict[str, Any]) -> bool:
    path = Path(record.get("path") or "")
    return bool(
        record.get("sha256") and path.is_file() and scrape.sha256_file(path) == record["sha256"]
    )


@dataclass
class AcquireResult:
    inventory: Path
    manifest: Path
    downloaded: int = 0
    cached: int = 0
    duplicates: int = 0
    sources: dict[str, str] = field(default_factory=dict)
    failures: list[dict[str, str]] = field(default_factory=list)


class DownloadManager:
    """Persist each successful document and each classified failure immediately."""

    def __init__(self, raw_dir: Path, inventory: Inventory, result: AcquireResult) -> None:
        self.raw_dir = raw_dir
        self.inventory = inventory
        self.result = result
        self.records = scrape.read_manifest(result.manifest)
        self.hashes = {r.get("sha256") for r in self.records.values() if r.get("sha256")}
        failure_path = raw_dir / "acquisition_failures.jsonl"
        self.failure_history = (
            [
                json.loads(line)
                for line in failure_path.read_text(encoding="utf-8").splitlines()
                if line
            ]
            if failure_path.exists()
            else []
        )

    def failure(self, source: str, url: str, category: str, detail: str) -> None:
        item = {"source": source, "url": url, "category": category, "detail": detail}
        self.result.failures.append(item)
        self.failure_history.append(item)
        _write_jsonl(self.raw_dir / "acquisition_failures.jsonl", self.failure_history)

    def save(
        self,
        url: str,
        data: bytes,
        kind: str,
        slug: str,
        source: str,
        *,
        title: str = "",
        listed_date: str | None = None,
    ) -> None:
        if kind not in {"html", "pdf"} or not slug or "/" in slug or "\\" in slug:
            self.failure(source, url, "invalid_metadata", "invalid kind or slug")
            return
        if (kind == "pdf" and not data.startswith(b"%PDF-")) or (
            kind == "html"
            and (
                not data.strip()
                or any(
                    marker in data[:4096].decode("utf-8", errors="ignore")
                    for marker in scrape.CHALLENGE_MARKERS
                )
            )
        ):
            self.failure(source, url, "invalid_document", "document signature or challenge")
            return
        digest = scrape.sha256_bytes(data)
        previous = self.records.get(url)
        if previous and previous.get("sha256") == digest and _record_valid(previous):
            self.result.cached += 1
            return
        if digest in self.hashes and not (previous and previous.get("sha256") == digest):
            self.result.duplicates += 1
            return
        target = self.raw_dir / kind / f"{slug}.{kind}"
        if (
            target.exists()
            and scrape.sha256_file(target) != digest
            and not (
                previous
                and previous.get("sha256") == digest
                and previous.get("path") == target.as_posix()
            )
        ):
            self.failure(source, url, "conflict", f"target already exists: {target}")
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as handle:
            temp = Path(handle.name)
            handle.write(data)
        os.replace(temp, target)
        record = {
            "url": url,
            "slug": slug,
            "title": title,
            "listed_date": listed_date,
            "kind": kind,
            "path": target.as_posix(),
            "sha256": digest,
            "status": "downloaded",
            "fetched_at": datetime.now(UTC).isoformat(),
            "acquisition_source": source,
        }
        self.records[url] = record
        self.hashes.add(digest)
        scrape.write_manifest(
            self.result.manifest, sorted(self.records.values(), key=scrape._manifest_key)
        )
        self.result.downloaded += 1

    def fetch(self, entry: dict[str, Any], client: scrape.HttpClient, source: str) -> None:
        url = entry["url"]
        previous = self.records.get(url)
        if previous and _record_valid(previous):
            self.result.cached += 1
            if previous.get("kind") == "html":
                self._follow_pdfs(entry, Path(previous["path"]).read_bytes(), client, source)
            return
        try:
            response = client.get(url)
        except scrape.BlockedError:
            raise
        except scrape.FetchError as exc:
            self.failure(source, url, "transient_exhausted", str(exc))
            return
        if response.status_code != 200:
            self.failure(source, url, f"http_{response.status_code}", "HTTP response")
            return
        kind = "pdf" if urlsplit(url).path.lower().endswith(".pdf") else "html"
        self.save(
            url,
            response.content,
            kind,
            entry["slug"],
            source,
            title=entry.get("title", ""),
            listed_date=entry.get("listed_date"),
        )
        if kind == "html" and url in self.records:
            self._follow_pdfs(entry, response.content, client, source)

    def _follow_pdfs(
        self, entry: dict[str, Any], data: bytes, client: scrape.HttpClient, source: str
    ) -> None:
        html = data.decode("utf-8", errors="replace")
        for number, pdf_url in enumerate(
            scrape.needs_pdf(html, entry["url"], client.settings.min_body_chars), start=1
        ):
            if not _robots_permits_path_cached(client, pdf_url):
                self.failure(source, pdf_url, "robots_denied", "robots.txt disallows document")
                continue
            slug = entry["slug"] + (f"-{number}" if number > 1 else "")
            self.inventory.add_refs([MinuteRef(title=entry.get("title", ""), url=pdf_url)], source)
            pdf_entry = self.inventory.entries[pdf_url]
            pdf_entry.update(slug=slug, listed_date=entry.get("listed_date"))
            self.inventory.save()
            self.fetch(pdf_entry, client, source)


def _site_client(cfg: Config, base_url: str, client: scrape.HttpClient | None) -> scrape.HttpClient:
    if client is not None:
        return client
    settings = scrape.ScrapeSettings.from_config(cfg)
    from dataclasses import replace

    return scrape.HttpClient(replace(settings, base_url=base_url.rstrip("/")))


def _official(cfg: Config, manager: DownloadManager, client: scrape.HttpClient) -> None:
    settings = client.settings
    listing = settings.listing_url(0)
    if not _robots_permits_path_cached(client, listing):
        raise PermissionError("robots.txt disallows official listing")
    for page in scrape.iter_listing_pages(cfg, client):
        refs = scrape.parse_listing(page, settings.base_url)
        manager.inventory.add_refs(refs, "official")
        for ref in refs:
            if not _robots_permits_path_cached(client, ref.url):
                manager.failure(
                    "official", ref.url, "robots_denied", "robots.txt disallows document"
                )
                continue
            manager.fetch(manager.inventory.entries[ref.url], client, "official")


def _robots_permits_path_cached(client: scrape.HttpClient, url: str) -> bool:
    # Robots is fetched once per client run and parsed for each document path.
    parser = getattr(client, "_acquisition_robots", None)
    if parser is None:
        from urllib.robotparser import RobotFileParser

        response = client.get(f"{client.settings.base_url}/robots.txt")
        if response.status_code == 404:
            parser = True
        elif response.status_code != 200:
            raise scrape.FetchError(f"robots.txt HTTP {response.status_code}")
        else:
            parser = RobotFileParser()
            parser.parse(response.text.splitlines())
        client._acquisition_robots = parser
    return parser is True or parser.can_fetch(client.settings.user_agent, url)


def _repository(
    cfg: Config,
    manager: DownloadManager,
    repository: dict[str, Any],
    client: scrape.HttpClient | None = None,
) -> None:
    name = repository["name"]
    base_url = repository["base_url"].rstrip("/")
    if not repository.get("automated_access_verified"):
        raise PermissionError("automated access has not been verified")
    client = _site_client(cfg, base_url, client)
    index_url = repository["index_url"]
    if urlsplit(index_url).hostname != urlsplit(base_url).hostname:
        raise ValueError("index URL must belong to repository host")
    if not _robots_permits_path_cached(client, index_url):
        raise PermissionError("robots.txt disallows repository index")
    response = client.get(index_url)
    if response.status_code != 200:
        raise scrape.FetchError(f"repository index HTTP {response.status_code}")
    refs = scrape.parse_listing(response.text, base_url)
    manager.inventory.add_refs(refs, name)
    for ref in refs:
        if urlsplit(ref.url).hostname != urlsplit(base_url).hostname:
            manager.failure(name, ref.url, "invalid_metadata", "off-host document URL")
        elif _robots_permits_path_cached(client, ref.url):
            manager.fetch(manager.inventory.entries[ref.url], client, name)
        else:
            manager.failure(name, ref.url, "robots_denied", "robots.txt disallows document")


def _bulk(manager: DownloadManager, archive: Path) -> None:
    """Authorized ZIP export with index.jsonl or index/*.json metadata."""
    with zipfile.ZipFile(archive) as zf:
        metadata = []
        for name in zf.namelist():
            if name == "index.jsonl":
                metadata.extend(
                    json.loads(line) for line in zf.read(name).splitlines() if line.strip()
                )
            elif name.startswith("index/") and name.endswith(".json"):
                metadata.append(json.loads(zf.read(name)))
        if not metadata:
            raise ValueError("ZIP export has no document index")
        for item in metadata:
            try:
                member = item["file"]
                if member.startswith("/") or ".." in Path(member).parts:
                    raise ValueError("unsafe ZIP member")
                url = item["url"]
                if urlsplit(url).scheme not in {"http", "https"}:
                    raise ValueError("original URL is required")
                kind = item["kind"]
                slug = item["slug"]
                manager.inventory.add_refs(
                    [MinuteRef(title=item.get("title", ""), url=url, listed_date=None)],
                    f"bulk:{archive.name}",
                )
                entry = manager.inventory.entries[url]
                entry["slug"] = slug
                if item.get("listed_date"):
                    entry["listed_date"] = item["listed_date"]
                    manager.inventory.save()
                manager.save(
                    url,
                    zf.read(member),
                    kind,
                    slug,
                    "bulk",
                    title=item.get("title", ""),
                    listed_date=item.get("listed_date"),
                )
            except (KeyError, ValueError) as exc:
                manager.failure(
                    "bulk", str(item.get("file", archive)), "invalid_metadata", str(exc)
                )


def acquire(
    cfg: Config,
    *,
    official_client: scrape.HttpClient | None = None,
    repository_clients: dict[str, scrape.HttpClient] | None = None,
    bulk_archives: list[Path] | None = None,
    enable_official: bool | None = None,
) -> AcquireResult:
    """Run independent adapters; one challenged source cannot stop the others."""
    raw = cfg.path("raw")
    settings = cfg.raw.get("acquisition", {})
    inventory = Inventory(raw / "inventory.jsonl")
    result = AcquireResult(inventory.path, raw / scrape.MANIFEST_NAME)
    manager = DownloadManager(raw, inventory, result)
    for folder in settings.get("local_listing_folders", []):
        try:
            inventory.add_listing_folder(cfg.root / folder, cfg.raw["source"]["base_url"])
            result.sources[f"listing:{folder}"] = "complete"
        except (OSError, ValueError) as exc:
            manager.failure("local_listing", folder, "invalid_listing", str(exc))
    for archive in (
        bulk_archives
        if bulk_archives is not None
        else [cfg.root / p for p in settings.get("bulk_archives", [])]
    ):
        try:
            _bulk(manager, Path(archive))
            result.sources[f"bulk:{Path(archive).name}"] = "complete"
        except (OSError, ValueError, zipfile.BadZipFile) as exc:
            manager.failure("bulk", str(archive), "invalid_archive", str(exc))
            result.sources[f"bulk:{Path(archive).name}"] = "failed"
    for repository in settings.get("repositories", []):
        name = repository.get("name", "unnamed")
        try:
            _repository(cfg, manager, repository, (repository_clients or {}).get(name))
            result.sources[name] = "complete"
        except scrape.BlockedError as exc:
            manager.failure(name, repository.get("index_url", ""), "blocked", str(exc))
            result.sources[name] = "blocked"
        except (PermissionError, scrape.FetchError, KeyError, ValueError, OSError) as exc:
            manager.failure(name, repository.get("index_url", ""), "source_unavailable", str(exc))
            result.sources[name] = "unavailable"
    if enable_official if enable_official is not None else settings.get("official_enabled", True):
        try:
            _official(
                cfg, manager, _site_client(cfg, cfg.raw["source"]["base_url"], official_client)
            )
            result.sources["official"] = "complete"
        except scrape.BlockedError as exc:
            manager.failure("official", cfg.raw["source"]["base_url"], "blocked", str(exc))
            result.sources["official"] = "blocked"
        except (PermissionError, scrape.FetchError, OSError) as exc:
            manager.failure(
                "official", cfg.raw["source"]["base_url"], "source_unavailable", str(exc)
            )
            result.sources["official"] = "unavailable"
    return result


def coverage(cfg: Config) -> dict[int, dict]:
    inventory = Inventory(cfg.path("raw") / "inventory.jsonl")
    manifest = scrape.read_manifest(cfg.path("raw") / scrape.MANIFEST_NAME)
    return inventory.coverage(manifest, int(cfg.raw["source"]["first_year"]))
