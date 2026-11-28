"""Register minutes saved by hand (HTML or PDF) in the same manifest as `scrape`.

Fallback for docs/decisiones.md D10 option (c): when the bot manager blocks the
scraper, pages can be saved from a browser and ingested from a local folder. No
network access happens here.

Each accepted file is copied to `data/raw/html/<slug>.html` or
`data/raw/pdf/<slug>.pdf` (the layout `scrape` uses) and gets a manifest record
with `status: "manual"`, `source: "manual"`, `fetched_at: None` and a local
`ingested_at` timestamp. See D14 for the rules.
"""

from __future__ import annotations

import re
import shutil
import tempfile
import unicodedata
import zipfile
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup

from banrep_minutas import scrape
from banrep_minutas.config import Config
from banrep_minutas.schema import MinuteRef

HTML_SUFFIXES = {".html", ".htm"}
PDF_SUFFIXES = {".pdf"}
PDF_MAGIC = b"%PDF-"
MANUAL_STATUS = "manual"


@dataclass(frozen=True)
class HtmlMeta:
    url: str | None
    title: str
    listed_date: date | None


@dataclass
class IngestResult:
    manifest: Path
    added: int = 0
    duplicates: int = 0
    conflicts: list[tuple[Path, str]] = field(default_factory=list)
    rejected: list[tuple[Path, str]] = field(default_factory=list)


# --------------------------------------------------------------------------
# Pure helpers
# --------------------------------------------------------------------------


def slug_from_filename(name: str) -> str:
    """'Minutas BanRep_ julio de 2019.html' -> 'minutas-banrep-julio-de-2019'."""
    stem = name.rsplit(".", 1)[0] if "." in name else name
    ascii_stem = unicodedata.normalize("NFKD", stem).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", ascii_stem.lower()).strip("-")


def html_metadata(html: str) -> HtmlMeta:
    """Canonical URL, title and publication date of a saved minute page."""
    soup = BeautifulSoup(html, "lxml")
    url = None
    canonical = soup.select_one("link[rel=canonical][href]")
    og_url = soup.select_one("meta[property='og:url'][content]")
    if canonical is not None:
        url = canonical["href"].strip()
    elif og_url is not None:
        url = og_url["content"].strip()
    if url and not url.startswith(("http://", "https://")):
        url = None

    heading = soup.select_one("h1.page-title") or soup.select_one("h1") or soup.title
    title = " ".join(heading.get_text(" ", strip=True).split()) if heading else ""

    listed: date | None = None
    scope = soup.select_one("article") or soup
    time_tag = scope.find("time")
    if time_tag is not None:
        if time_tag.get("datetime"):
            listed = date.fromisoformat(time_tag["datetime"][:10])
        else:
            listed = scrape.parse_spanish_date(time_tag.get_text(" ", strip=True))
    return HtmlMeta(url=url, title=title, listed_date=listed)


def _is_challenge(data: bytes) -> bool:
    head = data[:4096].decode("utf-8", errors="ignore")
    return any(marker in head for marker in scrape.CHALLENGE_MARKERS)


# --------------------------------------------------------------------------
# Folder ingestion
# --------------------------------------------------------------------------


def _describe(path: Path, data: bytes) -> tuple[str, dict[str, Any]] | str:
    """Return (kind, fields) for an acceptable file, or a rejection reason."""
    suffix = path.suffix.lower()
    if suffix in PDF_SUFFIXES:
        if not data.startswith(PDF_MAGIC):
            return "not a PDF (missing %PDF- header)"
        slug = slug_from_filename(path.name)
        return "pdf", {"url": f"manual:pdf/{slug}", "slug": slug, "title": "", "listed_date": None}

    if _is_challenge(data):
        return "bot manager challenge page, not a minute"
    meta = html_metadata(data.decode("utf-8", errors="replace"))
    if meta.url:
        slug = MinuteRef(title=meta.title, url=meta.url).slug
        url = meta.url
    else:
        slug = slug_from_filename(path.name)
        url = f"manual:html/{slug}"
    listed = meta.listed_date.isoformat() if meta.listed_date else None
    return "html", {"url": url, "slug": slug, "title": meta.title, "listed_date": listed}


def ingest_folder(cfg: Config, folder: Path) -> IngestResult:
    """Register every HTML/PDF file in `folder` (recursively) in manifest.jsonl.

    A file is skipped as a duplicate when the manifest already holds its URL or its
    sha256. A file whose URL or target path is taken by different content is a
    conflict: it is reported and nothing is overwritten.
    """
    folder = Path(folder)
    if not folder.is_dir():
        raise NotADirectoryError(f"Not a folder: {folder}")

    out_dir = cfg.path("raw")
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / scrape.MANIFEST_NAME
    merged = scrape.read_manifest(manifest_path)
    result = IngestResult(manifest=manifest_path)
    known_hashes = {r.get("sha256") for r in merged.values() if r.get("sha256")}

    files = sorted(
        p
        for p in folder.rglob("*")
        if p.is_file() and p.suffix.lower() in HTML_SUFFIXES | PDF_SUFFIXES | {".zip"}
    )
    for src in files:
        if src.suffix.lower() == ".zip":
            try:
                with zipfile.ZipFile(src) as archive:
                    with tempfile.TemporaryDirectory(dir=out_dir) as temporary:
                        unpacked = Path(temporary)
                        for member in archive.infolist():
                            if (
                                member.is_dir()
                                or Path(member.filename).suffix.lower()
                                not in HTML_SUFFIXES | PDF_SUFFIXES
                            ):
                                continue
                            if (
                                member.filename.startswith("/")
                                or ".." in Path(member.filename).parts
                            ):
                                result.rejected.append((src, "unsafe ZIP member"))
                                continue
                            target = unpacked / member.filename
                            target.parent.mkdir(parents=True, exist_ok=True)
                            target.write_bytes(archive.read(member))
                        nested = ingest_folder(cfg, unpacked)
                        result.added += nested.added
                        result.duplicates += nested.duplicates
                        result.conflicts.extend(nested.conflicts)
                        result.rejected.extend(nested.rejected)
                        merged = scrape.read_manifest(manifest_path)
                        known_hashes = {r.get("sha256") for r in merged.values() if r.get("sha256")}
            except (OSError, zipfile.BadZipFile) as exc:
                result.rejected.append((src, f"invalid ZIP: {exc}"))
            continue
        data = src.read_bytes()
        described = _describe(src, data)
        if isinstance(described, str):
            result.rejected.append((src, described))
            continue
        kind, fields = described
        digest = scrape.sha256_bytes(data)
        existing = merged.get(fields["url"])

        if digest in known_hashes:
            result.duplicates += 1
            continue
        if existing is not None:
            result.conflicts.append(
                (src, f"manifest already has {fields['url']} with other content")
            )
            continue
        dest = out_dir / kind / f"{fields['slug']}.{kind}"
        if dest.exists() and dest.resolve() != src.resolve():
            if scrape.sha256_file(dest) != digest:
                result.conflicts.append((src, f"{dest.as_posix()} exists with other content"))
                continue
        if dest.resolve() != src.resolve():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)

        merged[fields["url"]] = {
            **fields,
            "kind": kind,
            "path": dest.as_posix(),
            "sha256": digest,
            "status": MANUAL_STATUS,
            "source": "manual",
            "acquisition_source": "manual",
            "fetched_at": None,
            "ingested_at": scrape._now(),
            "original_name": src.name,
        }
        known_hashes.add(digest)
        result.added += 1

    scrape.write_manifest(manifest_path, sorted(merged.values(), key=scrape._manifest_key))
    from banrep_minutas.acquisition import Inventory

    inventory = Inventory(out_dir / "inventory.jsonl")
    for record in merged.values():
        if record.get("source") == "manual" and record["url"] not in inventory.entries:
            inventory.entries[record["url"]] = {
                key: record.get(key) for key in ("url", "slug", "title", "listed_date")
            } | {"source": "manual"}
    inventory.save()
    return result
