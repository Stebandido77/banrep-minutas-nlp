"""Data containers shared across pipeline stages."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from urllib.parse import urlsplit


@dataclass(frozen=True)
class MinuteRef:
    """One entry of the listing page."""

    title: str
    url: str
    listed_date: date | None = None

    @property
    def slug(self) -> str:
        """Last path segment of the URL, without extension (stable file name)."""
        path = urlsplit(self.url).path.rstrip("/")
        name = path.rsplit("/", 1)[-1]
        return name.rsplit(".", 1)[0] if "." in name else name

    @property
    def is_pdf(self) -> bool:
        return urlsplit(self.url).path.lower().endswith(".pdf")


@dataclass
class Minute:
    """A parsed minute."""

    minute_id: str  # stable slug, e.g. "minutas-banrep-julio-2019"
    url: str
    meeting_date: date | None
    publication_date: date | None
    title: str
    paragraphs: list[str] = field(default_factory=list)
    section_headers: list[str] = field(default_factory=list)
    attendees: list[str] | None = None  # None when the minute does not list them
    # Which rule produced meeting_date: text, title, text_without_year, slug,
    # estimated_from_publication or estimated_month_end (docs/decisiones.md D18).
    meeting_date_basis: str | None = None
    # Parallel to `paragraphs`: last section header seen, and lead|attendance|body.
    paragraph_sections: list[str | None] = field(default_factory=list)
    paragraph_kinds: list[str] = field(default_factory=list)
