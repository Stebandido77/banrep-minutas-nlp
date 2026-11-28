from datetime import date

import pytest
from test_inference import minutes_frame

from banrep_minutas import analysis, batch2, inference
from banrep_minutas.config import load_config


def test_clean_window_excludes_cuts_near_the_focal_dates():
    focal = {"entrada": 50, "salida": 80}
    assert batch2._clean(30, focal, 8)
    assert not batch2._clean(44, focal, 8)
    assert not batch2._clean(88, focal, 8)
    assert batch2._clean(89, focal, 8)


def test_known_events_put_the_focal_dates_first():
    cfg = load_config()
    evs = batch2.known_events(cfg)
    entry, exit_ = analysis._focal_dates(cfg)
    assert evs[0] == (entry, "Soto: entrada") and evs[1] == (exit_, "Soto: salida")
    assert any(label.startswith("formato: elements_2021") for _, label in evs)
    assert not any("Carolina Soto" in label for _, label in evs[2:])


def test_render_handles_empty_tables():
    out = {k: [] for k in (
        "event_study_contrasts", "break_scan_top", "placebo_summary", "few_minutes",
        "format_novelty", "robustness", "principal",
    )}  # fmt: skip
    s = batch2.Settings(8, 2, 500, 42, 100, 3)
    text = batch2.render(out, s)
    assert "Placebos" in text and "8.85" in text
    assert "congelada (D28)" in text


def test_post_trend_spec_has_no_pre_trend():
    df = minutes_frame(n=60, step_at=30, step=-5.0, noise=0.1)
    df["regime"] = ["focal" if i < 30 else "post" for i in range(60)]
    df["format_regime"] = "elements_2021"
    spec = next(s for s in analysis.SPECS if s.name == "elements_2021_tendencia_post")
    exit_ = df["meeting_date"].iloc[30]
    fit = analysis.segmented_regression(
        df.rename(columns={"y": "v"}), "v", spec, date(2010, 1, 1), exit_, "n_tok", 2
    )
    assert "t" not in fit.params
    by = {q["quantity"]: q["estimate"] for q in fit.quantities}
    assert by["cambio de nivel en la salida (post − Soto)"] == pytest.approx(-5, abs=0.3)
    assert by["pendiente post (por año)"] == pytest.approx(0, abs=0.3)


def test_level_shift_matches_the_bootstrap_point_design():
    df = minutes_frame(n=40, step=0.0, noise=0.3)
    treated = list(df["minute_id"].iloc[:3])
    df.loc[df["minute_id"].isin(treated), "y"] += 6.0
    est = inference.level_shift(df, "y", set(treated), "n_tok", 2, False)
    lo, hi, _ = inference.stratified_bootstrap(
        df, "y", treated, list(df["minute_id"].iloc[3:]), "n_tok", 2, False, 200, 3
    )
    assert lo < est < hi
