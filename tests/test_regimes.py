from datetime import date

import pytest

from banrep_minutas import regimes
from banrep_minutas.config import BoardEvent, load_config

SOTO = [
    BoardEvent("Carolina Soto", "entry", date(2018, 7, 26)),
    BoardEvent("Carolina Soto", "exit", date(2021, 8, 27)),
]
SPELLS = regimes.focal_spells(SOTO)
BOARD_2019 = [
    "Alberto Carrasquilla Barrera",
    "Juan José Echavarría Soto",
    "Carolina Soto Losada",
    "Gerardo Hernández Correa",
]


# --------------------------------------------------------------------------
# Treatment (D4 by dates where there is no attendance)
# --------------------------------------------------------------------------


def test_name_match_is_by_full_name_not_by_surname():
    assert regimes.name_matches("Carolina Soto Losada", "Carolina Soto")
    assert regimes.name_matches("CAROLINA SOTO", "Carolina Soto")
    assert not regimes.name_matches("Juan José Echavarría Soto", "Carolina Soto")
    assert regimes.name_matches("Juan José Echavarria Soto", "Juan José Echavarría")


def test_spells_pair_entries_and_exits():
    assert SPELLS == [regimes.Spell(date(2018, 7, 26), date(2021, 8, 27))]
    with pytest.raises(ValueError):
        regimes.focal_spells([SOTO[1]])


def test_attendance_is_the_basis_when_the_list_exists():
    t = regimes.treatment_for(date(2019, 7, 26), BOARD_2019, "Carolina Soto", SPELLS)
    assert t.treatment_basis == "attendance"
    assert t.focal_present and t.regime == "focal"
    assert t.attendance_agrees_with_dates is True
    # Only Echavarría Soto listed: she is absent, although "Soto" appears.
    t = regimes.treatment_for(
        date(2019, 7, 26), ["Juan José Echavarría Soto"], "Carolina Soto", SPELLS
    )
    assert not t.focal_present and t.regime == "focal_absent"
    assert t.attendance_agrees_with_dates is False


@pytest.mark.parametrize(
    ("meeting", "regime", "present"),
    [
        (date(2018, 6, 29), "pre", False),
        (date(2018, 7, 27), "focal", True),
        (date(2020, 8, 31), "focal", True),
        (date(2021, 7, 30), "focal", True),
        (date(2021, 9, 30), "post", False),
    ],
)
def test_dates_are_the_basis_without_attendance(meeting, regime, present):
    t = regimes.treatment_for(meeting, None, "Carolina Soto", SPELLS)
    assert t.treatment_basis == "dates"
    assert t.present_by_attendance is None and t.attendance_agrees_with_dates is None
    assert (t.regime, t.focal_present) == (regime, present)


def test_transition_marks_first_meeting_after_each_break():
    meetings = [date(2018, 6, 29), date(2018, 7, 27), date(2018, 9, 28), date(2021, 7, 30),
                date(2021, 9, 30), date(2021, 10, 29)]  # fmt: skip
    assert regimes.transition_flags(meetings, SPELLS, 1) == [
        False, True, False, False, True, False
    ]  # fmt: skip
    assert regimes.transition_flags(meetings, SPELLS, 0) == [False] * 6


# --------------------------------------------------------------------------
# Comparable core
# --------------------------------------------------------------------------

STANDARD = [
    (None, "attendance", "El 27 de julio de 2018 se llevó a cabo ..."),
    (None, "body", "A continuación se presenta una síntesis de la visión del equipo técnico."),
    ("1. CONTEXTO MACROECONÓMICO", "body", "La inflación anual se redujo."),
    ("2. DISCUSIÓN Y OPCIONES DE POLÍTICA", "body", "Los miembros de la Junta coinciden."),
    ("3. DECISIÓN DE POLÍTICA", "body", "La Junta Directiva por unanimidad decidió ..."),
]


def test_core_by_headers():
    assert regimes.paragraph_blocks(STANDARD) == [
        "attendance", "context", "context", "core", "core"
    ]  # fmt: skip


def test_core_with_discussion_header_glued_to_the_paragraph():
    paras = [
        ("1. CONTEXTO MACROECONÓMICO", "body", "El PIB creció 2%."),
        ("1. CONTEXTO MACROECONÓMICO", "body", "2. DISCUSIÓN Y OPCIONES DE POLÍTICA Los miembros"),
        ("1. CONTEXTO MACROECONÓMICO", "body", "La mayoría de los Directores votó por ..."),
        ("3. DECISIÓN DE POLÍTICA", "body", "La Junta Directiva por mayoría decidió ..."),
    ]
    assert regimes.paragraph_blocks(paras) == ["context", "core", "core", "core"]


def test_core_without_headers_vote_summary_then_elements_then_deliberation():
    paras = [
        (None, "lead", "La Junta decidió de forma unánime incrementar ..."),
        (None, "body", "Cinco directores votaron a favor de esta decisión."),
        (
            None,
            "body",
            "En su discusión de política, la Junta Directiva tuvo en cuenta los "
            "siguientes elementos:",
        ),  # fmt: skip
        (None, "body", "Entre agosto y septiembre la inflación anual subió de 10,8% a 11,4%."),
        (None, "body", "El equipo técnico estima un crecimiento de 0,4%."),
        (None, "body", "Todos los miembros de la Junta Directiva consideran que ..."),
        (None, "body", "Las tasas de interés seguirán altas por un tiempo."),
    ]
    assert regimes.paragraph_blocks(paras) == [
        "lead", "core", "context", "context", "context", "core", "core"
    ]  # fmt: skip


def test_unknown_header_such_as_a_headline_falls_back_to_content():
    headline = "La Junta Directiva del Banco de la República decidió por unanimidad incrementar"
    paras = [
        (headline, "body", "La Junta Directiva tuvo en cuenta los siguientes elementos:"),
        (headline, "body", "La inflación anual se ubicó en 13,3%."),
        (headline, "body", "Los directores coincidieron en que ..."),
    ]
    assert regimes.header_class(headline) is None
    assert regimes.paragraph_blocks(paras) == ["context", "context", "core"]


def test_header_classes():
    assert regimes.header_class("2. DISCUSIÓN Y OPCIONES") == "core"
    assert regimes.header_class("DECISIÓN DE POLÍTICA") == "core"
    assert regimes.header_class("1. CONTEXTO MACROECONOMICO") == "context"
    assert regimes.header_class("b. Crecimiento") == "context"
    situacion = "1. SITUACIÓN INFLACIONARIA Y DE CRECIMIENTO ECONÓMICO"
    assert regimes.header_class(situacion) == "context"
    assert regimes.header_class(float("nan")) is None  # type: ignore[arg-type]


# --------------------------------------------------------------------------
# Format regime
# --------------------------------------------------------------------------


def test_format_from_text():
    long_headers = ["1. ANTECEDENTES", "a. Desarrollos recientes de la inflación", "2. DISCUSIÓN"]
    assert regimes.format_from_text(long_headers, 2500) == "long"
    standard = ["1. CONTEXTO MACROECONÓMICO", "2. DISCUSIÓN Y OPCIONES DE POLÍTICA"]
    assert regimes.format_from_text(standard, 900) == "standard"
    assert regimes.format_from_text(["1. DISCUSIÓN Y OPCIONES DE POLÍTICA"], 15) == "short"
    assert regimes.format_from_text([], 400) == "elements"


def test_format_regimes_in_config_match_the_documented_boundaries():
    formats = regimes.format_regimes_from_config(load_config().raw)
    assert [(f.name, f.start) for f in formats] == [
        ("long_2012", date(2007, 1, 1)),
        ("standard_2014", date(2014, 5, 30)),
        ("short_2019", date(2019, 6, 21)),
        ("mixed_2020", date(2020, 8, 31)),
        ("elements_2021", date(2021, 4, 30)),
    ]
    pick = regimes.format_regime_for
    assert pick(date(2014, 4, 25), formats).name == "long_2012"
    assert pick(date(2019, 4, 26), formats).name == "standard_2014"
    assert pick(date(2019, 6, 21), formats).name == "short_2019"
    assert pick(date(2021, 3, 26), formats).name == "mixed_2020"
    assert pick(date(2026, 9, 30), formats).name == "elements_2021"


def test_format_regimes_validation():
    bad = {"format_regimes": [{"name": "x", "start": date(2020, 1, 1), "text_formats": ["odd"]}]}
    with pytest.raises(ValueError):
        regimes.format_regimes_from_config(bad)
