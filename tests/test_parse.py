"""Phase 2 parser, tested on trimmed real captures of each era (tests/fixtures/README.md)."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from banrep_minutas import parse
from banrep_minutas.config import load_config

FIXTURES = Path(__file__).parent / "fixtures"
SITE = "https://www.banrep.gov.co/es"
URL_2013 = f"{SITE}/noticias/junta-directiva/minutas-marzo-2013"
URL_2015 = f"{SITE}/minutas-10-2015"
URL_2019 = f"{SITE}/minutas-reunion-junta-directiva-del-banco-republica-julio-26-2019"
URL_2021 = f"{SITE}/minutas-reunion-junta-directiva-del-banco-republica-del-30-julio-2021"
URL_2024 = f"{SITE}/noticias/minutas-banrep-julio-2024"
URL_2025 = f"{SITE}/noticias/minutas-banrep-abril-2025"


def parsed(fixture_text, name: str, url: str):
    return parse.parse_minute_html(fixture_text(name), url)


# --------------------------------------------------------------------------
# One fixture per era
# --------------------------------------------------------------------------


def test_2013_migrated_page(fixture_text):
    m = parsed(fixture_text, "minute_2013.html", URL_2013)
    assert m.minute_id == "minutas-marzo-2013"
    assert m.meeting_date == date(2013, 3, 22)
    assert m.meeting_date_basis == "text"
    assert m.section_headers[0] == "1. ANTECEDENTES"
    assert "a. Desarrollos recientes de la inflación" in m.section_headers
    assert m.section_headers[-1] == "3. DECISIÓN DE POLÍTICA"
    assert m.attendees == [
        "Mauricio Cárdenas Santamaría",
        "José Darío Uribe Escobar",
        "Carlos Gustavo Cano Sanz",
        "Ana Fernanda Maiguashca Olano",
        "Adolfo Enrique Meisel Roca",
        "César Vallejo Mejía",
        "Juan Pablo Zárate Perdomo",
    ]
    assert m.paragraph_kinds[0] == "attendance"
    assert len(m.paragraphs) == 47
    # Sidebar blocks with the same body-field class are not the minute.
    assert not any("Tasa actual" in p for p in m.paragraphs)


def test_2015_single_paragraph_split_at_double_br(fixture_text):
    m = parsed(fixture_text, "minute_2015.html", URL_2015)
    assert m.meeting_date == date(2015, 10, 30)
    assert m.section_headers == [
        "1. CONTEXTO MACROECONÓMICO",
        "2. DISCUSIÓN Y OPCIONES DE POLÍTICA",
        "3. DECISIÓN DE POLÍTICA",
    ]
    assert len(m.paragraphs) == 24
    assert len(m.attendees or []) == 7
    assert m.paragraph_sections[-1] == "3. DECISIÓN DE POLÍTICA"
    assert all(len(p) < 2000 for p in m.paragraphs)
    # The links to the annex PDFs keep their text inside the sentence.
    assert "anexo estadístico." in m.paragraphs[2]


def test_2019_ignores_sidebar_with_board_members(fixture_text):
    m = parsed(fixture_text, "minute_2019.html", URL_2019)
    assert m.meeting_date == date(2019, 7, 26)
    assert m.publication_date == date(2019, 8, 2)  # <span content=...>, no <time>
    assert m.section_headers == ["1. DISCUSIÓN Y OPCIONES DE POLÍTICA", "2. DECISIÓN DE POLÍTICA"]
    assert "Carolina Soto Losada" in (m.attendees or [])
    assert len(m.attendees or []) == 7
    assert not any("Codirectora" in p for p in m.paragraphs)
    assert not any("Quiénes somos" in p for p in m.paragraphs)


def test_2021_without_attendance(fixture_text):
    m = parsed(fixture_text, "minute_2021.html", URL_2021)
    assert m.meeting_date == date(2021, 7, 30)
    assert m.meeting_date_basis == "title"
    assert m.publication_date == date(2021, 8, 3)
    assert m.attendees is None
    assert m.paragraphs[0].startswith("En su sesión de julio 30")


def test_2024_lead_and_estimated_meeting_date(fixture_text):
    m = parsed(fixture_text, "minute_page.html", URL_2024)
    assert m.publication_date == date(2024, 8, 5)
    assert m.paragraph_kinds[0] == "lead"
    assert m.paragraphs[0].startswith("Cinco directores votaron")
    # Monday 5 Aug minus 2 business days is 1 Aug: outside July, so the last weekday of July.
    assert m.meeting_date == date(2024, 7, 31)
    assert m.meeting_date_basis == "estimated_from_publication"
    assert m.attendees is None


def test_2025_publication_date_as_plain_text(fixture_text):
    m = parsed(fixture_text, "minute_2025.html", URL_2025)
    assert m.publication_date == date(2025, 5, 6)  # "Martes, 06 mayo 2025"
    assert m.meeting_date == date(2025, 4, 30)
    assert (
        m.paragraphs[0]
        == "Para esta decisión la Junta Directiva tuvo en cuenta los siguientes elementos:"
    )


def test_page_without_body_raises(fixture_text):
    with pytest.raises(parse.ParseError):
        parse.parse_minute_html(fixture_text("wayback_radware_no_body.html"), URL_2024)


# --------------------------------------------------------------------------
# Unit rules
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("slug", "full", "month"),
    [
        ("minutas-banrep-30-03-2023", date(2023, 3, 30), None),
        ("minutas-reunion-junta-directiva-banco-republica-29-julio-2022", date(2022, 7, 29), None),
        (
            "minutas-reunion-junta-directiva-del-banco-republica-abril-30-2020",
            date(2020, 4, 30),
            None,
        ),
        ("minutas-banrep-septiembre-2025", None, (2025, 9)),
        ("minutas-03-2016", None, (2016, 3)),
        ("minutas-august-2013", None, (2013, 8)),
    ],
)
def test_slug_date(slug, full, month):
    assert parse.slug_date(slug) == (full, month)


def test_session_phrase_takes_year_from_slug_or_publication():
    texts = ["En su sesión del 17 de diciembre, la Junta Directiva revisó la información."]
    found, basis = parse.meeting_date("Minutas", texts, "minutas-x", date(2022, 1, 4))
    assert (found, basis) == (date(2021, 12, 17), "text_without_year")


def test_estimate_stays_in_slug_month():
    # Thursday 3 Apr 2025 minus 2 business days = 1 Apr: back to the last weekday of March.
    assert parse.estimate_meeting_date(date(2025, 4, 3), (2025, 3)) == date(2025, 3, 31)
    assert parse.estimate_meeting_date(None, (2026, 1)) == date(2026, 1, 30)


def test_parse_attendees_roles_and_variants():
    text = (
        "El 28 de octubre de 2016 se llevó a cabo la reunión con la presencia del Ministro de "
        "Hacienda y Crédito Público, Mauricio Cárdenas Santamaría, el Gerente General (e), "
        "Hernando Vargas y los Directores, Carlos Gustavo Cano Sanz y Adolfo Meisel Roca. A "
        "continuación se presenta una síntesis."
    )
    assert parse.parse_attendees(text) == [
        "Mauricio Cárdenas Santamaría",
        "Hernando Vargas",
        "Carlos Gustavo Cano Sanz",
        "Adolfo Meisel Roca",
    ]
    assert parse.parse_attendees("La Junta decidió mantener la tasa.") is None


def test_notes_and_signature_are_not_body():
    html = (
        '<div class="node"><div class="field-name-body"><p>Primer párrafo de la minuta, '
        "con texto suficiente.</p><p>Bogotá D.C., agosto 3 de 2018</p>"
        "<p>Publicado: 13:43 por problemas tecnológicos.</p>"
        '<p><a href="/a.pdf">Anexo estadístico</a></p></div></div>'
    )
    m = parse.parse_minute_html(html, f"{SITE}/minutas-07-2018")
    assert m.paragraphs == [
        "Primer párrafo de la minuta, con texto suficiente.",
        "Publicado: 13:43 por problemas tecnológicos.",
    ]
    assert m.paragraph_kinds == ["body", "note"]


# --------------------------------------------------------------------------
# parse_all
# --------------------------------------------------------------------------


@pytest.fixture
def cfg(tmp_path):
    base = load_config()
    raw = {**base.raw, "paths": {**base.raw["paths"], "raw": "raw", "interim": "interim"}}
    return replace(base, raw=raw, root=tmp_path)


def test_parse_all_writes_tables_and_drops_duplicate(cfg):
    raw = cfg.path("raw")
    (raw / "html").mkdir(parents=True)
    page = (FIXTURES / "minute_2015.html").read_bytes()
    records = []
    for slug, ts in (
        ("minutas-10-2015", "20180708000000"),
        ("minutas-octubre-2015", "20240817000000"),
    ):
        path = raw / "html" / f"{slug}.html"
        path.write_bytes(page)
        records.append(
            {
                "url": f"{SITE}/{slug}",
                "slug": slug,
                "kind": "html",
                "path": str(path),
                "source": "wayback",
                "snapshot_timestamp": ts,
                "provenance_risk": True,
            }
        )
    records.append({"url": f"{SITE}/x.pdf", "slug": "x", "kind": "pdf", "path": "missing"})
    (raw / "manifest.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in records), encoding="utf-8"
    )

    minutes_path, meta_path = parse.parse_all(cfg)

    meta = pd.read_parquet(meta_path).set_index("minute_id")
    assert meta.loc["minutas-octubre-2015", "duplicate_of"] == "minutas-10-2015"
    assert pd.isna(meta.loc["minutas-10-2015", "duplicate_of"])
    assert meta.loc["x", "parse_error"] == "pdf_not_supported"
    assert bool(meta.loc["minutas-10-2015", "provenance_risk"])
    assert meta.loc["minutas-10-2015", "n_attendees"] == 7
    paragraphs = pd.read_parquet(minutes_path)
    assert set(paragraphs["minute_id"]) == {"minutas-10-2015"}
    assert list(paragraphs["paragraph_idx"]) == list(range(24))
    assert {"section", "kind", "text"} <= set(paragraphs.columns)


def test_parse_all_adds_treatment_format_regime_and_core(cfg):
    """One fixture per format; treatment by attendance (2015, 2019) or by dates (2021, 2025)."""
    raw = cfg.path("raw")
    (raw / "html").mkdir(parents=True)
    cases = {
        "minutas-10-2015": ("minute_2015.html", URL_2015),
        "minutas-2019": ("minute_2019.html", URL_2019),
        "minutas-2021": ("minute_2021.html", URL_2021),
        "minutas-banrep-julio-2025": ("minute_2025_07.html", f"{SITE}/noticias/x-julio-2025"),
    }
    records = []
    for slug, (name, url) in cases.items():
        path = raw / "html" / f"{slug}.html"
        path.write_bytes((FIXTURES / name).read_bytes())
        records.append({"url": url, "slug": slug, "kind": "html", "path": str(path)})
    (raw / "manifest.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in records), encoding="utf-8"
    )

    minutes_path, meta_path = parse.parse_all(cfg)
    meta = pd.read_parquet(meta_path).set_index("minute_id")

    expected = {
        # slug: (regime, treatment_basis, format_regime)
        "minutas-10-2015": ("pre", "attendance", "standard_2014"),
        "minutas-2019": ("focal", "attendance", "short_2019"),
        "minutas-2021": ("focal", "dates", "elements_2021"),
        "minutas-banrep-julio-2025": ("post", "dates", "elements_2021"),
    }
    for slug, (regime, basis, fmt) in expected.items():
        row = meta.loc[slug]
        assert (row["regime"], row["treatment_basis"], row["format_regime"]) == (regime, basis, fmt)
        assert bool(row["format_regime_agrees"]), slug
        assert row["n_core_words"] > 0, slug
    assert bool(meta.loc["minutas-2019", "attendance_agrees_with_dates"])
    assert pd.isna(meta.loc["minutas-2021", "attendance_agrees_with_dates"])
    assert meta.loc["minutas-2019", "n_context_words"] < 100  # no macroeconomic context
    assert meta.loc["minutas-10-2015", "n_context_words"] > 500

    paragraphs = pd.read_parquet(minutes_path)
    assert set(paragraphs["block"]) <= {"core", "context", "lead", "note", "attendance"}
    assert (paragraphs["in_core"] == (paragraphs["block"] == "core")).all()
    july = paragraphs[paragraphs["minute_id"] == "minutas-banrep-julio-2025"]
    assert list(july["block"])[:3] == ["lead", "context", "context"]
