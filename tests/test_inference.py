import math
import random
from datetime import date, timedelta

import pandas as pd
import pytest

from banrep_minutas import events, inference


def minutes_frame(n=60, step_at=30, step=5.0, slope=0.0, noise=0.2, seed=0, fmt_change=None):
    """Monthly meetings with a level step at index `step_at`."""
    rng = random.Random(seed)
    rows = []
    d0 = date(2015, 1, 15)
    for i in range(n):
        d = d0 + timedelta(days=30 * i)
        y = 50 + slope * i / 12 + (step if i >= step_at else 0) + rng.gauss(0, noise)
        fmt = "A" if fmt_change is None or i < fmt_change else "B"
        rows.append(
            {
                "minute_id": f"m{i:03d}",
                "meeting_date": d,
                "format_regime": fmt,
                "n_tok": 400 + 10 * (i % 5),
                "y": y,
            }
        )
    return pd.DataFrame(rows)


def panel(df, clustered=False, units=None):
    return inference.Panel(df, df if units is None else units, "y", "n_tok", clustered)


def test_independent_columns_drops_collinear_ones_last():
    X = pd.DataFrame({"const": 1.0, "a": [0, 0, 1, 1.0], "b": [0, 0, 1, 1.0], "c": [1, 2, 3, 5.0]})
    assert inference.independent_columns(X, ["const", "b"]) == ["const", "b", "c"]


def test_local_break_recovers_the_step_and_skips_the_first_meeting_after():
    df = minutes_frame()
    b = inference.local_break(panel(df), cut=30, window=8, hac_maxlags=2)
    assert b.estimate == pytest.approx(5.0, abs=0.5)
    assert b.ci_low < 5.0 < b.ci_high
    assert (b.n_before, b.n_after) == (8, 8)  # meeting 30 skipped
    assert inference.local_break(panel(df), cut=3, window=8, hac_maxlags=2) is None


def test_local_break_drops_a_format_dummy_collinear_with_the_cut():
    df = minutes_frame(fmt_change=30)
    b = inference.local_break(panel(df), cut=30, window=8, hac_maxlags=2)
    assert b.estimate == pytest.approx(5.0, abs=0.5)  # the step is not absorbed
    assert b.formats == "A+B"


def test_position_in_null():
    pos = inference.position_in_null(-3.0, [-4.0, -1.0, 0.0, 1.0, 2.0])
    assert pos.n_null == 5
    assert pos.percentile == 20.0
    assert pos.p_two_sided == pytest.approx(2 / 6)  # |-4| >= 3
    assert pos.p_one_sided == pytest.approx(2 / 6)
    assert math.isnan(inference.position_in_null(1.0, []).percentile)


def test_random_cut_dates_are_seeded():
    a = inference.random_cut_dates(date(2020, 1, 1), date(2021, 1, 1), 10, seed=42)
    b = inference.random_cut_dates(date(2020, 1, 1), date(2021, 1, 1), 10, seed=42)
    assert a == b and all(date(2020, 1, 1) < d <= date(2021, 1, 1) for d in a)


def test_placebo_from_dates_and_exhaustive():
    df = minutes_frame(step=0.0)
    p = panel(df)
    dates = [df["meeting_date"].iloc[i] for i in (20, 20, 40, 2)]
    out = inference.placebo_from_dates(p, dates, 8, 2, eligible=lambda c: True, target=10)
    assert [b.cut for b in out] == [20, 20, 40]  # repeated draws kept, cut 2 too short
    ex = inference.placebo_exhaustive(p, 8, 2, eligible=lambda c: c % 10 == 0)
    assert [b.cut for b in ex] == [10, 20, 30, 40, 50]


def test_level_shift_and_block_randomization():
    df = minutes_frame(n=40, step=0.0)
    treated = set(df["minute_id"].iloc[34:])
    df.loc[df["minute_id"].isin(treated), "y"] += 4.0
    est = inference.level_shift(df, "y", treated, "n_tok", 2, clustered=False)
    assert est == pytest.approx(4.0, abs=0.6)
    controls = list(df["minute_id"].iloc[:34])
    null = inference.block_randomization(df, "y", controls, 6, "end", "n_tok", 2, False)
    assert len(null) == 34 - 6 + 1 - 15  # placements with >= 15 earlier controls
    assert all(abs(r["estimate"]) < 2 for r in null)
    start = inference.block_randomization(df, "y", controls, 3, "start", "n_tok", 2, False)
    assert start[0]["block_start"] == controls[0]


def test_stratified_bootstrap_brackets_the_shift():
    df = minutes_frame(n=40, step=0.0, noise=0.5)
    treated = list(df["minute_id"].iloc[34:])
    df.loc[df["minute_id"].isin(treated), "y"] += 4.0
    control = list(df["minute_id"].iloc[:34])
    lo, hi, n = inference.stratified_bootstrap(
        df, "y", treated, control, "n_tok", 2, False, reps=300, seed=1
    )
    assert n > 250 and lo < 4.0 < hi
    again = inference.stratified_bootstrap(
        df, "y", treated, control, "n_tok", 2, False, reps=300, seed=1
    )
    assert again == (lo, hi, n)


def test_event_study_step_versus_slope():
    step = minutes_frame(n=60, step_at=30, step=-6.0, noise=0.1)
    cs, fit = events.event_study(panel(step), step["meeting_date"].iloc[30], 8, 2)
    by_k = {c.k: c for c in cs}
    assert by_k[-1].estimate == 0.0
    assert by_k[0].estimate == pytest.approx(-6, abs=0.6)
    assert by_k[6].estimate == pytest.approx(-6, abs=0.6)
    late_minus_early = events.window_contrast(fit, (0, 1, 2), (5, 6, 7))
    assert abs(late_minus_early["estimate"]) < 0.6  # a step: no further drop

    df = minutes_frame(n=60, step=0.0, noise=0.1)
    df.loc[30:, "y"] -= [1.0 * (i + 1) for i in range(30)]  # a widening slope
    cs, fit = events.event_study(panel(df), df["meeting_date"].iloc[30], 8, 2)
    assert events.window_contrast(fit, (0, 1, 2), (5, 6, 7))["estimate"] < -3


def test_event_study_flags_coefficients_in_another_format():
    df = minutes_frame(fmt_change=34)
    cs, _ = events.event_study(panel(df), df["meeting_date"].iloc[30], 8, 2)
    by_k = {c.k: c for c in cs}
    assert by_k[2].same_format_as_reference and not by_k[5].same_format_as_reference


def test_break_scan_finds_the_true_break_and_top_breaks_are_spaced():
    df = minutes_frame(n=80, step_at=50, step=4.0, noise=0.5)
    pts = events.break_scan(panel(df), hac_maxlags=2, format_controls=False)
    assert pts[0].cut == 12 and pts[-1].cut == 80 - 12 - 1  # 15% trimming
    best = max(pts, key=lambda p: p.wald)
    assert abs(best.cut - 50) <= 1
    assert best.wald > events.ANDREWS_5PCT_Q1_TRIM15
    top = events.top_breaks(pts, 3, min_gap=4)
    assert all(abs(a.cut - b.cut) >= 4 for a in top for b in top if a is not b)


def test_segment_panel_clusters_and_counts_minutes():
    df = minutes_frame(n=40, step_at=20, step=3.0)
    seg = pd.concat([df.assign(seg=k) for k in range(4)], ignore_index=True)
    b = inference.local_break(panel(df, clustered=True, units=seg), 20, 8, 2)
    assert (b.n_before, b.n_after) == (8, 8)
    assert b.estimate == pytest.approx(3.0, abs=0.5)


def test_nearest_event():
    evs = [(date(2020, 1, 1), "a"), (date(2021, 1, 1), "b")]
    assert events.nearest_event(date(2020, 12, 20), evs) == ("b", -12)
