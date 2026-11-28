import math
from dataclasses import replace
from datetime import date

import pandas as pd
import pytest

from banrep_minutas import batch2, controls, external
from banrep_minutas.config import BoardEvent, load_config


def dane_rows(monthly_by_year, ytd):
    """Rows shaped like the first sheet of DANE's 'anex-IPC-Variacion' workbook."""
    names = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto",
             "Septiembre", "Octubre", "Noviembre", "Diciembre"]  # fmt: skip
    years = sorted(monthly_by_year)
    rows = [(None,), ("Colombia, Indice de Precios al Consumidor (IPC)",), ("Mes", *years)]
    for i, n in enumerate(names):
        rows.append((n, *[monthly_by_year[y][i] for y in years]))
    rows.append(("En año corrido", *[ytd[y] for y in years]))
    rows.append(("Fuente: DANE.",))
    return rows


def test_parse_dane_table_and_rebuild_annual_inflation():
    data = {2019: [0.5] * 12, 2020: [1.0] * 11 + [None]}
    ytd = {2019: 100 * (1.005**12 - 1), 2020: 11.0}
    annex = external.parse_dane_monthly_table(dane_rows(data, ytd))
    assert annex.monthly[(2019, 3)] == 0.5 and (2020, 12) not in annex.monthly
    annual = external.annual_inflation(annex.monthly)
    assert annual[(2019, 12)] == pytest.approx(100 * (1.005**12 - 1))
    assert annual[(2020, 6)] == pytest.approx(100 * (1.01**6 * 1.005**6 - 1))
    assert (2019, 11) not in annual  # needs 12 months
    assert external.check_against_year_to_date(annex) == []
    bad = external.DaneAnnex(annex.monthly, {2019: 7.0})
    assert external.check_against_year_to_date(bad) == ["2019: rebuilt 6.17 vs DANE 7.00"]


def test_previous_month():
    assert external.previous_month(date(2021, 1, 29)) == (2020, 12)
    assert external.previous_month(date(2021, 8, 31)) == (2021, 7)


def test_policy_rate_file_and_rate_before(tmp_path):
    path = tmp_path / "tpm.csv"
    path.write_text("fecha,tasa\n2020-01-01,4,25\n2020-03-24,3.75\n", encoding="utf-8")
    with pytest.raises(ValueError):
        external.read_policy_rate(path)  # "4,25" splits into an extra column
    path.write_text('fecha,tasa\n2020-01-01,"4,25"\n2020-03-24,3.75\n', encoding="utf-8")
    series = external.read_policy_rate(path)
    assert series == [(date(2020, 1, 1), 4.25), (date(2020, 3, 24), 3.75)]
    path.write_text("fecha;tasa\n2020-01-01;4,25\n2020-03-24;3,75\n", encoding="utf-8")
    assert external.read_policy_rate(path) == series
    assert external.rate_before(series, date(2020, 3, 24)) == 4.25  # before the decision
    assert external.rate_before(series, date(2020, 3, 25)) == 3.75
    assert external.rate_before(series, date(2019, 12, 1)) is None


def test_minister_at():
    evs = [
        BoardEvent("A", "entry", date(2018, 8, 7), role="minhacienda"),
        BoardEvent("A", "exit", date(2021, 5, 3), role="minhacienda"),
        BoardEvent("B", "entry", date(2021, 5, 3), role="minhacienda"),
        BoardEvent("C", "entry", date(2019, 1, 1), role="codirector"),
    ]
    assert external.minister_at(date(2018, 1, 1), evs) is None
    assert external.minister_at(date(2020, 1, 1), evs) == "A"
    assert external.minister_at(date(2021, 5, 3), evs) == "B"


def test_control_columns_skip_missing_files_and_build_the_rest(tmp_path):
    base = load_config()
    cfg = replace(
        base,
        raw={
            **base.raw,
            "external": {"dane_ipc_annex": "missing.xlsx", "policy_rate_csv": "missing.csv"},
            "controls": {"pandemic": {"start": date(2020, 3, 17), "end": date(2022, 6, 30)}},
        },
        root=tmp_path,
    )
    minutes = pd.DataFrame(
        {"minute_id": ["a", "b", "c"],
         "meeting_date": [date(2019, 1, 31), date(2020, 4, 30), date(2023, 1, 27)]}
    )  # fmt: skip
    out, sets, notes = controls.control_columns(minutes, cfg)
    assert out["pandemic"].tolist() == [0.0, 1.0, 0.0]
    assert "pandemia (calendario, fin 2022-06-30)" in sets
    assert "ministro de Hacienda (efectos fijos)" in sets
    assert not any(k.startswith("inflación") for k in sets)
    assert any("inflación: no está" in n for n in notes)
    assert any("tasa de política: no está" in n for n in notes)
    assert sets["todos los controles"][0] == "pandemic"
    assert len(sets["todos los controles"]) == len(set(sets["todos los controles"]))


def test_support_label_rule():
    assert batch2.support_label(3.2, 0.0, 5.0) == "respalda"
    assert batch2.support_label(11.2, 0.0, 5.0) == "en parte"
    assert batch2.support_label(32.2, 16.2, 5.0) == "no"
    assert batch2.support_label(math.nan, 1.0, 5.0) == "en parte"


def test_robustness_roles():
    assert batch2.robustness_role("base", "mtld_core_clean", "base") == "principal"
    assert batch2.robustness_role("base", "mtld_core_clean", "standard_2014_nivel") == "robustez"
    assert batch2.robustness_role("minuta completa", "mtld_full_clean", "base") == "exploratorio"
    assert batch2.robustness_role("MATTR ventana 150", "mattr_w150", "base") == "exploratorio"
    assert batch2.robustness_role("con minuta de transición", "mtld_core_clean", "base") == (
        "robustez"
    )
