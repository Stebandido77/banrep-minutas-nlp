"""Phase 5: compare regimes (pre / focal member / post) and run placebos.

Batch 1 (docs/decisiones.md D25): regime labels, the identification table and the
segmented regression (interrupted time series) with HAC errors. Event study,
structural breaks, placebos and robustness are batch 2 and remain stubs.

Model (`segmented_regression`), with t in years since the focal member's entry:

    y = a + b*t + c1*D1 + d1*(t - T1)*D1 + c2*D2 + d2*(t - T2)*D2 + formats + g*log(n) + e

D1 = 1 from the entry on (focal and post), D2 = 1 from the exit on (post). So b is
the pre-trend, c1 the level change at the entry, c2 the level change at the exit,
and the slopes are b (pre), b + d1 (focal) and b + d1 + d2 (post). "During - after"
is -c2: the focal line minus the post line at the exit date.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from math import isnan, log
from pathlib import Path
from typing import Any

from banrep_minutas import regimes
from banrep_minutas.config import Config

BASE_REGIMES = ("pre", "focal", "post")
REGIME_LABELS = {"pre": "pre", "focal": "Soto", "post": "post", "transition": "transición"}


# --------------------------------------------------------------------------
# Regime labels
# --------------------------------------------------------------------------


def _attendee_list(value: Any) -> list[str] | None:
    """minutes_meta stores attendees joined with "; " (NaN or None when not listed)."""
    if value is None or (isinstance(value, float) and isnan(value)):
        return None
    if isinstance(value, str):
        return [a.strip() for a in value.split(";") if a.strip()]
    return list(value)


def label_regimes(meta: Any, cfg: Config) -> Any:
    """Regime per meeting: attendance where the minute lists it, dates otherwise.

    Returns a copy of `meta` (needs `meeting_date` and `attendees`) with
    `treatment_basis`, `focal_present`, `regime` (pre | focal | focal_absent |
    between | post), `transition` (the first `transition_meetings` meetings on or
    after each entry or exit; marked, not dropped), `analysis_regime` (`regime`, or
    "transition" for those meetings) and `in_base_sample` (a pre/focal/post meeting
    that is not a transition).
    """
    spells = regimes.focal_spells(cfg.focal_events())
    out = meta.copy()
    meetings = list(out["meeting_date"])
    treatments = [
        regimes.treatment_for(d, _attendee_list(a), cfg.focal_member, spells)
        for d, a in zip(meetings, out["attendees"], strict=True)
    ]
    out["treatment_basis"] = [t.treatment_basis for t in treatments]
    out["focal_present"] = [t.focal_present for t in treatments]
    out["regime"] = [t.regime for t in treatments]
    out["transition"] = regimes.transition_flags(meetings, spells, cfg.transition_meetings)
    out["analysis_regime"] = [
        "transition" if tr else r for r, tr in zip(out["regime"], out["transition"], strict=True)
    ]
    out["in_base_sample"] = [
        (not tr) and r in BASE_REGIMES
        for r, tr in zip(out["regime"], out["transition"], strict=True)
    ]
    return out


# --------------------------------------------------------------------------
# Identification table
# --------------------------------------------------------------------------

COMPARISONS = (
    ("pre", "focal", "entrada (antes vs. Soto)"),
    ("focal", "post", "salida (Soto vs. post)"),
)


def identification_counts(df: Any) -> Any:
    """Minutes per analysis regime (rows) and format regime (columns), with totals."""
    import pandas as pd

    order = [r for r in ("pre", "focal", "transition", "post") if r in set(df["analysis_regime"])]
    other = sorted(set(df["analysis_regime"]) - set(order))
    table = pd.crosstab(
        df["analysis_regime"], df["format_regime"], margins=True, margins_name="total"
    )
    return table.reindex([*order, *other, "total"])


def overlap_rows(df: Any) -> list[dict[str, Any]]:
    """For each comparison and format regime: minutes on each side (transitions out)."""
    base = df[df["in_base_sample"]]
    out = []
    for a, b, label in COMPARISONS:
        for fmt in sorted(set(base["format_regime"])):
            sub = base[base["format_regime"] == fmt]
            na, nb = int((sub["regime"] == a).sum()), int((sub["regime"] == b).sum())
            if na or nb:
                out.append(
                    {
                        "comparison": label,
                        "format_regime": fmt,
                        f"n_{a}": na,
                        f"n_{b}": nb,
                        "both_sides": na > 0 and nb > 0,
                    }
                )
    return out


# --------------------------------------------------------------------------
# Segmented regression
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Spec:
    """One segmented-regression specification."""

    name: str
    description: str
    formats: tuple[str, ...] | None = None  # restrict to these format regimes (None = all)
    entry: str | None = "level_slope"  # "level_slope", "level" or None (break not modeled)
    exit: str | None = "level_slope"
    format_controls: bool = True
    log_n_control: bool = True
    pre_trend: bool = True  # False: no slope before the modeled break (flat level)
    role: str = "robustez"  # "principal" (frozen, D28), "robustez" or "exploratorio"
    controls: tuple[str, ...] = ()  # extra columns of `df` added as regressors


ROLES = ("principal", "robustez", "exploratorio")


SPECS: tuple[Spec, ...] = (
    Spec(
        "base",
        "todas las minutas; efectos fijos de formato y log(n_tokens). Especificación principal "
        "congelada (D28)",
        role="principal",
    ),
    Spec(
        "base_sin_formato",
        "todas las minutas; sin efectos fijos de formato (comparación, no especificación base)",
        format_controls=False,
        role="exploratorio",
    ),
    Spec(
        "standard_2014_nivel_pendiente",
        "solo standard_2014 (antes vs. Soto); nivel y pendiente en la entrada",
        formats=("standard_2014",),
        exit=None,
    ),
    Spec(
        "standard_2014_nivel",
        "solo standard_2014 (antes vs. Soto); solo nivel en la entrada, tendencia común",
        formats=("standard_2014",),
        entry="level",
        exit=None,
    ),
    Spec(
        "elements_2021_nivel",
        "solo elements_2021 (Soto vs. post); solo nivel en la salida, tendencia común",
        formats=("elements_2021",),
        entry=None,
        exit="level",
    ),
    Spec(
        "elements_2021_tendencia_post",
        "solo elements_2021; Soto como nivel plano y tendencia propia después de la salida "
        "(¿escalón o pendiente?)",
        formats=("elements_2021",),
        entry=None,
        exit="level_slope",
        pre_trend=False,
        role="exploratorio",
    ),
)


def years_between(a: date, b: date) -> float:
    return (b - a).days / 365.25


def design_matrix(
    df: Any, spec: Spec, entry: date, exit_: date, log_n_col: str
) -> tuple[Any, list[str]]:
    """Columns of the segmented regression; returns the matrix and the format dummies."""
    import pandas as pd

    t = df["meeting_date"].map(lambda d: years_between(entry, d))
    X = pd.DataFrame({"const": 1.0}, index=df.index)
    if spec.pre_trend:
        X["t"] = t
    d1 = (df["meeting_date"] >= entry).astype(float)
    d2 = (df["meeting_date"] >= exit_).astype(float)
    t2 = df["meeting_date"].map(lambda d: years_between(exit_, d))
    if spec.entry:
        X["entry_level"] = d1
        if spec.entry == "level_slope":
            X["entry_slope"] = t * d1
    if spec.exit:
        X["exit_level"] = d2
        if spec.exit == "level_slope":
            X["exit_slope"] = t2 * d2
    dummies: list[str] = []
    if spec.format_controls:
        formats = sorted(set(df["format_regime"]))
        for fmt in formats[1:]:  # first format is the reference
            col = f"format[{fmt}]"
            X[col] = (df["format_regime"] == fmt).astype(float)
            dummies.append(col)
    if spec.log_n_control:
        X["log_n_tokens"] = df[log_n_col].map(lambda n: log(n))
    for col in spec.controls:
        X[col] = df[col].astype(float)
    return X, dummies


@dataclass
class Fit:
    metric: str
    spec: Spec
    n_obs: int
    n_minutes: int
    n_by_regime: dict[str, int]
    rank_deficient: bool
    cov_type: str
    params: dict[str, float] = field(default_factory=dict)
    quantities: list[dict[str, Any]] = field(default_factory=list)


def _quantities(res: Any, names: list[str], spec: Spec) -> list[dict[str, Any]]:
    """Levels and slopes by regime as linear combinations, with 95% intervals."""
    import numpy as np

    def combo(weights: dict[str, float]) -> tuple[float, float, float, float, float]:
        r = np.zeros(len(names))
        for k, w in weights.items():
            if k in names:  # "t" is absent without a pre-trend
                r[names.index(k)] = w
        tt = res.t_test(r)
        est, se = float(np.squeeze(tt.effect)), float(np.squeeze(tt.sd))
        lo, hi = (float(x) for x in np.squeeze(tt.conf_int(alpha=0.05)))
        return est, se, lo, hi, float(np.squeeze(tt.pvalue))

    rows: list[tuple[str, str, dict[str, float]]] = []
    own_slopes = spec.entry == "level_slope"
    first = "pendiente pre" if own_slopes else "tendencia común"
    if spec.pre_trend:
        rows.append(("slope", f"{first} (por año)", {"t": 1}))
    if spec.entry:
        rows.append(
            ("level_change", "cambio de nivel en la entrada (Soto − pre)", {"entry_level": 1})
        )
        if spec.entry == "level_slope":
            rows.append(("slope", "pendiente Soto (por año)", {"t": 1, "entry_slope": 1}))
            rows.append(("slope_change", "cambio de pendiente en la entrada", {"entry_slope": 1}))
    if spec.exit:
        rows.append(
            ("level_change", "cambio de nivel en la salida (post − Soto)", {"exit_level": 1})
        )
        rows.append(
            ("contrast", "durante − después en la salida (Soto − post)", {"exit_level": -1})
        )
        if spec.exit == "level_slope":
            w = {"t": 1, "exit_slope": 1}
            if spec.entry == "level_slope":
                w["entry_slope"] = 1
            rows.append(("slope", "pendiente post (por año)", w))
            if spec.pre_trend:
                rows.append(("slope_change", "cambio de pendiente en la salida", {"exit_slope": 1}))
    out = []
    for kind, label, weights in rows:
        est, se, lo, hi, p = combo(weights)
        out.append(
            {"kind": kind, "quantity": label, "estimate": est, "se": se, "ci_low": lo,
             "ci_high": hi, "p_value": p}
        )  # fmt: skip
    return out


def segmented_regression(
    df: Any,
    metric: str,
    spec: Spec,
    entry: date,
    exit_: date,
    log_n_col: str,
    hac_maxlags: int,
    cluster: str | None = None,
) -> Fit:
    """OLS of `metric` on the segmented-regression design, HAC errors by default.

    `df` is the base sample (no transition meetings), one row per observation and
    sorted by date. With `cluster`, errors are clustered by that column instead
    (several observations per minute, e.g. segments).
    """
    import numpy as np
    import statsmodels.api as sm

    data = df if spec.formats is None else df[df["format_regime"].isin(spec.formats)]
    data = data[data[metric].notna()].sort_values("meeting_date")
    X, _ = design_matrix(data, spec, entry, exit_, log_n_col)
    X = X.loc[:, X.std(ddof=0).gt(0) | (X.columns == "const")]  # drop constant controls
    y = data[metric].astype(float)
    rank_deficient = int(np.linalg.matrix_rank(X.to_numpy())) < X.shape[1]
    model = sm.OLS(y, X)
    if cluster:
        res = model.fit(cov_type="cluster", cov_kwds={"groups": data[cluster].to_numpy()})
        cov = f"cluster({cluster})"
    else:
        res = model.fit(cov_type="HAC", cov_kwds={"maxlags": hac_maxlags})
        cov = f"HAC(maxlags={hac_maxlags})"
    names = list(X.columns)
    counts = data.drop_duplicates("minute_id")["regime"].value_counts().to_dict()
    return Fit(
        metric=metric,
        spec=spec,
        n_obs=len(data),
        n_minutes=int(data["minute_id"].nunique()),
        n_by_regime={r: int(counts.get(r, 0)) for r in BASE_REGIMES},
        rank_deficient=rank_deficient,
        cov_type=cov,
        params={k: float(v) for k, v in res.params.items()},
        quantities=_quantities(res, names, spec),
    )


# --------------------------------------------------------------------------
# Pipeline
# --------------------------------------------------------------------------

MINUTE_METRICS = {"mattr": "mattr_core_clean", "mtld": "mtld_core_clean"}
LOG_N_COL = "n_tokens_core_clean"


def _focal_dates(cfg: Config) -> tuple[date, date]:
    spells = regimes.focal_spells(cfg.focal_events())
    if len(spells) != 1 or spells[0].end is None:
        raise ValueError("Batch 1 expects exactly one completed spell of the focal member")
    return spells[0].start, spells[0].end


def load_analysis_data(cfg: Config) -> tuple[Any, Any]:
    """Minute table (metrics + labels) and segment table, both labeled."""
    import pandas as pd

    from banrep_minutas.metrics import unique_meetings

    meta = unique_meetings(pd.read_parquet(cfg.path("interim") / "minutes_meta.parquet"))
    labels = label_regimes(meta[["minute_id", "meeting_date", "attendees"]], cfg)
    processed = cfg.path("processed")
    minutes = pd.read_csv(processed / "metrics_by_minute.csv")
    minutes["meeting_date"] = pd.to_datetime(minutes["meeting_date"]).dt.date
    keep = ["minute_id", "treatment_basis", "regime", "transition", "analysis_regime",
            "in_base_sample"]  # fmt: skip
    stored = minutes[["minute_id", "regime", "transition"]]
    minutes = minutes.drop(columns=["regime", "transition", "treatment_basis"]).merge(
        labels[keep], on="minute_id", how="left", validate="one_to_one"
    )
    check = stored.merge(minutes[["minute_id", "regime", "transition"]], on="minute_id")
    if not (
        (check["regime_x"] == check["regime_y"]).all()
        and (check["transition_x"] == check["transition_y"]).all()
    ):
        raise ValueError("label_regimes disagrees with the labels written by `parse`")
    segments = pd.read_csv(processed / "segments_core.csv")
    segments = segments[segments["variant"] == "core_clean"].drop(
        columns=["regime", "transition", "meeting_date"]
    )
    segments = segments.merge(
        minutes[["minute_id", "meeting_date", "regime", "transition", "analysis_regime",
                 "in_base_sample", LOG_N_COL]],
        on="minute_id",
        how="left",
        validate="many_to_one",
    )  # fmt: skip
    return minutes, segments


@dataclass(frozen=True)
class AnalysisResult:
    identification_doc: Path
    estimates: Path
    coefficients: Path
    summary: Path
    fits: list[Fit]


def fit_all(minutes: Any, segments: Any, cfg: Config) -> list[Fit]:
    entry, exit_ = _focal_dates(cfg)
    maxlags = int(cfg.raw["analysis"]["hac_maxlags"])
    base_m = minutes[minutes["in_base_sample"]]
    base_s = segments[segments["in_base_sample"]]
    fits = []
    for spec in SPECS:
        for label, col in MINUTE_METRICS.items():
            fit = segmented_regression(base_m, col, spec, entry, exit_, LOG_N_COL, maxlags)
            fit.metric = f"{label} (minuta)"
            fits.append(fit)
        fit = segmented_regression(
            base_s, "ttr", spec, entry, exit_, LOG_N_COL, maxlags, cluster="minute_id"
        )
        fit.metric = "ttr (segmento)"
        fits.append(fit)
    return fits


def estimates_rows(fits: Sequence[Fit]) -> list[dict[str, Any]]:
    rows = []
    for f in fits:
        for q in f.quantities:
            rows.append(
                {
                    "metric": f.metric,
                    "spec": f.spec.name,
                    "role": f.spec.role,
                    **q,
                    "n_obs": f.n_obs,
                    "n_minutes": f.n_minutes,
                    **{f"n_{r}": n for r, n in f.n_by_regime.items()},
                    "cov_type": f.cov_type,
                    "rank_deficient": f.rank_deficient,
                }
            )
    return rows


def coefficient_rows(fits: Sequence[Fit]) -> list[dict[str, Any]]:
    return [
        {"metric": f.metric, "spec": f.spec.name, "term": k, "estimate": v}
        for f in fits
        for k, v in f.params.items()
    ]


def run_all(cfg: Config) -> AnalysisResult:
    """Batch 1: labels, identification table and segmented regressions."""
    import pandas as pd

    minutes, segments = load_analysis_data(cfg)
    fits = fit_all(minutes, segments, cfg)
    tables = cfg.root / cfg.raw["analysis"].get("tables_dir", "outputs/tables")
    tables.mkdir(parents=True, exist_ok=True)
    estimates = tables / "its_estimates.csv"
    pd.DataFrame(estimates_rows(fits)).to_csv(
        estimates, index=False, float_format="%.6g", lineterminator="\n"
    )
    coefficients = tables / "its_coefficients.csv"
    pd.DataFrame(coefficient_rows(fits)).to_csv(
        coefficients, index=False, float_format="%.6g", lineterminator="\n"
    )
    counts = identification_counts(minutes)
    counts.to_csv(tables / "identification_counts.csv", lineterminator="\n")
    summary = tables / "its_summary.md"
    summary.write_text(render_summary(fits), encoding="utf-8")
    doc = cfg.root / cfg.raw["analysis"].get("identification_doc", "docs/identificacion.md")
    doc.write_text(render_identification(minutes, cfg), encoding="utf-8")
    return AnalysisResult(doc, estimates, coefficients, summary, fits)


# --------------------------------------------------------------------------
# Markdown
# --------------------------------------------------------------------------


def _fmt(x: Any, digits: int = 3) -> str:
    if isinstance(x, bool):
        return "sí" if x else "no"
    if isinstance(x, float):
        return "" if isnan(x) else f"{x:.{digits}f}"
    return str(x)


def render_identification(minutes: Any, cfg: Config) -> str:
    counts = identification_counts(minutes)
    entry, exit_ = _focal_dates(cfg)
    cols = list(counts.columns)
    header = "| régimen | " + " | ".join(f"`{c}`" if c != "total" else "total" for c in cols) + " |"
    lines = [
        "# Identificación: minutas por régimen de tratamiento y de formato",
        "",
        "Generado por `banrep-minutas analyze` (D25). No se edita a mano.",
        "",
        f"- Régimen de tratamiento (`analysis.label_regimes`): asistencia donde la minuta la "
        f"lista y fechas donde no (`treatment_basis`). Entrada de {cfg.focal_member}: "
        f"{entry.isoformat()}; salida: {exit_.isoformat()}.",
        "- **transición**: la primera reunión en o después de cada fecha. Se marca y queda "
        "fuera de la muestra base; no se borra.",
        "- Régimen de formato: D21.",
        "",
        "## Minutas por régimen",
        "",
        header,
        "|" + "---|" * (len(cols) + 1),
    ]
    for idx, row in counts.iterrows():
        label = REGIME_LABELS.get(idx, idx)
        lines.append(f"| {label} | " + " | ".join(str(int(v)) for v in row) + " |")
    trans = minutes[minutes["transition"]].sort_values("meeting_date")
    lines += [
        "",
        "Reuniones de transición: "
        + "; ".join(
            f"{r.meeting_date} (`{r.format_regime}`, {REGIME_LABELS[r.regime]})"
            for r in trans.itertuples()
        )
        + ".",
        "",
        "## ¿Hay minutas de ambos lados del cambio de régimen dentro de un mismo formato?",
        "",
        "Muestra base (sin transiciones). Solo donde hay minutas de los dos lados, el efecto "
        "se puede separar del formato comparando dentro del formato.",
        "",
        "| Comparación | Formato | Lado A | Lado B | Ambos lados |",
        "|---|---|---|---|---|",
    ]
    for r in overlap_rows(minutes):
        sides = [(k, v) for k, v in r.items() if k.startswith("n_")]
        a, b = (f"{REGIME_LABELS[k[2:]]}: {v}" for k, v in sides)
        lines.append(
            f"| {r['comparison']} | `{r['format_regime']}` | {a} | {b} | "
            f"{'**sí**' if r['both_sides'] else 'no'} |"
        )
    lines += [
        "",
        "## Lectura",
        "",
        "- **Entrada:** la única comparación dentro de un formato es `standard_2014`: las "
        "minutas de antes contra las primeras minutas de Soto (de agosto de 2018 a mayo de "
        "2019).",
        "- **Salida:** la única comparación dentro de un formato es `elements_2021`: las "
        "minutas de Soto de abril a julio de 2021 contra las de después.",
        "- `short_2019` y `mixed_2020` solo tienen minutas de Soto, y `long_2012` solo de "
        "antes. Con efectos fijos de formato, esas minutas no informan el salto de nivel: "
        "lo absorbe su efecto fijo. Sí informan la tendencia dentro del régimen.",
        "- Por eso la especificación base con efectos fijos de formato se apoya, para los "
        "saltos de nivel, en las pocas minutas de Soto de `standard_2014` y `elements_2021`.",
        "",
    ]
    return "\n".join(lines)


def render_summary(fits: Sequence[Fit]) -> str:
    lines = [
        "# Regresión segmentada (Fase 5, tanda 1)",
        "",
        "Generado por `banrep-minutas analyze`. Especificación: `docs/metodologia.md` §4.2; "
        "decisiones: D25. Intervalos del 95 %. Núcleo comparable sin boilerplate. Muestra "
        "base sin reuniones de transición.",
        "",
    ]
    for spec in SPECS:
        lines += [f"## `{spec.name}` ({spec.role})", "", spec.description + ".", ""]
        lines += [
            "| Métrica | Cantidad | Estimación | IC 95 % | n (pre/Soto/post) | Errores |",
            "|---|---|---|---|---|---|",
        ]
        for f in fits:
            if f.spec.name != spec.name:
                continue
            n = "/".join(str(f.n_by_regime[r]) for r in BASE_REGIMES)
            if f.metric.startswith("ttr"):
                n += f" ({f.n_minutes} minutas, {f.n_obs} segmentos)"
            flag = " ⚠ rango deficiente" if f.rank_deficient else ""
            for q in f.quantities:
                d = 2 if f.metric.startswith("mtld") else 4
                lines.append(
                    f"| {f.metric} | {q['quantity']} | {_fmt(q['estimate'], d)} | "
                    f"[{_fmt(q['ci_low'], d)}, {_fmt(q['ci_high'], d)}] | {n} | "
                    f"{f.cov_type}{flag} |"
                )
        lines.append("")
    return "\n".join(lines)
