import random
from dataclasses import replace
from datetime import date, timedelta

import pandas as pd
import pytest

from banrep_minutas import analysis
from banrep_minutas.config import load_config

ENTRY, EXIT = date(2018, 7, 26), date(2021, 8, 31)


@pytest.fixture
def cfg():
    return load_config()


def test_focal_dates_from_config(cfg):
    entry, exit_ = analysis._focal_dates(cfg)
    assert entry < exit_
    assert entry.year == 2018 and exit_.year == 2021


def test_label_regimes_uses_attendance_then_dates_and_marks_transition(cfg):
    entry, exit_ = analysis._focal_dates(cfg)
    meta = pd.DataFrame(
        {
            "minute_id": ["a", "b", "c", "d", "e", "f"],
            "meeting_date": [
                date(2017, 1, 27),
                entry + timedelta(days=1),  # first meeting after entry: transition
                date(2019, 3, 29),
                date(2019, 5, 31),
                date(2020, 9, 30),
                exit_ + timedelta(days=1),  # first meeting after exit: transition
            ],
            "attendees": [
                "Juan José Echavarría Soto; Ana Fernanda Maiguashca",  # not the focal member
                "Carolina Soto Losada; Juan José Echavarría",
                "Juan José Echavarría; Ana Fernanda Maiguashca",  # in office but absent
                "Carolina Soto; Otro Miembro",
                None,  # no list: dates
                float("nan"),
            ],
        }
    )
    out = analysis.label_regimes(meta, cfg)
    assert out["treatment_basis"].tolist() == ["attendance"] * 4 + ["dates"] * 2
    assert out["regime"].tolist() == ["pre", "focal", "focal_absent", "focal", "focal", "post"]
    assert out["transition"].tolist() == [False, True, False, False, False, True]
    assert out["analysis_regime"].tolist() == [
        "pre", "transition", "focal_absent", "focal", "focal", "transition",
    ]  # fmt: skip
    assert out["in_base_sample"].tolist() == [True, False, False, True, True, False]
    assert len(out) == len(meta)  # nothing dropped


def identification_frame():
    rows = [
        ("pre", "long_2012", False, 3),
        ("pre", "standard_2014", False, 4),
        ("focal", "standard_2014", True, 1),
        ("focal", "standard_2014", False, 2),
        ("focal", "short_2019", False, 3),
        ("focal", "elements_2021", False, 1),
        ("post", "elements_2021", True, 1),
        ("post", "elements_2021", False, 5),
    ]
    out = []
    for regime, fmt, transition, n in rows:
        for _ in range(n):
            out.append(
                {
                    "regime": regime,
                    "format_regime": fmt,
                    "transition": transition,
                    "analysis_regime": "transition" if transition else regime,
                    "in_base_sample": not transition,
                }
            )
    return pd.DataFrame(out)


def test_identification_counts_and_overlap():
    df = identification_frame()
    counts = analysis.identification_counts(df)
    assert list(counts.index) == ["pre", "focal", "transition", "post", "total"]
    assert counts.loc["transition", "standard_2014"] == 1
    assert counts.loc["total", "total"] == 20
    both = {
        (r["comparison"], r["format_regime"]) for r in analysis.overlap_rows(df) if r["both_sides"]
    }
    assert both == {
        ("entrada (antes vs. Soto)", "standard_2014"),
        ("salida (Soto vs. post)", "elements_2021"),
    }


def synthetic(n_per_month=1, noise=0.01, seed=0):
    """Pre trend 0.5/yr, entry level +2, focal slope +1/yr more, exit level -3."""
    rng = random.Random(seed)
    rows = []
    d = date(2014, 1, 15)
    i = 0
    while d < date(2025, 1, 1):
        t = analysis.years_between(ENTRY, d)
        y = 10 + 0.5 * t
        if d >= ENTRY:
            y += 2 + 1.0 * t
        if d >= EXIT:
            y += -3 - 1.0 * analysis.years_between(EXIT, d)
        regime = "pre" if d < ENTRY else "focal" if d < EXIT else "post"
        fmt = "standard_2014" if d < date(2019, 6, 1) else "elements_2021"
        n = 300 + (i % 7) * 20
        rows.append(
            {
                "minute_id": f"m{i}",
                "meeting_date": d,
                "regime": regime,
                "format_regime": fmt,
                "n_tok": n,
                "y": y + rng.gauss(0, noise),
            }
        )
        d += timedelta(days=30 * n_per_month)
        i += 1
    return pd.DataFrame(rows)


def quantity(fit, prefix):
    return next(q for q in fit.quantities if q["quantity"].startswith(prefix))


def test_segmented_regression_recovers_levels_and_slopes():
    df = synthetic()
    spec = analysis.Spec("t", "test", format_controls=False, log_n_control=False)
    fit = analysis.segmented_regression(df, "y", spec, ENTRY, EXIT, "n_tok", hac_maxlags=2)
    assert not fit.rank_deficient
    assert quantity(fit, "pendiente pre")["estimate"] == pytest.approx(0.5, abs=0.02)
    assert quantity(fit, "cambio de nivel en la entrada")["estimate"] == pytest.approx(2, abs=0.05)
    assert quantity(fit, "pendiente Soto")["estimate"] == pytest.approx(1.5, abs=0.05)
    assert quantity(fit, "cambio de nivel en la salida")["estimate"] == pytest.approx(-3, abs=0.05)
    assert quantity(fit, "durante − después")["estimate"] == pytest.approx(3, abs=0.05)
    assert quantity(fit, "pendiente post")["estimate"] == pytest.approx(0.5, abs=0.05)
    q = quantity(fit, "cambio de nivel en la entrada")
    assert q["ci_low"] < q["estimate"] < q["ci_high"]
    assert fit.n_by_regime["pre"] + fit.n_by_regime["focal"] + fit.n_by_regime["post"] == len(df)


def test_within_format_spec_only_models_the_break_inside_it():
    df = synthetic()
    spec = replace(
        next(s for s in analysis.SPECS if s.name == "elements_2021_nivel"), log_n_control=False
    )  # elements_2021, level at the exit only
    fit = analysis.segmented_regression(df, "y", spec, ENTRY, EXIT, "n_tok", hac_maxlags=2)
    assert set(fit.params) == {"const", "t", "exit_level"}
    assert fit.n_by_regime["pre"] == 0
    labels = [q["quantity"] for q in fit.quantities]
    assert labels[0].startswith("tendencia común")
    assert any(label.startswith("durante − después") for label in labels)


def test_format_dummies_and_log_n_enter_the_design():
    df = synthetic()
    X, dummies = analysis.design_matrix(df, analysis.SPECS[0], ENTRY, EXIT, "n_tok")
    assert dummies == ["format[standard_2014]"]  # elements_2021 is the reference
    assert {"entry_level", "entry_slope", "exit_level", "exit_slope", "log_n_tokens"} <= set(X)


def test_segment_regression_clusters_by_minute():
    df = synthetic()
    seg = pd.concat([df.assign(segment_idx=k) for k in range(3)], ignore_index=True)
    spec = analysis.Spec("t", "test", format_controls=False, log_n_control=False)
    fit = analysis.segmented_regression(
        seg, "y", spec, ENTRY, EXIT, "n_tok", hac_maxlags=2, cluster="minute_id"
    )
    assert fit.cov_type == "cluster(minute_id)"
    assert fit.n_obs == 3 * len(df) and fit.n_minutes == len(df)
    assert fit.n_by_regime["pre"] == (df["regime"] == "pre").sum()  # minutes, not segments
