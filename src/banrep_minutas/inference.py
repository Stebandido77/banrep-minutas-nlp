"""Phase 5, batch 2: placebo and randomization inference (docs/decisiones.md D26).

Every placebo uses one statistic, the *local level break*: within a window of
`window` meetings on each side of a cut, the level change c in

    y = a + b*t + c*1[after cut] + g*log(n) + format dummies + e

where the first meeting after the cut is left out (as the transition meeting is for
the focal member), format dummies collinear with the cut are dropped, and errors are
HAC (minutes) or clustered by minute (segments). The focal member's entry and exit
get the same statistic, so they can be placed inside each null distribution.
"""

from __future__ import annotations

import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from math import isnan, log, nan
from typing import Any

# --------------------------------------------------------------------------
# OLS with collinear columns dropped
# --------------------------------------------------------------------------


def independent_columns(X: Any, keep_first: Sequence[str]) -> list[str]:
    """Columns of X that add rank, trying `keep_first` columns before the others."""
    import numpy as np

    order = [c for c in keep_first if c in X.columns] + [
        c for c in X.columns if c not in keep_first
    ]
    chosen: list[str] = []
    rank = 0
    for c in order:
        if X[c].std(ddof=0) == 0 and c != "const":
            continue
        r = int(np.linalg.matrix_rank(X[[*chosen, c]].to_numpy()))
        if r > rank:
            chosen.append(c)
            rank = r
    return [c for c in X.columns if c in chosen]


@dataclass
class OLSFit:
    params: dict[str, float]
    se: dict[str, float]
    ci: dict[str, tuple[float, float]]
    dropped: list[str]
    n_obs: int
    res: Any


def fit_ols(
    y: Any,
    X: Any,
    keep_first: Sequence[str],
    hac_maxlags: int,
    groups: Any | None = None,
    robust: bool = True,
) -> OLSFit | None:
    """OLS with HAC errors, or clustered errors when `groups` is given.

    `robust=False` gives classical errors. Use it when some regressors pick out a
    single observation (event-study dummies): its residual is zero, so HAC and
    cluster variances for that coefficient degenerate.

    Columns that add no rank are dropped, `keep_first` ones last. Returns None
    when there are not more observations than parameters.
    """
    import statsmodels.api as sm

    cols = independent_columns(X, keep_first)
    if len(y) <= len(cols):
        return None
    model = sm.OLS(y.astype(float), X[cols].astype(float))
    if not robust:
        res = model.fit()
    elif groups is not None:
        res = model.fit(cov_type="cluster", cov_kwds={"groups": groups})
    else:
        res = model.fit(cov_type="HAC", cov_kwds={"maxlags": hac_maxlags})
    ci = res.conf_int(alpha=0.05)
    return OLSFit(
        params={k: float(v) for k, v in res.params.items()},
        se={k: float(v) for k, v in res.bse.items()},
        ci={k: (float(ci.loc[k, 0]), float(ci.loc[k, 1])) for k in cols},
        dropped=[c for c in X.columns if c not in cols],
        n_obs=len(y),
        res=res,
    )


# --------------------------------------------------------------------------
# Local level break
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Panel:
    """Minute-ordered data for one metric.

    `minutes` holds one row per meeting, sorted by date, with `minute_id`,
    `meeting_date`, `format_regime`, the log-length column and, for minute-level
    metrics, the metric. `units` is `minutes` for minute-level metrics or the
    segment rows (several per minute) otherwise. `controls` are extra columns of
    `units` added to every local regression (empty for the main metrics; D35).
    """

    minutes: Any
    units: Any
    metric: str
    log_n_col: str
    clustered: bool
    controls: tuple[str, ...] = ()

    @property
    def dates(self) -> list[date]:
        return list(self.minutes["meeting_date"])

    def position(self, d: date) -> int:
        """Index of the first meeting on or after `d` (len if none)."""
        for i, m in enumerate(self.dates):
            if m >= d:
                return i
        return len(self.dates)


@dataclass(frozen=True)
class Break:
    cut: int  # index of the first meeting after the cut
    estimate: float
    se: float
    ci_low: float
    ci_high: float
    n_before: int  # minutes with a value
    n_after: int
    formats: str


def local_break(
    panel: Panel,
    cut: int,
    window: int,
    hac_maxlags: int,
    lo: int = 0,
    hi: int | None = None,
    skip_first_after: bool = True,
    min_side: int = 5,
) -> Break | None:
    """Level change at `cut` using meetings [cut - window, cut + window] within [lo, hi).

    The meeting at `cut` is skipped when `skip_first_after` (the transition rule).
    Returns None when either side has fewer than `min_side` minutes with a value.
    """
    import pandas as pd

    hi = len(panel.minutes) if hi is None else hi
    start = max(lo, cut - window)
    end = min(hi, cut + window + 1)
    before = list(range(start, cut))
    after = list(range(cut + 1 if skip_first_after else cut, end))
    ids_before = set(panel.minutes["minute_id"].iloc[before]) if before else set()
    ids_after = set(panel.minutes["minute_id"].iloc[after]) if after else set()
    units = panel.units[panel.units["minute_id"].isin(ids_before | ids_after)]
    units = units[units[panel.metric].notna()]
    for c in panel.controls:
        units = units[units[c].notna()]
    nb = units.loc[units["minute_id"].isin(ids_before), "minute_id"].nunique()
    na = units.loc[units["minute_id"].isin(ids_after), "minute_id"].nunique()
    if nb < min_side or na < min_side:
        return None
    cut_date = panel.dates[cut]
    X = pd.DataFrame(index=units.index)
    X["const"] = 1.0
    X["t"] = units["meeting_date"].map(lambda d: (d - cut_date).days / 365.25)
    X["after"] = units["minute_id"].isin(ids_after).astype(float)
    X["log_n_tokens"] = units[panel.log_n_col].map(lambda n: log(n))
    for c in panel.controls:
        X[c] = units[c].astype(float)
    formats = sorted(set(units["format_regime"]))
    for fmt in formats[1:]:
        X[f"format[{fmt}]"] = (units["format_regime"] == fmt).astype(float)
    fit = fit_ols(
        units[panel.metric],
        X,
        keep_first=["const", "t", "after", "log_n_tokens"],
        hac_maxlags=hac_maxlags,
        groups=units["minute_id"].to_numpy() if panel.clustered else None,
    )
    if fit is None or "after" not in fit.params:
        return None
    lo_ci, hi_ci = fit.ci["after"]
    return Break(cut, fit.params["after"], fit.se["after"], lo_ci, hi_ci, nb, na, "+".join(formats))


# --------------------------------------------------------------------------
# Null distributions
# --------------------------------------------------------------------------


def random_cut_dates(first: date, last: date, n: int, seed: int) -> list[date]:
    """`n` calendar dates drawn uniformly between `first` and `last` (seeded)."""
    rng = random.Random(seed)
    span = (last - first).days
    return [first + timedelta(days=rng.randint(1, span)) for _ in range(n)]


def placebo_from_dates(
    panel: Panel,
    dates: Sequence[date],
    window: int,
    hac_maxlags: int,
    eligible: Callable[[int], bool],
    target: int,
    lo: int = 0,
    hi: int | None = None,
) -> list[Break]:
    """Local breaks at the cuts implied by `dates`, keeping eligible ones until `target`.

    Dates map to the first meeting on or after them; repeated cuts are kept (the
    draw is over dates). Estimates are cached per cut.
    """
    cache: dict[int, Break | None] = {}
    out: list[Break] = []
    for d in dates:
        cut = panel.position(d)
        if not eligible(cut):
            continue
        if cut not in cache:
            cache[cut] = local_break(panel, cut, window, hac_maxlags, lo=lo, hi=hi)
        b = cache[cut]
        if b is not None:
            out.append(b)
        if len(out) >= target:
            break
    return out


def placebo_exhaustive(
    panel: Panel,
    window: int,
    hac_maxlags: int,
    eligible: Callable[[int], bool],
    lo: int = 0,
    hi: int | None = None,
) -> list[Break]:
    """Local break at every eligible cut, once each."""
    hi_ = len(panel.minutes) if hi is None else hi
    out = []
    for cut in range(lo, hi_):
        if eligible(cut):
            b = local_break(panel, cut, window, hac_maxlags, lo=lo, hi=hi)
            if b is not None:
                out.append(b)
    return out


@dataclass(frozen=True)
class Position:
    n_null: int
    percentile: float  # share of the null at or below the observed estimate, in %
    p_two_sided: float  # (1 + #|null| >= |obs|) / (1 + n_null)
    p_one_sided: float  # same direction as the observed estimate


def position_in_null(observed: float, null: Sequence[float]) -> Position:
    vals = [x for x in null if not isnan(x)]
    n = len(vals)
    if n == 0 or isnan(observed):
        return Position(n, nan, nan, nan)
    below = sum(x <= observed for x in vals)
    extreme = sum(abs(x) >= abs(observed) for x in vals)
    same_side = sum((x <= observed) if observed < 0 else (x >= observed) for x in vals)
    return Position(n, 100 * below / n, (1 + extreme) / (1 + n), (1 + same_side) / (1 + n))


# --------------------------------------------------------------------------
# Within-format randomization (few treated minutes)
# --------------------------------------------------------------------------


def level_shift(
    units: Any, metric: str, treated_ids: set[str], log_n_col: str, hac_maxlags: int,
    clustered: bool,
) -> float:  # fmt: skip
    """c in y = a + b*t + c*treated + g*log(n): the level-only within-format model."""
    import pandas as pd

    data = units[units[metric].notna()]
    if data.empty:
        return nan
    origin = min(data["meeting_date"])
    X = pd.DataFrame(index=data.index)
    X["const"] = 1.0
    X["t"] = data["meeting_date"].map(lambda d: (d - origin).days / 365.25)
    X["treated"] = data["minute_id"].isin(treated_ids).astype(float)
    X["log_n_tokens"] = data[log_n_col].map(lambda n: log(n))
    fit = fit_ols(
        data[metric], X, ["const", "t", "treated"], hac_maxlags,
        groups=data["minute_id"].to_numpy() if clustered else None,
    )  # fmt: skip
    if fit is None or "treated" not in fit.params:
        return nan
    return fit.params["treated"]


def block_randomization(
    units: Any,
    metric: str,
    control_ids: Sequence[str],
    k: int,
    where: str,
    log_n_col: str,
    hac_maxlags: int,
    clustered: bool,
    min_controls: int = 15,
) -> list[dict[str, Any]]:
    """Null distribution for a block of `k` consecutive treated minutes.

    `control_ids` are the comparison minutes in date order (no real treatment).
    `where="end"` mimics a block at the end of the sample (the entry: the focal
    member's first minutes close a format): pseudo-treated = minutes j..j+k-1,
    controls = the minutes before j. `where="start"` mimics a block at the start
    (the exit: the focal member's last minutes open a format): pseudo-treated =
    j..j+k-1, controls = the minutes after it. Each placement needs `min_controls`.
    """
    out = []
    ids = list(control_ids)
    for j in range(len(ids) - k + 1):
        block = ids[j : j + k]
        others = ids[:j] if where == "end" else ids[j + k :]
        if len(others) < min_controls:
            continue
        sample = units[units["minute_id"].isin(set(block) | set(others))]
        est = level_shift(sample, metric, set(block), log_n_col, hac_maxlags, clustered)
        out.append({"block_start": block[0], "estimate": est})
    return out


def stratified_bootstrap(
    units: Any,
    metric: str,
    treated_ids: Sequence[str],
    control_ids: Sequence[str],
    log_n_col: str,
    hac_maxlags: int,
    clustered: bool,
    reps: int,
    seed: int,
) -> tuple[float, float, int]:
    """95% percentile interval for the level-only shift, resampling whole minutes
    within the treated and the control group. Returns (low, high, valid reps).

    Only the point estimate is needed per draw, so each draw is a plain least-squares
    fit on NumPy arrays (same design as `level_shift`; `hac_maxlags` and `clustered`
    only affect standard errors and are unused here).
    """
    import numpy as np

    del hac_maxlags, clustered
    data = units[units[metric].notna()]
    if data.empty:
        return nan, nan, 0
    origin = min(data["meeting_date"])
    arrays: dict[str, tuple[Any, Any, Any]] = {}
    for m, g in data.groupby("minute_id"):
        arrays[m] = (
            g[metric].to_numpy(dtype=float),
            np.array([(d - origin).days / 365.25 for d in g["meeting_date"]]),
            np.log(g[log_n_col].to_numpy(dtype=float)),
        )
    treated = [m for m in treated_ids if m in arrays]
    control = [m for m in control_ids if m in arrays]
    if not treated or not control:
        return nan, nan, 0
    rng = random.Random(seed)
    draws = []
    for _ in range(reps):
        ys, ts, ls, ds = [], [], [], []
        for group, flag in ((treated, 1.0), (control, 0.0)):
            for m in rng.choices(group, k=len(group)):
                y, tt, ln = arrays[m]
                ys.append(y)
                ts.append(tt)
                ls.append(ln)
                ds.append(np.full(len(y), flag))
        y = np.concatenate(ys)
        X = np.column_stack(
            [np.ones(len(y)), np.concatenate(ts), np.concatenate(ds), np.concatenate(ls)]
        )
        if np.linalg.matrix_rank(X) < X.shape[1]:
            continue  # e.g. all resampled minutes share one date
        beta = np.linalg.lstsq(X, y, rcond=None)[0]
        draws.append(float(beta[2]))
    if not draws:
        return nan, nan, 0
    draws.sort()
    n = len(draws)
    return draws[int(0.025 * (n - 1))], draws[int(0.975 * (n - 1))], n
