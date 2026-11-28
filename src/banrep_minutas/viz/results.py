"""Figures 7-9: the Phase 5 results drawn (docs/figuras.md, batch B).

- 7: period means with bootstrap intervals, core v2 with v1 as robustness (D39).
- 8: event study around the entry and the exit (`outputs/tables/event_study.csv`).
- 9: placebo distributions with the position of the real cuts
  (`outputs/tables/placebo_draws.csv` and `placebo_summary.csv`).

Every figure shows core v2, the principal definition since D39. Figure 7 computes its
means and intervals from the processed tables (seeded bootstrap, `random_seed`); 8 and 9
only draw the tables written by `banrep-minutas rebuild`. The wording is descriptive:
the minutes are collective texts of the Board, and the comparisons are associations.
"""

from __future__ import annotations

from dataclasses import dataclass

import matplotlib as mpl
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from banrep_minutas.config import Config
from banrep_minutas.viz import style as st
from banrep_minutas.viz.data import BASE, ResultTables

PERIODS = st.PERIODS
CORE = "v2"  # principal core (D39); v1 is the robustness definition


@dataclass(frozen=True)
class Metric:
    key: str  # metric name in the Phase 5 tables
    label: str  # panel title
    decimals: int  # values in labels and alt texts
    axis_decimals: int  # tick labels


METRICS = (
    Metric("mtld (minuta)", "MTLD por minuta", 1, 0),
    Metric("mattr (minuta)", "MATTR por minuta", 3, 2),
    Metric("ttr (segmento)", "TTR por bloque de 100 palabras", 3, 2),
)
BREAKS = {  # break -> (period before, period after, panel title)
    "entrada": ("pre", "focal", "Entrada de Soto (jul-2018)"),
    "salida": ("focal", "post", "Salida de Soto (ago-2021)"),
}


def _value_axis(axis, metric: Metric) -> None:  # noqa: ANN001 (matplotlib Axis)
    """Round ticks (steps of 1, 2 or 5) with Spanish separators, no repeated labels."""
    from matplotlib.ticker import MaxNLocator

    axis.set_major_locator(MaxNLocator(nbins=5, steps=[1, 2, 5, 10]))
    axis.set_major_formatter(st.number_formatter(metric.axis_decimals))


RANDOM_NULL = "a. fechas aleatorias"
BOARD_NULL = "b'. otros cambios de la Junta (solo fechas verificadas)"


# --------------------------------------------------------------------------
# Figure 7: period means with intervals
# --------------------------------------------------------------------------


def bootstrap_mean(values: np.ndarray, reps: int, seed: int) -> tuple[float, float, float]:
    """Mean and 95 % percentile interval, resampling the values with replacement."""
    v = np.asarray(values, dtype=float)
    v = v[~np.isnan(v)]
    if len(v) == 0:
        return (float("nan"),) * 3
    rng = np.random.default_rng(seed)
    means = v[rng.integers(0, len(v), size=(reps, len(v)))].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(v.mean()), float(lo), float(hi)


def minute_values(minutes: pd.DataFrame, segments: pd.DataFrame, metric: Metric) -> pd.DataFrame:
    """One value per minute (segment TTR averaged by minute), transition minutes out."""
    m = minutes[~minutes["transition"].astype(bool)]
    if metric.key == "ttr (segmento)":
        ttr = segments.groupby("minute_id")["ttr"].mean()
        values = m["minute_id"].map(ttr)
    else:
        values = m[f"{metric.key.split()[0]}_{BASE}"]
    return pd.DataFrame({"regime": m["regime"].to_numpy(), "value": values.to_numpy()})


def period_means(
    minutes: pd.DataFrame, segments: pd.DataFrame, cfg: Config, core: str = CORE
) -> pd.DataFrame:
    """Columns: core, metric, period, n, mean, ci_low, ci_high (seeded bootstrap)."""
    reps = int(cfg.raw["analysis"]["bootstrap_reps"])
    rows = []
    for i, metric in enumerate(METRICS):
        vals = minute_values(minutes, segments, metric)
        for j, p in enumerate(PERIODS):
            v = vals.loc[vals["regime"] == p, "value"].to_numpy(dtype=float)
            mean, lo, hi = bootstrap_mean(v, reps, cfg.random_seed + 10 * i + j)
            rows.append((core, metric.key, p, int(np.isfinite(v).sum()), mean, lo, hi))
    return pd.DataFrame(
        rows, columns=["core", "metric", "period", "n", "mean", "ci_low", "ci_high"]
    )


def _means_both(
    minutes: pd.DataFrame, segments: pd.DataFrame, r: ResultTables, cfg: Config
) -> pd.DataFrame:
    return pd.concat(
        [
            period_means(minutes, segments, cfg, "v2"),
            period_means(r.v1_minutes, r.v1_segments, cfg, "v1"),
        ],
        ignore_index=True,
    )


def plot_period_means(
    minutes: pd.DataFrame, segments: pd.DataFrame, r: ResultTables, cfg: Config, lay: st.Layout
) -> Figure:
    m = _means_both(minutes, segments, r, cfg)
    reps = st.fmt_number(int(cfg.raw["analysis"]["bootstrap_reps"]))
    fig, axes = st.new_figure(
        cfg,
        lay,
        "Variedad léxica promedio en cada periodo",
        "Promedio por minuta en cada periodo e intervalo del 95 % por remuestreo de minutas "
        f"({reps} réplicas, semilla fija). Son promedios simples: no ajustan por la longitud "
        "ni por el formato, que cambian entre periodos; las comparaciones ajustadas están en "
        "las figuras 8 y 9. Cada periodo se toma entero: la parte de la pandemia no se separa.",
        nrows=len(METRICS) if lay.portrait else 1,
        ncols=1 if lay.portrait else len(METRICS),
        legend=("periods", "v1_marker"),
        left=1.0 if lay.portrait else 0.95,
        hspace=0.55,
        wspace=0.32,
    )
    for ax, metric in zip(axes.flat, METRICS, strict=True):
        sub = m[m["metric"] == metric.key]
        _means_panel(ax, sub, metric, cfg)
    return fig


def _means_panel(ax: Axes, sub: pd.DataFrame, metric: Metric, cfg: Config) -> None:
    xs = np.arange(len(PERIODS))
    v2 = sub[sub["core"] == "v2"].set_index("period").loc[list(PERIODS)]
    v1 = sub[sub["core"] == "v1"].set_index("period").loc[list(PERIODS)]
    for x, p in zip(xs, PERIODS, strict=True):
        row = v2.loc[p]
        color = st.PERIOD_COLORS[p]
        focal = p == "focal"
        ax.plot([x, x], [row["ci_low"], row["ci_high"]], color=color,
                linewidth=3.2 if focal else 2.2, alpha=st.PERIOD_ALPHA[p], zorder=3)  # fmt: skip
        ax.scatter([x], [row["mean"]], s=110 if focal else 70, color=color,
                   edgecolor=st.SURFACE, linewidth=1.0, zorder=5)  # fmt: skip
        ax.annotate(st.fmt_number(row["mean"], metric.decimals), (x, row["mean"]),
                    xytext=(-10, 0), textcoords="offset points", va="center", ha="right",
                    fontsize=9.5,
                    color=st.INK_2)  # fmt: skip
        ax.scatter([x + 0.22], [v1.loc[p, "mean"]], s=30, marker="D", facecolor=st.SURFACE,
                   edgecolor=st.REFERENCE, linewidth=1.2, zorder=4)  # fmt: skip
    ax.set_xticks(xs)
    # "Periodo de Soto" -> "Periodo\nde Soto": three labels fit side by side
    names = [st.period_label(cfg, p, short=True).replace(" de ", "\nde ", 1) for p in PERIODS]
    ax.set_xticklabels(
        [f"{name}\n{int(v2.loc[p, 'n'])} minutas" for name, p in zip(names, PERIODS, strict=True)]
    )
    ax.tick_params(axis="x", labelsize=9.5)
    ax.set_xlim(-0.5, len(PERIODS) - 0.4)
    ax.tick_params(axis="x", length=0)
    _value_axis(ax.yaxis, metric)
    st.panel_title(ax, metric.label)


def alt_period_means(
    minutes: pd.DataFrame, segments: pd.DataFrame, r: ResultTables, cfg: Config
) -> str:
    m = _means_both(minutes, segments, r, cfg)
    labels = cfg.raw["viz"]["period_labels"]
    parts = []
    for metric in METRICS:
        v2 = m[(m["metric"] == metric.key) & (m["core"] == "v2")].set_index("period")
        d = metric.decimals
        parts.append(
            f"{metric.label}: "
            + ", ".join(
                f"{st.lower_first(labels[p])} {st.fmt_number(v2.loc[p, 'mean'], d)} "
                f"(intervalo {st.fmt_number(v2.loc[p, 'ci_low'], d)} a "
                f"{st.fmt_number(v2.loc[p, 'ci_high'], d)}, {int(v2.loc[p, 'n'])} minutas)"
                for p in PERIODS
            )
        )
    return (
        "Tres paneles de puntos con intervalos, uno por métrica de variedad léxica, con el "
        "promedio por minuta de cada periodo en el núcleo v2 e intervalos del 95 % por "
        "remuestreo; un rombo gris marca el promedio con el núcleo v1. "
        + ". ".join(parts)
        + ". Son promedios sin ajustar por longitud ni formato, y las minutas de transición "
        "quedan fuera."
    )


# --------------------------------------------------------------------------
# Figure 8: event study
# --------------------------------------------------------------------------


def event_rows(r: ResultTables, metric: Metric, brk: str) -> pd.DataFrame:
    e = r.event_study
    return (
        e[(e["core_version"] == CORE) & (e["metric"] == metric.key) & (e["break"] == brk)]
        .sort_values("k")
        .reset_index(drop=True)
    )


def plot_event_study(r: ResultTables, cfg: Config, lay: st.Layout) -> Figure:
    window = int(cfg.raw["analysis"]["event_window_meetings"])
    fig, axes = st.new_figure(
        cfg,
        lay,
        "Variedad léxica reunión a reunión alrededor de la entrada y la salida de Soto",
        f"Coeficientes de un estudio de eventos: diferencia de cada reunión (k = −{window} a "
        f"{window}) frente a la previa al corte (k = −1), con controles de longitud y de formato "
        "e intervalos HAC del 95 %. Los extremos agrupan todas las minutas más lejanas. "
        "Pocas minutas por punto: se lee la forma, no cada coeficiente.",
        nrows=len(METRICS),
        ncols=len(BREAKS),
        legend=("periods", "reference_ring", "other_format", "pandemic_marker"),
        left=1.0 if lay.portrait else 0.95,
        hspace=0.6 if lay.portrait else 0.5,
        wspace=0.22,
    )
    for i, metric in enumerate(METRICS):
        for j, brk in enumerate(BREAKS):
            ax = axes[i, j]
            _event_panel(ax, event_rows(r, metric, brk), brk, metric, cfg, window)
            title = metric.label if j == 0 else None
            st.panel_title(ax, title or "", BREAKS[brk][2] if i == 0 else None)
            if i < len(METRICS) - 1:
                ax.tick_params(labelbottom=False)
            else:
                ax.set_xlabel("Reuniones desde el corte (k)")
    return fig


def _event_panel(
    ax: Axes, rows: pd.DataFrame, brk: str, metric: Metric, cfg: Config, window: int
) -> None:
    before, after, _ = BREAKS[brk]
    ax.axhline(0, color=st.MUTED, linewidth=0.8, zorder=1)
    ax.axvline(-0.5, color=st.FOCAL_EDGE, linewidth=1.1, linestyle=(0, (4, 3)), zorder=1)
    ok = rows[rows["identified"].astype(bool)]
    for _, row in ok.iterrows():
        k = int(row["k"])
        if k == -1:
            ax.scatter([k], [0], s=46, facecolor=st.SURFACE, edgecolor=st.INK, linewidth=1.2,
                       zorder=6)  # fmt: skip
            continue
        p = before if k < 0 else after
        same = bool(row["same_format_as_reference"])
        alpha = 0.95 if same else 0.4
        color = mpl.colors.to_rgba(st.PERIOD_COLORS[p], alpha)
        ax.plot([k, k], [row["ci_low"], row["ci_high"]], color=color, linewidth=1.6, zorder=3)
        hollow = row.get("pandemic_window") == "sí"
        ax.scatter([k], [row["estimate"]], s=40, facecolor=st.SURFACE if hollow else color,
                   edgecolor=color, linewidth=1.2, zorder=5)  # fmt: skip
    ax.set_xlim(-window - 0.7, window + 0.7)
    ticks = list(range(-window, window + 1, 2 if window <= 8 else 4))
    ax.set_xticks(ticks)
    ax.set_xticklabels([st.fmt_number(t) for t in ticks])
    _value_axis(ax.yaxis, metric)


def alt_event_study(r: ResultTables, cfg: Config) -> str:
    window = int(cfg.raw["analysis"]["event_window_meetings"])
    parts = []
    for metric in METRICS:
        for brk in BREAKS:
            rows = event_rows(r, metric, brk)
            rows = rows[rows["identified"].astype(bool) & (rows["k"] != -1)]
            after = rows[rows["k"] >= 0]
            before = rows[rows["k"] < 0]
            d = metric.decimals
            parts.append(
                f"{metric.label}, {brk}: coeficientes previos entre "
                f"{st.fmt_number(before['estimate'].min(), d)} y "
                f"{st.fmt_number(before['estimate'].max(), d)}; posteriores entre "
                f"{st.fmt_number(after['estimate'].min(), d)} y "
                f"{st.fmt_number(after['estimate'].max(), d)}"
            )
    return (
        "Seis paneles de estudio de eventos, tres métricas por dos cortes (entrada y salida "
        f"de Carolina Soto de la Junta), con la diferencia de cada reunión, de k = −{window} a "
        f"{window}, frente a la reunión previa al corte, e intervalos HAC del 95 %. "
        + "; ".join(parts)
        + ". Los puntos tenues son minutas en otro formato que la de referencia y los huecos "
        "caen en la pandemia. Pocas minutas por punto; las figuras describen asociaciones."
    )


# --------------------------------------------------------------------------
# Figure 9: placebo distributions
# --------------------------------------------------------------------------


def placebo_panel_data(
    r: ResultTables, metric: Metric, brk: str
) -> tuple[np.ndarray, np.ndarray, float, float]:
    """Random-date null, verified-board-change null, observed value, percentile."""
    d = r.placebo_draws
    d = d[(d["core_version"] == CORE) & (d["metric"] == metric.key)]
    null = d.loc[d["null"] == RANDOM_NULL, "estimate"].dropna().to_numpy()
    board = d.loc[d["null"] == BOARD_NULL, "estimate"].dropna().to_numpy()
    s = r.placebo_summary
    row = s[
        (s["core_version"] == CORE)
        & (s["metric"] == metric.key)
        & (s["break"] == brk)
        & (s["null"] == RANDOM_NULL)
    ].iloc[0]
    return null, board, float(row["observed"]), float(row["percentile"])


def plot_placebos(r: ResultTables, cfg: Config, lay: st.Layout) -> Figure:
    n = st.fmt_number(int(cfg.raw["analysis"]["placebo_random_dates"]))
    fig, axes = st.new_figure(
        cfg,
        lay,
        "¿Qué tan inusual es el cambio en la entrada y la salida de Soto?",
        f"Cambio de nivel entre las 8 minutas previas y las 8 posteriores a un corte, con "
        f"controles de tendencia, longitud y formato. Barras grises: {n} fechas de corte al azar "
        "entre 2012 y 2026; marcas oscuras: otros cambios de la Junta con fecha verificada; "
        "línea naranja: el corte real y su percentil. Un percentil cerca de 0 o de 100 indica "
        "un cambio poco común en la serie, no su causa.",
        nrows=len(METRICS),
        ncols=len(BREAKS),
        legend=("null_hist", "board_ticks", "observed_line"),
        left=0.9 if lay.portrait else 0.95,
        hspace=0.8 if lay.portrait else 0.75,
        wspace=0.18,
    )
    for i, metric in enumerate(METRICS):
        for j, brk in enumerate(BREAKS):
            ax = axes[i, j]
            null, board, obs, pct = placebo_panel_data(r, metric, brk)
            _placebo_panel(ax, null, board, obs, pct, metric)
            note = BREAKS[brk][2] if i == 0 else None
            st.panel_title(ax, metric.label if j == 0 else "", note)
    return fig


def _placebo_panel(
    ax: Axes, null: np.ndarray, board: np.ndarray, obs: float, pct: float, metric: Metric
) -> None:
    values = np.concatenate([null, board, [obs]])
    lo, hi = np.nanmin(values), np.nanmax(values)
    pad = (hi - lo) * 0.06 or 1.0
    bins = np.linspace(lo - pad, hi + pad, 32)
    ax.hist(null, bins=bins, color=mpl.colors.to_rgba(st.REFERENCE, 0.45), edgecolor=st.SURFACE,
            linewidth=0.5, zorder=2)  # fmt: skip
    top = ax.get_ylim()[1]
    ax.vlines(board, 0, top * 0.08, color=st.INK_2, linewidth=1.2, zorder=4)
    ax.axvline(obs, color=st.ORANGE, linewidth=2.2, zorder=5)
    ax.annotate(f"percentil {st.fmt_number(pct, 1)}", (obs, top * 0.92), xytext=(5, 0),
                textcoords="offset points", fontsize=9.5, color=st.ORANGE,
                ha="left" if obs < (lo + hi) / 2 else "right",
                fontweight="semibold", bbox={"facecolor": st.SURFACE, "edgecolor": "none",
                                             "pad": 1.0})  # fmt: skip
    ax.set_ylim(0, top)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.grid(False)
    _value_axis(ax.xaxis, metric)


def alt_placebos(r: ResultTables, cfg: Config) -> str:
    n = int(cfg.raw["analysis"]["placebo_random_dates"])
    parts = []
    for metric in METRICS:
        for brk in BREAKS:
            _, board, obs, pct = placebo_panel_data(r, metric, brk)
            parts.append(
                f"{metric.label}, {brk}: cambio observado {st.fmt_number(obs, metric.decimals)},"
                f" percentil {st.fmt_number(pct, 1)} de la distribución de fechas al azar"
            )
    return (
        "Seis histogramas, tres métricas por dos cortes (entrada y salida de Carolina Soto de "
        f"la Junta), con el cambio de nivel local en {st.fmt_number(n)} fechas de corte al azar, "
        "marcas para otros cambios de la Junta con fecha verificada y una línea en el corte "
        "real. " + "; ".join(parts) + ". Un percentil extremo dice que el cambio es poco común "
        "en la serie, no qué lo produjo."
    )
