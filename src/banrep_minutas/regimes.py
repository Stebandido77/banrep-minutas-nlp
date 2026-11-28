"""Phase 2 labels: treatment per meeting, format regime and the comparable core.

Pure functions (no I/O); `parse.parse_all` applies them and writes the columns.

- Treatment (D4, D20): the focal member's presence comes from the attendance list
  when the minute has one, else from the entry/exit dates in config. The basis used
  is stored in `treatment_basis` ("attendance" or "dates").
- Format regime (D21): date boundaries from config, checked against what the text
  shows (`format_regime_text`), so a disagreement is visible.
- Comparable core (D21): the policy discussion and decision, the only block present
  in every format. Headers decide when there are headers; in minutes without them
  the core starts at the first paragraph about the board's deliberation.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any

from banrep_minutas.config import BoardEvent

# --------------------------------------------------------------------------
# Names
# --------------------------------------------------------------------------


def _fold(text: str) -> str:
    """Lowercase, no accents, single spaces."""
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return " ".join(re.findall(r"[a-z]+", text.lower()))


def name_matches(attendee: str, member: str) -> bool:
    """True if every word of `member` appears in `attendee`, contiguous and in order.

    "Carolina Soto Losada" matches "Carolina Soto"; "Juan José Echavarría Soto" does
    not, although it contains "Soto" (D18).
    """
    a, m = _fold(attendee).split(), _fold(member).split()
    if not m:
        return False
    return any(a[i : i + len(m)] == m for i in range(len(a) - len(m) + 1))


# --------------------------------------------------------------------------
# Treatment
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Spell:
    start: date
    end: date | None  # exit date; None if still in office

    def contains(self, d: date) -> bool:
        return self.start <= d and (self.end is None or d < self.end)


def focal_spells(events: Sequence[BoardEvent]) -> list[Spell]:
    """Pair entry and exit events of one member, in date order."""
    spells: list[Spell] = []
    start: date | None = None
    for e in sorted(events, key=lambda e: e.date):
        if e.kind == "entry":
            if start is not None:
                raise ValueError(f"Two entries in a row for {e.member} ({start}, {e.date})")
            start = e.date
        else:
            if start is None:
                raise ValueError(f"Exit without entry for {e.member} on {e.date}")
            spells.append(Spell(start, e.date))
            start = None
    if start is not None:
        spells.append(Spell(start, None))
    return spells


@dataclass(frozen=True)
class Treatment:
    in_office_by_dates: bool
    present_by_attendance: bool | None  # None when the minute has no attendance list
    focal_present: bool
    treatment_basis: str  # "attendance" or "dates"
    regime: str  # pre | focal | focal_absent | between | post
    attendance_agrees_with_dates: bool | None


def treatment_for(
    meeting: date, attendees: Sequence[str] | None, member: str, spells: Sequence[Spell]
) -> Treatment:
    in_office = any(s.contains(meeting) for s in spells)
    by_attendance = (
        any(name_matches(a, member) for a in attendees) if attendees is not None else None
    )
    present = by_attendance if by_attendance is not None else in_office
    if present:
        regime = "focal"
    elif in_office:
        regime = "focal_absent"  # listed attendance without the member while in office
    elif not spells or meeting < spells[0].start:
        regime = "pre"
    elif spells[-1].end is not None and meeting >= spells[-1].end:
        regime = "post"
    else:
        regime = "between"
    return Treatment(
        in_office_by_dates=in_office,
        present_by_attendance=by_attendance,
        focal_present=present,
        treatment_basis="attendance" if by_attendance is not None else "dates",
        regime=regime,
        attendance_agrees_with_dates=None if by_attendance is None else by_attendance == in_office,
    )


def transition_flags(meetings: Sequence[date], spells: Sequence[Spell], k: int) -> list[bool]:
    """The first `k` meetings on or after each entry or exit date are transition meetings."""
    breaks = [s.start for s in spells] + [s.end for s in spells if s.end is not None]
    order = sorted(range(len(meetings)), key=lambda i: meetings[i])
    flagged = [False] * len(meetings)
    for b in breaks:
        after = [i for i in order if meetings[i] >= b][:k]
        for i in after:
            flagged[i] = True
    return flagged


# --------------------------------------------------------------------------
# Comparable core
# --------------------------------------------------------------------------

# All patterns run on folded text (lowercase, no accents, letters only).
CORE_HEADER_RE = re.compile(r"\b(?:discusion|decision)\b")
CONTEXT_HEADER_RE = re.compile(
    r"^(?:[a-d] )|contexto|antecedentes|situacion inflacionaria|desarrollos recientes"
)
# A header glued to the start of a paragraph: "2. DISCUSIÓN Y OPCIONES DE POLÍTICA Los ..."
INLINE_CORE_HEADER_RE = re.compile(r"^(?:discusion y opciones|decision) de politica")
# Opening of the context in minutes without headers.
CONTEXT_INTRO_RE = re.compile(
    r"tuvo en cuenta los siguientes elementos|elementos que tuvo en cuenta"
    r"|aspectos que se resumen|reviso la ultima informacion|llevo a cabo una revision"
    r"|sintesis de la vision del equipo tecnico"
)
# Board deliberation: members, votes, majorities.
DELIBERATION_RE = re.compile(
    r"\b(?:directores?|codirectores?|miembros de la junta|votaron|voto a favor"
    r"|por unanimidad|por mayoria|unanime|la decision adoptada|la junta directiva"
    r" (?:coincidi|consider|decidi|fue unanime|por unanimidad|por mayoria|de forma unanime))"
)


def header_class(section: str | None) -> str | None:
    """'core', 'context' or None (no header, or one that is neither, e.g. a headline)."""
    if not isinstance(section, str) or not section:  # NaN from pandas means no header
        return None
    folded = _fold(section)
    if CORE_HEADER_RE.search(folded):
        return "core"
    if CONTEXT_HEADER_RE.search(folded):
        return "context"
    return None


def is_deliberation(text: str) -> bool:
    return DELIBERATION_RE.search(_fold(text)) is not None


def paragraph_blocks(paragraphs: Sequence[tuple[str | None, str, str]]) -> list[str]:
    """Block of each paragraph of one minute: core, context, lead, note or attendance.

    `paragraphs` holds (section, kind, text) in reading order; non-body kinds keep
    their kind. Body paragraphs:

    1. Under a discussion or decision header: core. Under a context header: context.
       A paragraph that starts with a glued discussion header opens the core.
    2. With no header, or an unknown one: a content rule. Context until the first
       deliberation paragraph, then core. A context opening ("tuvo en cuenta los
       siguientes elementos") goes back to context: since 2021 a vote summary can
       come first, then the elements, then the deliberation.
    """
    blocks: list[str] = []
    mode = "content_context"
    last: object = object()
    for section, kind, text in paragraphs:
        if kind != "body":
            blocks.append(kind)
            continue
        sec = section if isinstance(section, str) and section else None
        if sec != last:
            last = sec
            cls = header_class(sec)
            if cls is not None:
                mode = cls
            elif mode not in ("content_context", "content_core"):
                mode = "content_context"
        folded = _fold(text)
        if INLINE_CORE_HEADER_RE.match(folded):
            mode = "core"
        elif mode.startswith("content_"):
            if CONTEXT_INTRO_RE.search(folded):
                mode = "content_context"
            elif mode == "content_context" and DELIBERATION_RE.search(folded):
                mode = "content_core"
        blocks.append("core" if mode in ("core", "content_core") else "context")
    return blocks


# --------------------------------------------------------------------------
# Format regime
# --------------------------------------------------------------------------

SUBSECTION_RE = re.compile(r"^[a-d]\.\s")
MIN_CONTEXT_WORDS = 100


TEXT_FORMATS = {"long", "standard", "short", "elements"}


@dataclass(frozen=True)
class FormatRegime:
    name: str
    start: date  # date of the first meeting with this format
    text_formats: tuple[str, ...]  # what `format_from_text` may return inside it


def format_regimes_from_config(raw: dict[str, Any]) -> list[FormatRegime]:
    items = [
        FormatRegime(str(i["name"]), i["start"], tuple(i["text_formats"]))
        for i in raw.get("format_regimes", [])
    ]
    for r in items:
        if not isinstance(r.start, date):
            raise ValueError("format_regimes[].start must be YYYY-MM-DD")
        if not r.text_formats or set(r.text_formats) - TEXT_FORMATS:
            raise ValueError(f"format_regimes[{r.name}].text_formats must be in {TEXT_FORMATS}")
    return sorted(items, key=lambda r: r.start)


def format_regime_for(meeting: date, regimes: Sequence[FormatRegime]) -> FormatRegime | None:
    """Regime whose start is the latest one on or before the meeting."""
    found = None
    for r in regimes:
        if r.start <= meeting:
            found = r
    return found


def format_from_text(section_headers: Sequence[str], context_words: int) -> str:
    """What the text shows, independent of dates.

    long: background with subsections a.-d. (2012-2014); standard: a "contexto
    macroeconómico" header; short: (almost) no context before the discussion;
    elements: no headers, context given as a list of elements before the discussion.
    """
    folded = [_fold(h) for h in section_headers]
    if any(SUBSECTION_RE.match(h.strip().lower()) for h in section_headers):
        return "long"
    if any("contexto macroeconomico" in h for h in folded):
        return "standard"
    if context_words < MIN_CONTEXT_WORDS:
        return "short"
    return "elements"
