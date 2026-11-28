"""Figures 7-9 (Phase 5 results), the figure 4 notice and the 'léxico preliminar' mark.

Synthetic tables only: no files from data/ or outputs/, no network.
"""

import numpy as np
import pandas as pd
import pytest
from matplotlib.figure import Figure

from banrep_minutas.config import load_config
from banrep_minutas.viz import results as fr
from banrep_minutas.viz import style as st
from banrep_minutas.viz.data import ResultTables
from banrep_minutas.viz.export import FIGURES, show_or_notice, spec


@pytest.fixture(scope="module")
def cfg():
    return load_config()


@pytest.fixture(scope="module")
def minutes():
    rng = np.random.default_rng(0)
    dates = pd.date_range("2012-05-28", "2026-09-30", periods=60)
    regime = np.where(dates < "2018-07-26", "pre", np.where(dates < "2021-08-27", "focal", "post"))
    n = len(dates)
    return pd.DataFrame(
        {
            "minute_id": [f"m{i:02d}" for i in range(n)],
            "meeting_date": dates,
            "regime": regime,
            "transition": [i == 30 for i in range(n)],
            "format_regime": "standard_2014",
            "mattr_core_clean": rng.uniform(0.6, 0.7, n),
            "mtld_core_clean": rng.uniform(40, 80, n),
        }
    )


@pytest.fixture(scope="module")
def segments(minutes):
    rows = [(m, s, 0.6 + 0.01 * s) for m in minutes["minute_id"] for s in range(3)]
    return pd.DataFrame(rows, columns=["minute_id", "segment_idx", "ttr"])


@pytest.fixture(scope="module")
def results(minutes, segments):
    rng = np.random.default_rng(1)
    events, draws, summary = [], [], []
    for core in ("v1", "v2"):
        for m in fr.METRICS:
            for brk in fr.BREAKS:
                for k in range(-8, 9):
                    est = 0.0 if k == -1 else float(rng.normal())
                    events.append(
                        (core, m.key, brk, k, pd.Timestamp("2018-07-27"), "standard_2014",
                         k > -3, est, est - 1, est + 1, True, "robustez", "soto", "no")
                    )  # fmt: skip
                summary.append((core, m.key, brk, fr.RANDOM_NULL, float(rng.normal()), 12.5))
            for null, n in ((fr.RANDOM_NULL, 50), (fr.BOARD_NULL, 8)):
                for _ in range(n):
                    draws.append((core, m.key, null, pd.Timestamp("2015-01-01"), rng.normal()))
    return ResultTables(
        minutes.copy(),
        segments.copy(),
        pd.DataFrame(
            events,
            columns=[
                "core_version",
                "metric",
                "break",
                "k",
                "meeting_date",
                "format_regime",
                "same_format_as_reference",
                "estimate",
                "ci_low",
                "ci_high",
                "identified",
                "role",
                "soto_period",
                "pandemic_window",
            ],
        ),  # fmt: skip
        pd.DataFrame(draws, columns=["core_version", "metric", "null", "cut_date", "estimate"]),
        pd.DataFrame(
            summary,
            columns=["core_version", "metric", "break", "null", "observed", "percentile"],
        ),
    )


def test_bootstrap_mean_is_seeded_and_brackets_the_mean():
    v = np.arange(20, dtype=float)
    a = fr.bootstrap_mean(v, 500, 42)
    assert a == fr.bootstrap_mean(v, 500, 42)
    mean, lo, hi = a
    assert mean == pytest.approx(9.5) and lo < mean < hi


def test_period_means_skip_transitions_and_cover_three_metrics(cfg, minutes, segments):
    m = fr.period_means(minutes, segments, cfg)
    assert set(m["metric"]) == {x.key for x in fr.METRICS}
    assert m.groupby("metric")["n"].sum().max() == len(minutes) - 1  # one transition minute
    assert (m["ci_low"] <= m["mean"]).all() and (m["mean"] <= m["ci_high"]).all()


@pytest.mark.parametrize("layout_name", ["wide", "portrait"])
def test_figures_7_to_9_draw_in_both_formats(cfg, minutes, segments, results, layout_name):
    lay = st.layout(cfg, layout_name)
    figs = [
        fr.plot_period_means(minutes, segments, results, cfg, lay),
        fr.plot_event_study(results, cfg, lay),
        fr.plot_placebos(results, cfg, lay),
    ]
    for fig in figs:
        assert isinstance(fig, Figure)
        w, h = fig.get_size_inches()
        assert (h > w) == lay.portrait
        texts = " ".join(t.get_text() for t in fig.texts).lower()
        for word in ("efecto", "provocó", "causó"):
            assert word not in texts


def test_alt_texts_7_to_9(cfg, minutes, segments, results):
    alts = [
        fr.alt_period_means(minutes, segments, results, cfg),
        fr.alt_event_study(results, cfg),
        fr.alt_placebos(results, cfg),
    ]
    for alt in alts:
        assert len(alt) > 200
        assert "efecto" not in alt.lower()
    assert "percentil 12,5" in alts[2]


def test_batch_b_is_ready_and_reads_the_result_tables():
    for n in (7, 8, 9):
        s = spec(n)
        assert s.ready and "results" in s.needs


def test_figure_4_shows_a_notice_instead_of_failing(cfg):
    pytest.importorskip("IPython")
    s = spec(4)
    assert not s.ready
    notice = show_or_notice(s, None, cfg)  # no data needed for a pending figure
    assert "pendiente de revisión de léxicos" in notice.data


def test_preliminary_note_follows_the_reviewed_column(cfg, tmp_path):
    lex = tmp_path / "pandemic.csv"
    lex.write_text("term,reviewed\npandemia,no\ncovid,sí\n", encoding="utf-8")
    raw = {**cfg.raw, "features": {**cfg.raw["features"], "pandemic_lexicon": str(lex)}}
    local = type(cfg)(**{**cfg.__dict__, "raw": raw})
    assert st.preliminary_note(local, ["pandemic"]) == (
        "Léxico preliminar, sin revisión manual: pandemia."
    )
    lex.write_text("term,reviewed\npandemia,sí\ncovid,sí\n", encoding="utf-8")
    assert st.preliminary_note(local, ["pandemic"]) == ""


def test_figures_with_unreviewed_lexicons_say_so_in_the_subtitle(cfg):
    marked = {s.number: s.lexicons for s in FIGURES if s.lexicons}
    assert marked[24] == ("positions",) and marked[29] == ("votes",)
    assert {5, 13, 21, 22} <= set(marked)
    with st.preliminary_lexicons(cfg, ("positions",)):
        fig, _ = st.new_figure(cfg, st.layout(cfg), "Título", "Subtítulo.")
    texts = " ".join(t.get_text() for t in fig.texts)
    if not st.lexicon_reviewed(cfg, "positions"):
        assert "Léxico preliminar" in texts
    fig, _ = st.new_figure(cfg, st.layout(cfg), "Título", "Subtítulo.")
    assert "Léxico preliminar" not in " ".join(t.get_text() for t in fig.texts)
