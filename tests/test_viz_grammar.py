"""Visual grammar of D40 (Soto period first, pandemic secondary), figure 30 and the
period columns of the published tables. Synthetic data, no network."""

import csv
import io
from datetime import date

import numpy as np
import pandas as pd
import pytest
from matplotlib.figure import Figure

from banrep_minutas.config import load_config
from banrep_minutas.period_columns import COLUMNS, Labeller, label_file
from banrep_minutas.viz import descriptive as fd
from banrep_minutas.viz import style as st
from banrep_minutas.viz import timeline as ft

CFG = load_config()


@pytest.fixture(scope="module")
def minutes():
    dates = pd.date_range("2012-05-28", "2026-09-30", periods=60)
    regime = np.where(dates < "2018-07-26", "pre", np.where(dates < "2021-08-27", "focal", "post"))
    fmt = np.select(
        [dates < "2014-05-30", dates < "2019-06-21", dates < "2020-08-31", dates < "2021-04-30"],
        ["long_2012", "standard_2014", "short_2019", "mixed_2020"],
        "elements_2021",
    )
    df = pd.DataFrame({"minute_id": [f"m{i:02d}" for i in range(60)], "meeting_date": dates,
                       "regime": regime, "transition": False, "format_regime": fmt})  # fmt: skip
    df.loc[df["regime"].ne(df["regime"].shift()) & (df.index > 0), "transition"] = True
    return df


def test_labels_name_the_soto_period_and_keep_proper_names():
    assert (
        st.period_label(CFG, "focal")
        == "Periodo de Carolina Soto en la Junta (jul-2018 a ago-2021)"
    )
    assert st.lower_first(st.period_label(CFG, "focal")).startswith("periodo de Carolina Soto")
    assert st.lower_first("Soto antes de la pandemia") == "Soto antes de la pandemia"
    assert st.PERIOD_COLORS["focal"] not in (st.PERIOD_COLORS["pre"], st.PERIOD_COLORS["post"])
    assert st.SERIES not in st.PERIOD_COLORS.values()  # a series is not a period


def test_pandemic_mask_includes_both_ends():
    p = st.pandemic_span(CFG)
    days = [p.start - pd.Timedelta(days=1), p.start, p.end, p.end + pd.Timedelta(days=1)]
    assert st.pandemic_mask(days, CFG).tolist() == [False, True, True, False]


def test_key_explains_both_layers():
    labels = [lab for _, lab in st.legend_handles(CFG, st.SERIES_LEGEND)]
    assert labels[0] == st.period_label(CFG, "focal")
    assert labels[1].startswith("Pandemia")
    labels = [lab for _, lab in st.legend_handles(CFG, ("periods", "pandemic_marker"))]
    assert len(labels) == 4 and labels[-1].startswith("Hueco")
    with pytest.raises(ValueError):
        st.legend_handles(CFG, ("unknown",))


@pytest.mark.parametrize("layout_name", ["wide", "portrait"])
def test_timeline_draws_in_both_formats(minutes, layout_name):
    lay = st.layout(CFG, layout_name)
    fig = ft.plot_timeline(minutes, CFG, lay)
    assert isinstance(fig, Figure)
    w, h = fig.get_size_inches()
    assert (h > w) == lay.portrait
    texts = " ".join(t.get_text() for t in fig.texts)
    for ax in fig.axes:
        texts += " ".join(t.get_text() for t in ax.texts)
    assert "Periodo de Soto" in texts and "minutas" in texts
    assert "no representa a mi empleador" in texts


def test_timeline_counts_and_verified_changes_only(minutes):
    periods = ft.period_stretches(minutes, CFG)
    base = minutes[~minutes["transition"]]
    assert sum(s.n_minutes for s in periods.values()) == len(base)
    changes = ft.board_changes(CFG)
    verified = {
        pd.Timestamp(e.date) for e in CFG.board_events if e.verified and e.date.year == 2021
    }
    assert {d for d, _ in changes} == verified
    unverified = [e.member for e in CFG.board_events if not e.verified and e.date.year == 2021]
    joined = " ".join(t for _, t in changes)
    for name in unverified:  # a person whose only 2021 event is unverified does not appear
        if not any(
            e.member == name and e.verified and e.date.year == 2021 for e in CFG.board_events
        ):
            assert name not in joined
    alt = ft.alt_timeline(minutes, CFG)
    assert "textos colectivos" in alt and "efecto" not in alt.lower()


def test_figure_13_compares_soto_before_the_pandemic(minutes):
    rng = np.random.default_rng(1)
    words = ["inflación", "tasa", "liquidez", "incremento", "reducción", "crecimiento", "de"]
    rows = []
    for r in minutes.itertuples():
        for w in words:
            c = int(rng.integers(1, 30))
            rows.append((r.minute_id, r.meeting_date, r.regime, r.transition, w, c))
    terms = pd.DataFrame(rows, columns=["minute_id", "meeting_date", "regime", "transition",
                                        "term", "count"])  # fmt: skip
    terms["is_stopword"] = terms["term"] == "de"
    sub = fd.prepandemic_terms(terms, CFG)
    focal_dates = sub.loc[sub["regime"] == "focal_pre_pandemic", "meeting_date"]
    assert (focal_dates < st.pandemic_span(CFG).start).all()
    fig = fd.plot_distinctive_words_prepandemic(terms, CFG, st.layout(CFG))
    texts = " ".join(t.get_text() for t in fig.texts)
    assert "Soto antes de la pandemia frente al periodo anterior a Soto" in texts
    n_pre, n_focal = fd._prepandemic_counts(terms, CFG)
    title = fig.axes[0].get_title(loc="left")
    assert f"({n_pre} minutas)" in title and f"({n_focal} minutas)" in title


def _lab() -> Labeller:
    return Labeller(date(2018, 7, 26), date(2021, 8, 27), (date(2020, 3, 12), date(2022, 6, 30)),
                    {"a": ("pre", "2017-01-27"), "b": ("focal", "2020-04-30"),
                     "c": ("post", "2023-01-31")})  # fmt: skip


def _rows(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text)))


def test_period_columns_keep_every_cell(tmp_path):
    path = tmp_path / "t.csv"
    original = 'minute_id,x,note\na,0.123456789,"uno, dos"\nb,1e-07,\nc,-0,"con ""comillas"""\n'
    path.write_text(original, encoding="utf-8", newline="")
    assert label_file(path, _lab())
    new = _rows(path.read_text(encoding="utf-8"))
    assert [r[:-2] for r in new] == _rows(original)
    assert new[0][-2:] == list(COLUMNS)
    assert [r[-2:] for r in new[1:]] == [["antes", "no"], ["soto", "sí"], ["después", "no"]]
    assert label_file(path, _lab())  # idempotent: the columns are replaced, not repeated
    assert _rows(path.read_text(encoding="utf-8")) == new


def test_period_columns_by_period_and_skip(tmp_path):
    per = tmp_path / "p.csv"
    per.write_text("period,v\npre,1\nfocal,2\npost,3\n", encoding="utf-8")
    assert label_file(per, _lab())
    assert [r[-2:] for r in _rows(per.read_text(encoding="utf-8"))[1:]] == [
        ["antes", "no"], ["soto", "en parte"], ["después", "en parte"]]  # fmt: skip
    est = tmp_path / "e.csv"
    est.write_text("metric,estimate\nmtld,21.1\n", encoding="utf-8")
    assert not label_file(est, _lab())
    assert est.read_text(encoding="utf-8") == "metric,estimate\nmtld,21.1\n"
