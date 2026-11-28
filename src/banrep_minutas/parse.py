"""Phase 2: turn raw HTML minutes into paragraphs, section headers, dates and attendees.

The site changed layout several times between 2012 and 2026 (docs/decisiones.md D18).
Each rule below was checked by hand against real captures of every era:

- Body: the body field of the article node (`.field-name-body`, `.field--name-body` or
  `div.body.field` inside `.node`). Never `<main>` or `<body>`: from 2019 on, `<main>`
  also holds a sidebar that lists the board members, which would pass for attendees.
- Lead: from 2022 on the first sentences of the minute sit in a separate "lead" field
  (`field-general-txt`). It is kept as the first paragraph.
- Meeting date: opening sentence ("El 22 de marzo de 2013 se llevó a cabo"), then the
  title ("del 18 de marzo de 2016", "de julio 27 de 2018"), then the lead ("En su sesión
  del 30 de junio", year from the slug or the publication date), then the slug
  ("30-03-2023", "29-julio-2022", "abril-30-2020"). Pages that state no day at all
  (2024-2026) get an estimate from the publication date. `meeting_date_basis` says which
  rule was used.
- Attendees: the "con la presencia de ..." sentence (2012 to May 2020). None afterwards.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup, NavigableString, Tag
from bs4.element import PreformattedString

from banrep_minutas import regimes, scrape
from banrep_minutas.config import Config
from banrep_minutas.schema import Minute, MinuteRef

BODY_SELECTOR = ".field-name-body, .field--name-body, div.body.field"
LEAD_SELECTOR = ".field-name-field-general-txt, .field--name-field-general-txt"
PUBDATE_SELECTOR = ".field-name-field-date-format, .field--name-field-date-format"
BLOCK_TAGS = ["p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote"]
HEADER_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
MAX_HEADER_CHARS = 120
REPUBLICATION_DAYS = 120  # same rule as D16: a later "publication" is a site migration
ESTIMATE_BUSINESS_DAYS = 2  # median lag 2019-2023, see D18

MONTHS = {**scrape.SPANISH_MONTHS, "august": 8}
_MONTH = "(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + ")"
_DMY = re.compile(rf"(\d{{1,2}})\s+(?:de\s+)?{_MONTH}\s+(?:de\s+|del\s+)?(\d{{4}})", re.I)
_MDY = re.compile(rf"{_MONTH}\s+(\d{{1,2}})\s*(?:de|del|,)\s*(\d{{4}})", re.I)
_OPENING = re.compile(rf"\bEl\s+(\d{{1,2}})\s+de\s+{_MONTH}\s+de\s+(\d{{4}})\s+se\s+llev", re.I)
_SESSION = re.compile(
    rf"(?:sesi[oó]n|reuni[oó]n)\s+(?:del|de)\s+"
    rf"(?:(\d{{1,2}})\s+(?:de\s+)?{_MONTH}|{_MONTH}\s+(\d{{1,2}}))(?:\s+de\s+(\d{{4}}))?",
    re.I,
)
_SLUG_DMY_NUM = re.compile(r"(?<!\d)(\d{1,2})-(\d{1,2})-(\d{4})$")
_SLUG_DMY = re.compile(rf"(?<!\d)(\d{{1,2}})-{_MONTH}-(\d{{4}})$", re.I)
_SLUG_MDY = re.compile(rf"{_MONTH}-(\d{{1,2}})-(\d{{4}})$", re.I)
_SLUG_MY = re.compile(rf"(?:{_MONTH}|(?<!\d)(\d{{1,2}}))-(\d{{4}})$", re.I)
_NUMERIC_DATE = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})")
_PRESENCE = re.compile(
    r"con\s+la\s+presencia\s+(?:de\s+)?(.+?)(?:,\s*en\s+la\s+cual|\.\s+(?=[A-ZÁÉÍÓÚ])|\.?$)",
    re.I | re.S,
)
_ROLE = re.compile(
    r"(?:\b(?:el|la|los|las|del|de|y)\s+)*"
    r"(?:ministr[oa]\s+de\s+hacienda\s+y\s+cr[eé]dito\s+p[uú]blico"
    r"|gerente\s+general(?:\s*\(e\))?"
    r"|(?:co)?director(?:es|as|a)?(?:\s+doctores|\s+de\s+dedicaci[oó]n\s+exclusiva)?"
    r"|miembros\s+de\s+dedicaci[oó]n\s+exclusiva)\s*[,:]?",
    re.I,
)
_NAME_SPLIT = re.compile(r"\s*[,;]\s*|\s+y\s+")
_SIGNATURE = re.compile(r"^Bogot[aá]\b", re.I)
_NOTE = re.compile(r"^(?:_{3,}|\*|\(?actualizaci[oó]n\b|publicado:|documentos relacionados$)", re.I)
_SPACE_BEFORE_PUNCT = re.compile(r"\s+([,.;:)\]])")
_SPACE_AFTER_OPEN = re.compile(r"([(\[¿¡])\s+")


class ParseError(ValueError):
    """The page has no minute body (wrong page, challenge page or PDF wrapper)."""


# --------------------------------------------------------------------------
# Text helpers
# --------------------------------------------------------------------------


def clean_text(el: Tag) -> str:
    """Visible text of an element with normalized spaces (no space before punctuation)."""
    text = " ".join(el.get_text(" ", strip=True).split())
    text = _SPACE_BEFORE_PUNCT.sub(r"\1", text)
    return _SPACE_AFTER_OPEN.sub(r"\1", text)


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def parse_date_dmy(text: str) -> date | None:
    """'18 de Marzo de 2016', '06 mayo 2025' or '3 Agosto 2021'."""
    m = _DMY.search(text)
    if m is None:
        return None
    return _safe_date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))


def parse_date_mdy(text: str) -> date | None:
    """'julio 27 de 2018' or 'abril 30 de 2020'."""
    m = _MDY.search(text)
    if m is None:
        return None
    return _safe_date(int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2)))


def subtract_business_days(day: date, n: int) -> date:
    """Go back n weekdays (Monday to Friday). Holidays are not modeled."""
    while n > 0:
        day -= timedelta(days=1)
        if day.weekday() < 5:
            n -= 1
    return day


def _last_weekday_of_month(year: int, month: int) -> date:
    first_next = date(year + month // 12, month % 12 + 1, 1)
    day = first_next - timedelta(days=1)
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day


# --------------------------------------------------------------------------
# Page structure
# --------------------------------------------------------------------------


def find_body(soup: BeautifulSoup) -> Tag | None:
    """Body field of the article node; the longest one if there are several.

    Body fields outside an article node belong to sidebar blocks and are ignored.
    `article` is accepted as a node for hand-saved or synthetic pages.
    """
    best: Tag | None = None
    best_len = -1
    for el in soup.select(BODY_SELECTOR):
        in_node = el.find_parent(lambda t: t.name == "article" or "node" in (t.get("class") or []))
        if in_node is None:
            continue
        n = len(el.get_text(" ", strip=True))
        if n > best_len:
            best, best_len = el, n
    return best


def _node_of(body: Tag) -> Tag:
    node = body.find_parent(lambda t: t.name == "article" or "node" in (t.get("class") or []))
    return node if node is not None else body


def page_title(soup: BeautifulSoup) -> str:
    heading = soup.select_one("h1.page-title") or soup.select_one("h1") or soup.title
    if heading is None:
        return ""
    title = clean_text(heading)
    if heading.name == "title":
        title = title.split(" | ")[0]
    return title


def publication_date(node: Tag) -> date | None:
    """Date of the 'Fecha de publicación' field: <time>, then content=, then its text."""
    field = node.select_one(PUBDATE_SELECTOR)
    scope = field if field is not None else node
    tag = scope.find("time", attrs={"datetime": True})
    if tag is not None:
        try:
            return date.fromisoformat(str(tag["datetime"])[:10])
        except ValueError:
            pass
    tag = scope.find(attrs={"content": re.compile(r"^\d{4}-\d{2}-\d{2}")})
    if tag is not None:
        return date.fromisoformat(str(tag["content"])[:10])
    if field is None:
        return None
    text = clean_text(field)
    found = parse_date_dmy(text)
    if found:
        return found
    m = _NUMERIC_DATE.search(text)
    return _safe_date(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else None


@dataclass
class Block:
    text: str
    kind: str  # header | body | note


@dataclass
class _Run:
    text: str
    bold: bool
    link: bool


_BREAK = None  # a <br> inside a block


def _runs(el: Tag) -> list[_Run | None]:
    """Text runs of a block in document order, with bold/link flags; None for <br>."""
    out: list[_Run | None] = []
    for node in el.descendants:
        if isinstance(node, Tag):
            if node.name == "br":
                out.append(_BREAK)
            continue
        if not isinstance(node, NavigableString) or isinstance(node, PreformattedString):
            continue
        bold = link = False
        for parent in node.parents:
            if parent is el:
                break
            bold = bold or parent.name in ("strong", "b")
            link = link or parent.name == "a"
        out.append(_Run(str(node), bold, link))
    return out


def _segments(el: Tag) -> list[tuple[str, float, float]]:
    """Split a block at runs of two or more <br> (one <br> is a space).

    Returns (text, bold share, link share) per segment. Drupal 7 pages (2014-2017)
    keep the whole minute in one <p> with paragraphs separated by <br><br>.
    """
    groups: list[list[_Run]] = [[]]
    pending_breaks = 0
    for run in _runs(el):
        if run is _BREAK:
            pending_breaks += 1
            continue
        if not run.text.strip():
            if pending_breaks:
                continue
            groups[-1].append(run)
            continue
        if pending_breaks >= 2:
            groups.append([])
        elif pending_breaks == 1:
            groups[-1].append(_Run(" ", False, False))
        pending_breaks = 0
        groups[-1].append(run)
    out: list[tuple[str, float, float]] = []
    for group in groups:
        raw = "".join(r.text for r in group)
        text = _SPACE_AFTER_OPEN.sub(r"\1", _SPACE_BEFORE_PUNCT.sub(r"\1", " ".join(raw.split())))
        if not text:
            continue
        total = sum(len(r.text.strip()) for r in group) or 1
        bold = sum(len(r.text.strip()) for r in group if r.bold) / total
        link = sum(len(r.text.strip()) for r in group if r.link) / total
        out.append((text, bold, link))
    return out


def _is_header(tag_name: str, text: str, bold_share: float) -> bool:
    if tag_name in HEADER_TAGS:
        return True
    if len(text) > MAX_HEADER_CHARS or text.endswith((".", ":", ";", ",")):
        return False
    if bold_share >= 0.95:
        return True
    letters = [c for c in text if c.isalpha()]
    return len(letters) >= 4 and sum(c.isupper() for c in letters) / len(letters) > 0.8


def body_blocks(body: Tag) -> list[Block]:
    """Paragraphs of the body in document order, classified as header, body or note.

    Leaf blocks are <p>, <li>, <h1>-<h6>, <blockquote> and <div> that contain no other
    block; each is split at <br><br>. Dropped: segments that are mostly link text
    (attachment lists) and the signature line ("Bogotá DC, agosto 3 de 2018"). Page
    notes ("Publicado: 13:43 ...", "(Actualización ...)", footnotes that start with
    "*") are kept with kind "note" so later phases can leave them out.
    """
    blocks: list[Block] = []
    for el in body.find_all([*BLOCK_TAGS, "div"]):
        if el.find([*BLOCK_TAGS, "div"]) is not None:
            continue
        for text, bold, link in _segments(el):
            if link >= 0.8:
                continue
            if _SIGNATURE.match(text) and len(text) <= 40:
                continue
            if _NOTE.match(text):
                blocks.append(Block(text.lstrip("_ "), "note"))
            elif _is_header(el.name, text, bold):
                blocks.append(Block(text, "header"))
            else:
                blocks.append(Block(text, "body"))
    return blocks


# --------------------------------------------------------------------------
# Dates and attendees
# --------------------------------------------------------------------------


def _session_date(texts: list[str], year_hint: int | None, pub: date | None) -> date | None:
    for text in texts:
        m = _SESSION.search(text)
        if m is None:
            continue
        day = int(m.group(1) or m.group(4))
        month = MONTHS[(m.group(2) or m.group(3)).lower()]
        year = int(m.group(5)) if m.group(5) else year_hint
        if year is None and pub is not None:
            year = pub.year - 1 if month > pub.month else pub.year
        if year is not None:
            return _safe_date(year, month, day)
    return None


def slug_date(slug: str) -> tuple[date | None, tuple[int, int] | None]:
    """Full date stated in the slug, else (None, (year, month)) when only the month is."""
    for rx, order in ((_SLUG_DMY_NUM, "dmy_num"), (_SLUG_DMY, "dmy"), (_SLUG_MDY, "mdy")):
        m = rx.search(slug)
        if m is None:
            continue
        a, b, c = m.groups()
        if order == "dmy_num":
            return _safe_date(int(c), int(b), int(a)), None
        if order == "dmy":
            return _safe_date(int(c), MONTHS[b.lower()], int(a)), None
        return _safe_date(int(c), MONTHS[a.lower()], int(b)), None
    m = _SLUG_MY.search(slug)
    if m is None:
        return None, None
    month = MONTHS[m.group(1).lower()] if m.group(1) else int(m.group(2))
    if not 1 <= month <= 12:
        return None, None
    return None, (int(m.group(3)), month)


def estimate_meeting_date(pub: date | None, slug_month: tuple[int, int] | None) -> date | None:
    """Meeting date for pages that state no day: publication minus 2 business days.

    The estimate is kept inside the month named by the slug; without a publication
    date, the last weekday of that month is used.
    """
    if pub is None:
        return _last_weekday_of_month(*slug_month) if slug_month else None
    guess = subtract_business_days(pub, ESTIMATE_BUSINESS_DAYS)
    if slug_month and (guess.year, guess.month) != slug_month:
        year, month = slug_month
        last = _last_weekday_of_month(year, month)
        guess = last if guess > last else date(year, month, 1)
    return guess


def meeting_date(
    title: str, paragraphs: list[str], slug: str, pub: date | None
) -> tuple[date | None, str | None]:
    """Meeting date and the rule that produced it (see module docstring)."""
    head = paragraphs[:3]
    for text in head:
        m = _OPENING.search(text)
        if m:
            found = _safe_date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))
            if found:
                return found, "text"
    found = parse_date_dmy(title) or parse_date_mdy(title)
    if found:
        return found, "title"
    from_slug, slug_month = slug_date(slug)
    year_hint = from_slug.year if from_slug else (slug_month[0] if slug_month else None)
    found = _session_date(head, year_hint, pub)
    if found:
        return found, "text_without_year"
    if from_slug:
        return from_slug, "slug"
    found = estimate_meeting_date(pub, slug_month)
    if found:
        return found, "estimated_from_publication" if pub else "estimated_month_end"
    return None, None


def parse_attendees(text: str) -> list[str] | None:
    """Names in 'con la presencia del Ministro ..., X, el Gerente General, Y y los
    Directores, A, B y C.' Role words are dropped; order is kept. None if absent."""
    m = _PRESENCE.search(text)
    if m is None:
        return None
    names: list[str] = []
    for chunk in _ROLE.split(m.group(1)):
        for raw in _NAME_SPLIT.split(chunk):
            name = raw.strip(" ,;.")
            name = re.sub(r"^(?:y|e)\s+", "", name)
            if len(name.split()) >= 2 and name not in names:
                names.append(name)
    return names or None


# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------


def parse_minute_html(html: str, url: str) -> Minute:
    """Extract meeting date, publication date, title, paragraphs, headers and attendees.

    Raises ParseError when the page has no minute body.
    """
    soup = BeautifulSoup(html, "lxml")
    body = find_body(soup)
    if body is None:
        raise ParseError(f"no minute body in {url}")
    node = _node_of(body)
    for tag in body.select("script, style, noscript"):
        tag.decompose()

    paragraphs: list[str] = []
    sections: list[str | None] = []
    kinds: list[str] = []
    headers: list[str] = []
    lead = node.select_one(LEAD_SELECTOR)
    if lead is not None and clean_text(lead):
        paragraphs.append(clean_text(lead))
        sections.append(None)
        kinds.append("lead")
    current: str | None = None
    attendees: list[str] | None = None
    for block in body_blocks(body):
        if block.kind == "header":
            headers.append(block.text)
            current = block.text
            continue
        kind = block.kind
        if kind == "body" and attendees is None and len(paragraphs) < 3:
            attendees = parse_attendees(block.text)
            if attendees is not None:
                kind = "attendance"
        paragraphs.append(block.text)
        sections.append(current)
        kinds.append(kind)
    if not paragraphs:
        raise ParseError(f"empty minute body in {url}")

    title = page_title(soup)
    slug = MinuteRef(title=title, url=url).slug
    pub = publication_date(node)
    meeting, basis = meeting_date(title, paragraphs, slug, pub)
    return Minute(
        minute_id=slug,
        url=url,
        meeting_date=meeting,
        publication_date=pub,
        title=title,
        paragraphs=paragraphs,
        section_headers=headers,
        attendees=attendees,
        meeting_date_basis=basis,
        paragraph_sections=sections,
        paragraph_kinds=kinds,
    )


def _snapshot_date(rec: dict[str, Any]) -> date | None:
    ts = rec.get("snapshot_timestamp")
    return datetime.strptime(ts[:8], "%Y%m%d").date() if ts else None


def _resolve_path(cfg: Config, rec: dict[str, Any]) -> Path:
    path = Path(rec.get("path") or "")
    if path.is_file():
        return path
    return cfg.path("raw") / "html" / f"{rec['slug']}.html"


def mark_duplicates(meta: list[dict[str, Any]]) -> None:
    """Same meeting date under two URLs: keep the copy closest to the meeting.

    A record without a Wayback snapshot (official download or hand-saved) wins over an
    archived copy; between archived copies the earliest snapshot wins, as in D16.
    """
    by_meeting: dict[date, list[dict[str, Any]]] = defaultdict(list)
    for row in meta:
        if row["meeting_date"] is not None and not row["parse_error"]:
            by_meeting[row["meeting_date"]].append(row)
    for rows in by_meeting.values():
        if len(rows) < 2:
            continue
        rows.sort(key=lambda r: (r["snapshot_date"] is not None, r["snapshot_date"] or date.min))
        for dup in rows[1:]:
            dup["duplicate_of"] = rows[0]["minute_id"]


REGIME_COLUMNS: dict[str, Any] = {
    "focal_in_office_by_dates": None,
    "focal_present_by_attendance": None,
    "focal_present": None,
    "treatment_basis": None,
    "regime": None,
    "transition": None,
    "attendance_agrees_with_dates": None,
    "format_regime": None,
    "format_regime_text": None,
    "format_regime_agrees": None,
    "n_core_words": 0,
    "n_context_words": 0,
}


def annotate_regimes(meta: list[dict[str, Any]], rows: list[dict[str, Any]], cfg: Config) -> None:
    """Add treatment (D4, D20), format regime and core blocks (D21), in place.

    Paragraph rows get `block` and `in_core`. Meta rows of unique, parsed meetings get
    the REGIME_COLUMNS; duplicates and parse errors keep the defaults.
    """
    spells = regimes.focal_spells(cfg.focal_events())
    formats = regimes.format_regimes_from_config(cfg.raw)
    by_minute: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        by_minute[r["minute_id"]].append(r)
    words: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for mid, paras in by_minute.items():
        paras.sort(key=lambda p: p["paragraph_idx"])
        blocks = regimes.paragraph_blocks([(p["section"], p["kind"], p["text"]) for p in paras])
        for p, block in zip(paras, blocks, strict=True):
            p["block"] = block
            p["in_core"] = block == "core"
            words[mid][block] += len(p["text"].split())

    for m in meta:
        for key, default in REGIME_COLUMNS.items():
            m.setdefault(key, default)
    live = [m for m in meta if m["meeting_date"] and not m["duplicate_of"] and not m["parse_error"]]
    transition = regimes.transition_flags(
        [m["meeting_date"] for m in live], spells, cfg.transition_meetings
    )
    for m, in_transition in zip(live, transition, strict=True):
        attendees = (m["attendees"] or "").split("; ") if m["has_attendance"] else None
        attendees = [a for a in attendees if a] if attendees is not None else None
        t = regimes.treatment_for(m["meeting_date"], attendees, cfg.focal_member, spells)
        headers = m["section_headers"].split(" | ") if m["section_headers"] else []
        context_words = words[m["minute_id"]]["context"]
        by_text = regimes.format_from_text(headers, context_words)
        fmt = regimes.format_regime_for(m["meeting_date"], formats)
        m.update(
            focal_in_office_by_dates=t.in_office_by_dates,
            focal_present_by_attendance=t.present_by_attendance,
            focal_present=t.focal_present,
            treatment_basis=t.treatment_basis,
            regime=t.regime,
            transition=in_transition,
            attendance_agrees_with_dates=t.attendance_agrees_with_dates,
            format_regime=fmt.name if fmt else None,
            format_regime_text=by_text,
            format_regime_agrees=(by_text in fmt.text_formats) if fmt else None,
            n_core_words=words[m["minute_id"]]["core"],
            n_context_words=context_words,
        )


def parse_all(cfg: Config) -> tuple[Path, Path]:
    """Parse every HTML minute in the manifest into data/interim.

    Writes minutes.parquet (one row per paragraph, duplicates excluded) and
    minutes_meta.parquet (one row per manifest record, including parse errors and
    duplicates). PDF records are listed in the meta table with a parse error: PDF
    extraction is not implemented because no minute in the corpus is PDF-only.
    """
    import pandas as pd

    manifest = scrape.read_manifest(cfg.path("raw") / scrape.MANIFEST_NAME)
    meta: list[dict[str, Any]] = []
    rows: list[dict[str, Any]] = []
    for rec in sorted(manifest.values(), key=lambda r: r["slug"]):
        row: dict[str, Any] = {
            "minute_id": rec["slug"],
            "url": rec["url"],
            "kind": rec.get("kind", "html"),
            "source": rec.get("source", "scrape"),
            "snapshot_timestamp": rec.get("snapshot_timestamp"),
            "snapshot_date": _snapshot_date(rec),
            "wayback_url": rec.get("wayback_url"),
            "provenance_risk": bool(rec.get("provenance_risk", False)),
            "title": None,
            "meeting_date": None,
            "meeting_date_basis": None,
            "publication_date": None,
            "publication_is_republication": False,
            "n_paragraphs": 0,
            "n_chars": 0,
            "n_section_headers": 0,
            "section_headers": None,
            "has_attendance": False,
            "attendees": None,
            "n_attendees": 0,
            "duplicate_of": None,
            "parse_error": None,
        }
        meta.append(row)
        if row["kind"] != "html":
            row["parse_error"] = "pdf_not_supported"
            continue
        try:
            html = _resolve_path(cfg, rec).read_text(encoding="utf-8")
            minute = parse_minute_html(html, rec["url"])
        except (OSError, ParseError) as exc:
            row["parse_error"] = str(exc)
            continue
        pub, meet = minute.publication_date, minute.meeting_date
        row.update(
            title=minute.title,
            meeting_date=meet,
            meeting_date_basis=minute.meeting_date_basis,
            publication_date=pub,
            publication_is_republication=bool(
                pub and meet and (pub - meet).days > REPUBLICATION_DAYS
            ),
            n_paragraphs=len(minute.paragraphs),
            n_chars=sum(len(p) for p in minute.paragraphs),
            n_section_headers=len(minute.section_headers),
            section_headers=" | ".join(minute.section_headers) or None,
            has_attendance=minute.attendees is not None,
            attendees="; ".join(minute.attendees) if minute.attendees else None,
            n_attendees=len(minute.attendees or []),
        )
        for i, (text, section, kind) in enumerate(
            zip(minute.paragraphs, minute.paragraph_sections, minute.paragraph_kinds, strict=True)
        ):
            rows.append(
                {
                    "minute_id": row["minute_id"],  # same key as minutes_meta (manifest slug)
                    "meeting_date": meet,
                    "paragraph_idx": i,
                    "section": section,
                    "kind": kind,
                    "text": text,
                    "n_chars": len(text),
                }
            )
    mark_duplicates(meta)
    dropped = {r["minute_id"] for r in meta if r["duplicate_of"]}
    rows = [r for r in rows if r["minute_id"] not in dropped]
    annotate_regimes(meta, rows, cfg)

    out = cfg.path("interim")
    out.mkdir(parents=True, exist_ok=True)
    minutes_path = out / "minutes.parquet"
    meta_path = out / "minutes_meta.parquet"
    columns = [
        "minute_id",
        "meeting_date",
        "paragraph_idx",
        "section",
        "kind",
        "block",
        "in_core",
        "text",
        "n_chars",
    ]
    pd.DataFrame(rows, columns=columns).to_parquet(minutes_path, index=False)
    meta_df = pd.DataFrame(meta).sort_values(["meeting_date", "minute_id"], na_position="last")
    meta_df.to_parquet(meta_path, index=False)
    return minutes_path, meta_path
