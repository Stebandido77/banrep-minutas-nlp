"""Phase 5, batch 2: event study and unknown-date break scan (docs/decisiones.md D26).

Event study: one coefficient per meeting k = -window..window relative to a break
(k = 0 is the first meeting on or after the date, the transition meeting), with
k = -1 as the reference. Meetings farther away are binned into k = -window and
k = +window. Format dummies and log(n) are controls; a format dummy collinear with
the event dummies is dropped, so the coefficient of a meeting in a format that
only appears inside the window also carries that format's level. Each coefficient
is flagged with whether its meeting shares the reference meeting's format.

Errors are classical OLS errors: each event dummy picks out one meeting, whose
residual is then zero, so HAC (and cluster) variances for those coefficients
degenerate. For segment metrics the event study runs on the minute mean of the
segments, since a cluster per dummy has the same problem.

Break scan: for every candidate cut with 15% trimming, the HAC (or clustered) Wald
statistic of a level shift in y = a + b*t + c*1[after] + g*log(n) [+ formats]. The
largest is the sup-F statistic (Andrews 1993); with one restriction and 15%
trimming its asymptotic 5% critical value is 8.85.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from math import ceil, log
from typing import Any

from banrep_minutas.inference import Panel, fit_ols

ANDREWS_5PCT_Q1_TRIM15 = 8.85


@dataclass(frozen=True)
class EventCoef:
    k: int
    meeting_date: date
    format_regime: str
    same_format_as_reference: bool
    estimate: float
    ci_low: float
    ci_high: float
    identified: bool


def event_study(
    panel: Panel, break_date: date, window: int, hac_maxlags: int
) -> tuple[list[EventCoef], Any]:
    """Coefficients for k = -window..window (k = -1 omitted) and the fit."""
    import pandas as pd

    zero = panel.position(break_date)
    pos = {m: i - zero for i, m in enumerate(panel.minutes["minute_id"])}
    units = panel.units[panel.units[panel.metric].notna()]
    if panel.clustered:  # segments: one row per minute (mean), see the module docstring
        units = units.groupby("minute_id", as_index=False).agg(
            {panel.metric: "mean", "meeting_date": "first", "format_regime": "first",
             panel.log_n_col: "first"}
        )  # fmt: skip
    units = units.copy()
    units["k"] = units["minute_id"].map(pos).clip(-window, window)
    X = pd.DataFrame(index=units.index)
    X["const"] = 1.0
    ks = [k for k in range(-window, window + 1) if k != -1]
    for k in ks:
        X[f"k[{k}]"] = (units["k"] == k).astype(float)
    X["log_n_tokens"] = units[panel.log_n_col].map(lambda n: log(n))
    formats = sorted(set(units["format_regime"]))
    for fmt in formats[1:]:
        X[f"format[{fmt}]"] = (units["format_regime"] == fmt).astype(float)
    fit = fit_ols(
        units[panel.metric],
        X,
        keep_first=["const", *[f"k[{k}]" for k in ks], "log_n_tokens"],
        hac_maxlags=hac_maxlags,
        robust=False,
    )
    minutes = panel.minutes.reset_index(drop=True)
    ref_format = minutes["format_regime"].iloc[zero - 1]
    out = []
    for k in [*ks[: window - 1], -1, *ks[window - 1 :]]:
        i = zero + k
        if not 0 <= i < len(minutes):
            continue
        fmt = minutes["format_regime"].iloc[i]
        name = f"k[{k}]"
        if k == -1:
            est, lo, hi, ok = 0.0, 0.0, 0.0, True
        elif fit is not None and name in fit.params:
            est, (lo, hi), ok = fit.params[name], fit.ci[name], True
        else:
            est = lo = hi = float("nan")
            ok = False
        out.append(
            EventCoef(k, minutes["meeting_date"].iloc[i], fmt, fmt == ref_format, est, lo, hi, ok)
        )
    return out, fit


def window_contrast(fit: Any, a: Sequence[int], b: Sequence[int]) -> dict[str, float]:
    """Mean of event coefficients in `b` minus mean in `a` (k = -1 counts as 0)."""
    import numpy as np

    if fit is None:
        return {"estimate": float("nan"), "ci_low": float("nan"), "ci_high": float("nan")}
    names = list(fit.res.params.index)
    r = np.zeros(len(names))
    for ks, sign in ((b, 1.0), (a, -1.0)):
        for k in ks:
            name = f"k[{k}]"
            if name in names:
                r[names.index(name)] += sign / len(ks)
    tt = fit.res.t_test(r)
    lo, hi = (float(x) for x in np.squeeze(tt.conf_int(alpha=0.05)))
    return {"estimate": float(np.squeeze(tt.effect)), "ci_low": lo, "ci_high": hi}


@dataclass(frozen=True)
class ScanPoint:
    cut: int
    meeting_date: date
    wald: float
    estimate: float


def break_scan(
    panel: Panel,
    hac_maxlags: int,
    format_controls: bool,
    trim: float = 0.15,
    exclude_near: Sequence[int] = (),
    min_distance: int = 3,
) -> list[ScanPoint]:
    """Wald statistic of a level shift at each candidate cut (15% trimming).

    With format controls, cuts closer than `min_distance` meetings to a format
    boundary (`exclude_near`) are skipped: there the "after" dummy differs from the
    format dummy in one or two minutes, so the shift is identified by those minutes
    alone and its Wald statistic is not comparable.
    """
    import pandas as pd

    minutes = panel.minutes.reset_index(drop=True)
    n = len(minutes)
    first, last = int(ceil(trim * n)), n - int(ceil(trim * n))
    units = panel.units[panel.units[panel.metric].notna()]
    origin = minutes["meeting_date"].iloc[0]
    base = pd.DataFrame(index=units.index)
    base["const"] = 1.0
    base["t"] = units["meeting_date"].map(lambda d: (d - origin).days / 365.25)
    base["log_n_tokens"] = units[panel.log_n_col].map(lambda v: log(v))
    if format_controls:
        for fmt in sorted(set(units["format_regime"]))[1:]:
            base[f"format[{fmt}]"] = (units["format_regime"] == fmt).astype(float)
    out = []
    for cut in range(first, last):
        if any(0 < abs(cut - b) < min_distance for b in exclude_near):
            continue
        cut_date = minutes["meeting_date"].iloc[cut]
        X = base.copy()
        X["after"] = (units["meeting_date"] >= cut_date).astype(float)
        fit = fit_ols(
            units[panel.metric],
            X,
            keep_first=["const", "t", "after", "log_n_tokens"],
            hac_maxlags=hac_maxlags,
            groups=units["minute_id"].to_numpy() if panel.clustered else None,
        )
        if fit is None or "after" not in fit.params:
            continue
        wald = (fit.params["after"] / fit.se["after"]) ** 2
        out.append(ScanPoint(cut, cut_date, wald, fit.params["after"]))
    return out


def top_breaks(points: Sequence[ScanPoint], n: int, min_gap: int = 4) -> list[ScanPoint]:
    """The `n` largest Wald statistics that are at least `min_gap` meetings apart."""
    chosen: list[ScanPoint] = []
    for p in sorted(points, key=lambda p: p.wald, reverse=True):
        if all(abs(p.cut - c.cut) >= min_gap for c in chosen):
            chosen.append(p)
        if len(chosen) == n:
            break
    return chosen


def nearest_event(d: date, events: Sequence[tuple[date, str]]) -> tuple[str, int]:
    """Label of the closest known event and its distance in days."""
    label, when = min(((lab, e) for e, lab in events), key=lambda x: abs((x[1] - d).days))
    return label, (d - when).days
