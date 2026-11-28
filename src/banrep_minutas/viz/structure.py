"""Figures 14-25: where the MTLD gap comes from, structure and style, content (D34).

Same contract as `descriptive`: every `plot_*` receives DataFrames (from
`viz.data.load_text_tables` and `load_term_counts`), the config and a layout, and
returns a Figure without I/O; every `alt_*` returns the alternative text computed
from the same data. Titles describe; none claims an effect of a person or a period.
The visual grammar (Soto period first, pandemic as a secondary layer) is in
`viz.style` (D40).
"""

from __future__ import annotations

import re

import matplotlib as mpl
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from banrep_minutas.config import Config
from banrep_minutas.features import fold
from banrep_minutas.terms import log_odds_dirichlet
from banrep_minutas.viz import descriptive as fd
from banrep_minutas.viz import style as st
from banrep_minutas.viz.data import BASE, TextTables

PERIODS = ("pre", "focal", "post")


def _labels(cfg: Config) -> dict[str, str]:
    return cfg.raw["viz"]["period_labels"]


def _short(cfg: Config, p: str) -> str:
    """Short period label for tight spaces ('Periodo de Soto')."""
    return st.period_label(cfg, p, short=True)


def _list_or_none(items: list[str]) -> str:
    return fd._list_es(items) if items else "ninguna"


def _comparable(df: pd.DataFrame) -> pd.DataFrame:
    """Rows of minutes outside the transition meetings (as in figures 5 and 7-9)."""
    return df[~df["transition"].astype(bool)]


def _pct(x: float, decimals: int = 1) -> str:
    return f"{st.fmt_number(100 * x, decimals)} %"


def period_median_segments(
    ax: Axes, df: pd.DataFrame, col: str, cfg: Config, decimals: int, scale: float = 1.0
) -> dict[str, float]:
    """Dashed segment at the median of every period, over that period's dates.

    Returns the medians. The number sits above the start of each segment.
    """
    out = {}
    for p in PERIODS:
        part = _comparable(df)
        part = part[(part["regime"] == p) & part[col].notna()]
        if part.empty:
            continue
        med = float(part[col].median())
        out[p] = med
        a, b = part["meeting_date"].min(), part["meeting_date"].max()
        ax.plot(
            [a, b],
            [med * scale] * 2,
            color=st.PERIOD_COLORS[p],
            linewidth=2.2 if p == "focal" else 1.5,
            linestyle=(0, (4, 2)),
            zorder=5,
            solid_capstyle="butt",
        )
        ax.annotate(
            st.fmt_number(med * scale, decimals),
            xy=(a, med * scale),
            xytext=(0, 4),
            textcoords="offset points",
            fontsize=9,
            color=st.INK,
            fontweight="semibold",
            ha="left",
            va="bottom",
            zorder=6,
            bbox={
                "boxstyle": "square,pad=0.1",
                "facecolor": st.SURFACE,
                "linewidth": 0,
                "alpha": 0.85,
            },
        )
    return out


def _period_key(cfg: Config) -> str:
    return (
        "Tramos discontinuos: mediana de cada periodo ("
        + ", ".join(st.lower_first(_short(cfg, p)) for p in PERIODS)
        + ", en azul, naranja y aguamarina)."
    )


def _medians_text(meds: dict[str, float], cfg: Config, fmt) -> str:  # noqa: ANN001
    labels = _labels(cfg)
    return ", ".join(f"{st.lower_first(labels[p])} {fmt(v)}" for p, v in meds.items())


# --------------------------------------------------------------------------
# 14. Concentration of the vocabulary
# --------------------------------------------------------------------------


def plot_concentration(t: TextTables, cfg: Config, lay: st.Layout) -> Figure:
    df = t.by_minute.sort_values("meeting_date")
    ks = cfg.raw["textstats"]["top_k"]
    window = int(cfg.raw["viz"]["rolling_meetings"])
    first, last = fd._range(df["meeting_date"])
    fig, axes = st.time_series_grid(
        cfg,
        lay,
        "Cuánto pesan las palabras más repetidas de cada minuta",
        f"Porcentaje de las palabras de cada minuta que son sus {ks[0]}, {ks[1]} o {ks[2]} "
        "palabras más frecuentes, con las funcionales (de, la, que). Más alto = texto más "
        f"repetitivo. Puntos: cada minuta; línea: mediana móvil de {window} reuniones. "
        + _period_key(cfg),
        len(ks),
        first,
        last,
    )
    n = df[f"n_tokens_{BASE}"]
    for ax, k in zip(axes, ks, strict=True):
        col = f"top{k}_share"
        st.series_with_trend(ax, df["meeting_date"], 100 * df[col], window)
        period_median_segments(ax, df, col, cfg, 1, scale=100)
        st.panel_title(
            ax, f"Las {k} palabras más frecuentes", fd._rho_note(fd._spearman(df[col], n))
        )
        ax.yaxis.set_major_formatter(st.FuncFormatter(lambda x, _p: f"{st.fmt_number(x)} %"))
    return fig


def alt_concentration(t: TextTables, cfg: Config) -> str:
    ks = cfg.raw["textstats"]["top_k"]
    parts = []
    for k in ks:
        meds = {
            p: float(g[f"top{k}_share"].median())
            for p, g in _comparable(t.by_minute).groupby("regime")
        }
        meds = {p: meds[p] for p in PERIODS if p in meds}
        parts.append(f"{k} palabras: " + _medians_text(meds, cfg, _pct))
    return (
        f"Tres paneles de series de tiempo, {fd._years(t.by_minute['meeting_date'])}, con el "
        f"porcentaje de las palabras de cada minuta que son sus {ks[0]}, {ks[1]} y {ks[2]} "
        "palabras más frecuentes, sobre el núcleo comparable sin boilerplate. Medianas por "
        "periodo: " + "; ".join(parts) + ". La concentración baja cuando la minuta es más "
        "larga. " + fd._context_sentence(cfg)
    )


# --------------------------------------------------------------------------
# 15. Vocabulary growth and hapax at a fixed number of tokens
# --------------------------------------------------------------------------


def _dot_interval(ax: Axes, fixed: pd.DataFrame, metric: str, cfg: Config, fmt) -> None:  # noqa: ANN001
    sub = fixed[fixed["metric"] == metric].set_index("period")
    ys = {p: i for i, p in enumerate(reversed(PERIODS))}
    lo, hi = sub["p05"].min(), sub["p95"].max()
    span = hi - lo
    for p in PERIODS:
        r = sub.loc[p]
        y = ys[p]
        ax.plot(
            [r["p05"], r["p95"]],
            [y, y],
            color=st.PERIOD_COLORS[p],
            linewidth=2.2,
            solid_capstyle="round",
            zorder=3,
        )
        ax.plot(
            [r["mean"]],
            [y],
            marker="o",
            markersize=9,
            color=st.PERIOD_COLORS[p],
            markeredgecolor=st.SURFACE,
            markeredgewidth=1.5,
            zorder=4,
        )
        ax.text(
            r["p95"] + span * 0.04,
            y,
            fmt(r["mean"]),
            va="center",
            ha="left",
            fontsize=10,
            fontweight="semibold",
            color=st.INK,
        )
    ax.set_yticks(list(ys.values()))
    ax.set_yticklabels([_short(cfg, p) for p in ys])
    ax.set_ylim(-0.6, len(PERIODS) - 0.4)
    ax.set_xlim(lo - span * 0.15, hi + span * 0.45)
    ax.grid(False)
    ax.grid(axis="x", color=st.GRID, linewidth=0.8)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)


def plot_vocabulary_growth(t: TextTables, cfg: Config, lay: st.Layout) -> Figure:
    n_fixed = int(t.fixed_n["n_tokens"].iloc[0])
    n_perm = int(cfg.raw["textstats"]["permutations"])
    if lay.portrait:
        nrows, ncols, hr, wr = 3, 1, [2.4, 1, 1], None
    else:
        nrows, ncols, hr, wr = 2, 2, None, [1.55, 1]
    fig, axes = st.new_figure(
        cfg,
        lay,
        "Vocabulario acumulado por periodo, a igual número de palabras",
        "Palabras distintas a medida que se leen las minutas de cada periodo, unidas en "
        f"{n_perm} órdenes aleatorios (línea: promedio; banda: 90 % de los órdenes). "
        f"{'Abajo' if lay.portrait else 'A la derecha'}, la comparación a "
        f"{st.fmt_number(n_fixed)} palabras por periodo, para que la "
        "longitud no pese en la comparación. Cada periodo se toma entero: la parte de la "
        "pandemia no se separa aquí.",
        legend=("periods",),
        nrows=nrows,
        ncols=ncols,
        height_ratios=hr,
        width_ratios=wr,
        hspace=0.55,
        wspace=0.62,
        left=0.95 if not lay.portrait else 1.75,
        right=0.45,
    )
    if lay.portrait:
        ax_curve, ax_types, ax_hapax = axes[0, 0], axes[1, 0], axes[2, 0]
        ax_curve.set_position(ax_curve.get_position().translated(-1.0 / lay.width, 0))
        pos = ax_curve.get_position()
        ax_curve.set_position([pos.x0, pos.y0, pos.width + 1.0 / lay.width, pos.height])
    else:
        gs = axes[0, 0].get_gridspec()
        for ax in axes[:, 0]:
            ax.remove()
        ax_curve = fig.add_subplot(gs[:, 0])
        ax_types, ax_hapax = axes[0, 1], axes[1, 1]
    g = t.growth
    for p in PERIODS:
        part = g[g["period"] == p]
        ax_curve.fill_between(
            part["n_tokens"],
            part["types_p05"],
            part["types_p95"],
            color=st.PERIOD_COLORS[p],
            alpha=0.22 if p == "focal" else 0.14,
            linewidth=0,
        )
        ax_curve.plot(part["n_tokens"], part["types"], color=st.PERIOD_COLORS[p],
                      linewidth=2.8 if p == "focal" else 1.8)  # fmt: skip
        last = part.iloc[-1]
        short_line = p == "focal"  # ends mid-plot: label to its right
        ax_curve.annotate(
            _short(cfg, p),
            xy=(last["n_tokens"], last["types"]),
            xytext=(8, -6) if short_line else (-4, 9),
            textcoords="offset points",
            ha="left" if short_line else "right",
            va="bottom",
            fontsize=10,
            fontweight="semibold",
            color=st.INK,
        )
    ax_curve.axvline(n_fixed, color=st.MUTED, linewidth=0.9, linestyle=(0, (1.5, 2.5)))
    ax_curve.annotate(
        f"{st.fmt_number(n_fixed)} palabras",
        xy=(n_fixed, 0.03),
        xycoords=("data", "axes fraction"),
        xytext=(5, 0),
        textcoords="offset points",
        fontsize=9,
        color=st.INK_2,
    )
    ax_curve.set_xlim(0, g["n_tokens"].max() * 1.02)
    ax_curve.set_ylim(0, g["types_p95"].max() * 1.12)
    ax_curve.xaxis.set_major_formatter(st.number_formatter())
    ax_curve.yaxis.set_major_formatter(st.number_formatter())
    ax_curve.set_xlabel("Palabras leídas (núcleo, minutas del periodo en orden aleatorio)")
    ax_curve.set_ylabel("Palabras distintas")
    st.panel_title(ax_curve, "Curva de crecimiento del vocabulario")
    _dot_interval(ax_types, t.fixed_n, "types", cfg, lambda v: st.fmt_number(v))
    st.panel_title(ax_types, f"Palabras distintas en {st.fmt_number(n_fixed)} palabras")
    ax_types.xaxis.set_major_formatter(st.number_formatter())
    _dot_interval(ax_hapax, t.fixed_n, "hapax_share", cfg, lambda v: _pct(v))
    st.panel_title(ax_hapax, "Hápax: % de palabras usadas una sola vez")
    ax_hapax.xaxis.set_major_formatter(
        st.FuncFormatter(lambda x, _p: f"{st.fmt_number(100 * x)} %")
    )
    return fig


def alt_vocabulary_growth(t: TextTables, cfg: Config) -> str:
    labels = _labels(cfg)
    fx = t.fixed_n.set_index(["period", "metric"])
    n_fixed = int(t.fixed_n["n_tokens"].iloc[0])
    types = ", ".join(
        f"{st.lower_first(labels[p])} {st.fmt_number(fx.loc[(p, 'types'), 'mean'])}"
        for p in PERIODS
    )
    hapax = ", ".join(
        f"{st.lower_first(labels[p])} {_pct(fx.loc[(p, 'hapax_share'), 'mean'])}" for p in PERIODS
    )
    return (
        "Curvas de crecimiento del vocabulario de los tres periodos (palabras distintas según "
        "las palabras leídas, con las minutas de cada periodo en orden aleatorio) y dos "
        f"gráficos de punto e intervalo a {st.fmt_number(n_fixed)} palabras por periodo, sobre "
        f"el núcleo comparable sin boilerplate. Palabras distintas a ese tamaño: {types}. "
        f"Porcentaje de hápax: {hapax}. El periodo posterior acumula más vocabulario que los "
        "otros dos a igual número de palabras."
    )


# --------------------------------------------------------------------------
# 16. Rank-frequency (Zipf) by period
# --------------------------------------------------------------------------


def rank_frequency(terms: pd.DataFrame) -> pd.DataFrame:
    """Relative frequency by rank for each period (transition minutes excluded)."""
    rows = []
    for p in PERIODS:
        counts = fd.period_counts(terms).get(p, {})
        v = np.sort(np.array(list(counts.values()), dtype=float))[::-1]
        if not len(v):
            continue
        order = sorted(counts, key=lambda w: (-counts[w], w))
        rows.append(
            pd.DataFrame(
                {"period": p, "rank": np.arange(1, len(v) + 1), "freq": v / v.sum(), "term": order}
            )
        )
    return pd.concat(rows, ignore_index=True)


def zipf_slope(rf: pd.DataFrame, period: str, max_rank: int = 1000) -> float:
    part = rf[(rf["period"] == period) & (rf["rank"] <= max_rank)]
    return float(np.polyfit(np.log10(part["rank"]), np.log10(part["freq"]), 1)[0])


def plot_rank_frequency(terms: pd.DataFrame, cfg: Config, lay: st.Layout) -> Figure:
    rf = rank_frequency(terms)
    nrows, ncols = (2, 1) if lay.portrait else (1, 2)
    fig, axes = st.new_figure(
        cfg,
        lay,
        "Frecuencia de las palabras según su rango, por periodo",
        "Cada línea ordena las palabras de un periodo de la más a la menos frecuente (rango) y "
        "muestra qué fracción de todas sus palabras es cada una, en escalas logarítmicas. "
        f"{'Arriba' if lay.portrait else 'Izquierda'}: todo el vocabulario; "
        f"{'abajo' if lay.portrait else 'derecha'}: las 30 primeras, donde están las palabras "
        "funcionales. Cada periodo se toma entero: la parte de la pandemia no se separa aquí.",
        legend=("periods",),
        nrows=nrows,
        ncols=ncols,
        hspace=0.4,
        wspace=0.22,
        left=0.95,
        right=0.45,
    )
    ax_all, ax_head = axes.ravel()
    for p in PERIODS:
        part = rf[rf["period"] == p]
        lw = 2.6 if p == "focal" else 1.7
        ax_all.plot(part["rank"], part["freq"], color=st.PERIOD_COLORS[p], linewidth=lw)
        head = part[part["rank"] <= 30]
        ax_head.plot(
            head["rank"],
            head["freq"],
            color=st.PERIOD_COLORS[p],
            linewidth=lw,
            marker="o",
            markersize=4.5,
            markeredgecolor=st.SURFACE,
            markeredgewidth=0.8,
        )
    for ax in (ax_all, ax_head):
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.grid(True, which="major", axis="both", color=st.GRID, linewidth=0.8)
        ax.set_xlabel("Rango de la palabra (1 = la más frecuente)")
        ax.xaxis.set_major_formatter(st.number_formatter())
        ax.yaxis.set_major_formatter(
            st.FuncFormatter(lambda y, _p: f"{st.fmt_number(100 * y, 2 if y < 0.001 else 1)} %")
        )
    ax_all.set_ylabel("Fracción de las palabras del periodo")
    st.panel_title(ax_all, "Todo el vocabulario")
    st.panel_title(ax_head, "Las 30 palabras más frecuentes")
    # key with the fitted slope on ranks 1-1000 (the curves overlap at their ends)
    for i, p in enumerate(PERIODS):
        y = 0.97 - 0.075 * i
        ax_all.plot(
            [0.40, 0.46],
            [y, y],
            transform=ax_all.transAxes,
            color=st.PERIOD_COLORS[p],
            linewidth=2.4,
            solid_capstyle="butt",
        )
        ax_all.text(
            0.48,
            y,
            f"{_short(cfg, p)} · pendiente {st.fmt_number(zipf_slope(rf, p), 2)}",
            transform=ax_all.transAxes,
            va="center",
            fontsize=9.5,
            color=st.INK,
        )
    top = rf[rf["rank"] <= 3]
    for _, r in top[top["period"] == "post"].iterrows():
        ax_head.annotate(
            r["term"],
            xy=(r["rank"], r["freq"]),
            xytext=(6, 4),
            textcoords="offset points",
            fontsize=9.5,
            color=st.INK_2,
        )
    return fig


def alt_rank_frequency(terms: pd.DataFrame, cfg: Config) -> str:
    labels = _labels(cfg)
    rf = rank_frequency(terms)
    parts = []
    for p in PERIODS:
        part = rf[rf["period"] == p]
        top10 = part[part["rank"] <= 10]["freq"].sum()
        parts.append(
            f"{st.lower_first(labels[p])}: {st.fmt_number(len(part))} palabras distintas, las 10 "
            f"más frecuentes suman {_pct(top10)} y la pendiente (rangos 1 a 1.000) es "
            f"{st.fmt_number(zipf_slope(rf, p), 2)}"
        )
    return (
        "Dos gráficos log-log de frecuencia relativa contra rango de las palabras del núcleo "
        "comparable sin boilerplate, una línea por periodo: todo el vocabulario y las 30 "
        "primeras. " + st.upper_first("; ".join(parts)) + ". Las tres curvas casi se superponen."
    )


# --------------------------------------------------------------------------
# 17. Contribution of each word to the MTLD gap (removal exercise)
# --------------------------------------------------------------------------


def plot_mtld_word_removal(t: TextTables, cfg: Config, lay: st.Layout) -> Figure:
    r = t.removal
    a, b = r["period_a"].iloc[0], r["period_b"].iloc[0]
    words = r[r["term"] != "*"].sort_values("contribution", ascending=False).reset_index(drop=True)
    base_a, base_b = float(r["mtld_a"].iloc[0]), float(r["mtld_b"].iloc[0])
    gap = base_a - base_b
    chunks = [words] if lay.portrait else [words.iloc[:15], words.iloc[15:]]
    fig, axes = st.new_figure(
        cfg,
        lay,
        "Qué palabras sostienen la diferencia de MTLD entre periodos",
        f"MTLD promedio: {st.fmt_number(base_a, 1)} en el {st.lower_first(_short(cfg, a))} y "
        f"{st.fmt_number(base_b, 1)} {st.lower_first(_short(cfg, b))}, una diferencia de "
        f"{st.fmt_number(gap, 1)} puntos. Cada barra es cuánto se reduce esa diferencia al "
        f"quitar la palabra de todas las minutas y recalcular MTLD, para las "
        f"{len(words)} palabras más repetidas; las barras no se suman. Entre paréntesis, la "
        "palabra "
        f"por cada 1.000 ({_short(cfg, a).lower()} / después). Ejercicio exploratorio, hecho "
        "después de ver los resultados: en la regresión con tendencia y formato, la diferencia "
        "sigue sin «de», pero deja de ser inusual frente a los placebos (D35).",
        nrows=1,
        ncols=len(chunks),
        wspace=0.55,
        left=2.0 if lay.portrait else 2.05,
        right=0.5,
    )
    xmax = max(float(words["contribution"].max()), gap) * 1.08
    xmin = min(0.0, float(words["contribution"].min())) * 1.3 - 0.4
    for ax, part in zip(axes.ravel(), chunks, strict=True):
        ys = np.arange(len(part))[::-1]
        colors = [st.SERIES if v > 0 else st.REFERENCE for v in part["contribution"]]
        slot_in = ax.get_position().height * lay.height / max(len(part), 1)
        ax.barh(
            ys,
            part["contribution"],
            height=min(0.7, 0.1 / slot_in),
            color=colors,
            linewidth=0,
            zorder=3,
        )
        ax.set_yticks(ys)
        ax.set_yticklabels(
            [
                f"{w}  ({st.fmt_number(pa, 1)} / {st.fmt_number(pb, 1)})"
                for w, pa, pb in zip(
                    part["term"], part["per_1000_a"], part["per_1000_b"], strict=True
                )
            ],
            fontsize=9.5 if lay.portrait else 10,
        )
        for y, v in zip(ys, part["contribution"], strict=True):
            ax.text(
                v + (xmax * 0.015 if v >= 0 else -xmax * 0.015),
                y,
                st.fmt_number(v, 1),
                va="center",
                ha="left" if v >= 0 else "right",
                fontsize=9,
                color=st.INK_2,
            )
        ax.axvline(0, color=st.MUTED, linewidth=0.9, zorder=2)
        ax.axvline(gap, color=st.INK_2, linewidth=0.9, linestyle=(0, (4, 2)), zorder=2)
        ax.set_xlim(xmin, xmax * 1.12)
        ax.set_ylim(-0.7, len(part) - 0.3)
        ax.tick_params(axis="y", length=0)
        ax.grid(False)
        ax.grid(axis="x", color=st.GRID, linewidth=0.8)
        ax.spines["left"].set_visible(False)
        ax.set_xlabel("Reducción de la diferencia de MTLD (puntos)")
        ax.xaxis.set_major_formatter(st.number_formatter())
        ax.annotate(
            f"diferencia total: {st.fmt_number(gap, 1)}",
            xy=(gap, len(part) - 0.3),
            xytext=(-4, 2),
            textcoords="offset points",
            ha="right",
            va="bottom",
            fontsize=9,
            color=st.INK_2,
            annotation_clip=False,
        )
    return fig


def alt_mtld_word_removal(t: TextTables, cfg: Config) -> str:
    labels = _labels(cfg)
    r = t.removal
    a, b = r["period_a"].iloc[0], r["period_b"].iloc[0]
    words = r[r["term"] != "*"].sort_values("contribution", ascending=False)
    gap = float(r["mtld_a"].iloc[0] - r["mtld_b"].iloc[0])
    top = words.head(5)
    neg = words[words["contribution"] < 0].sort_values("contribution").head(3)
    return (
        f"Gráfico de barras horizontales con las {len(words)} palabras más repetidas del "
        f"{st.lower_first(labels[a])} y {st.lower_first(labels[b])}. La diferencia "
        f"de MTLD promedio entre los dos es de {st.fmt_number(gap, 1)} puntos. Cada barra muestra "
        "cuánto se reduce esa diferencia al quitar la palabra de todas las minutas. Las que más "
        "la reducen: "
        + _list_or_none(
            [
                f"«{w}» ({st.fmt_number(v, 1)})"
                for w, v in zip(top["term"], top["contribution"], strict=True)
            ]
        )
        + ". Las que la amplían: "
        + _list_or_none(
            [
                f"«{w}» ({st.fmt_number(v, 1)})"
                for w, v in zip(neg["term"], neg["contribution"], strict=True)
            ]
        )
        + ". Las contribuciones no se suman: quitar varias palabras a la vez cambia la escala "
        "de MTLD. Es un ejercicio exploratorio, hecho después de ver los resultados. En la "
        "regresión con tendencia y formato, la diferencia del periodo de Soto frente al "
        "posterior sigue sin «de», pero deja de ser inusual frente a los placebos (D35)."
    )


# --------------------------------------------------------------------------
# 18. Minute x minute similarity (TF-IDF, cosine)
# --------------------------------------------------------------------------


def similarity_matrix(terms: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
    """Cosine similarity of TF-IDF vectors (sublinear tf, smooth idf), minutes by date."""
    from scipy.sparse import csr_matrix
    from sklearn.feature_extraction.text import TfidfTransformer

    meta = (
        terms.drop_duplicates("minute_id")
        .sort_values("meeting_date")[["minute_id", "meeting_date", "regime", "format_regime"]]
        .reset_index(drop=True)
    )
    row = {m: i for i, m in enumerate(meta["minute_id"])}
    vocab = {w: j for j, w in enumerate(sorted(terms["term"].unique()))}
    x = csr_matrix(
        (
            terms["count"].to_numpy(dtype=float),
            (terms["minute_id"].map(row).to_numpy(), terms["term"].map(vocab).to_numpy()),
        ),
        shape=(len(row), len(vocab)),
    )
    tfidf = TfidfTransformer(sublinear_tf=True, smooth_idf=True).fit_transform(x)
    return meta, (tfidf @ tfidf.T).toarray()


def block_means(meta: pd.DataFrame, sim: np.ndarray) -> pd.DataFrame:
    """Mean similarity between and within periods (diagonal excluded)."""
    out = pd.DataFrame(index=list(PERIODS), columns=list(PERIODS), dtype=float)
    for p in PERIODS:
        for q in PERIODS:
            i = np.flatnonzero(meta["regime"].to_numpy() == p)
            j = np.flatnonzero(meta["regime"].to_numpy() == q)
            block = sim[np.ix_(i, j)]
            if p == q:
                mask = ~np.eye(len(i), dtype=bool)
                out.loc[p, q] = float(block[mask].mean())
            else:
                out.loc[p, q] = float(block.mean())
    return out


def _top_bar(ax: Axes, a: float, b: float, y: float, label: str, hatch: bool) -> None:
    """Marker above the matrix from index a to b (rows `y` to `y` - 1.8), label to its right."""
    if hatch:
        ax.fill_between(
            [a, b],
            y - 1.8,
            y,
            facecolor="none",
            edgecolor=st.INK_2,
            hatch="////",
            linewidth=0,
            clip_on=False,
        )
    else:
        ax.fill_between([a, b], y - 1.8, y, color=st.ORANGE, linewidth=0, clip_on=False)
    ax.text(
        b + 1.5, y - 0.9, label, ha="left", va="center", fontsize=8.5, color=st.INK_2, clip_on=False
    )


def plot_similarity_matrix(terms: pd.DataFrame, cfg: Config, lay: st.Layout) -> Figure:
    meta, sim = similarity_matrix(terms)
    n = len(meta)
    if lay.portrait:
        nrows, ncols, hr, wr = 2, 1, [2.5, 1], None
    else:
        nrows, ncols, hr, wr = 1, 2, None, [1.25, 1]
    fig, axes = st.new_figure(
        cfg,
        lay,
        "Qué tan parecidas son las minutas entre sí",
        "Similitud de coseno entre los vectores TF-IDF de las palabras de cada par de minutas, "
        "en orden cronológico (más oscuro = más parecidas). Líneas blancas: cambios de formato. "
        "Arriba, las minutas del periodo de Soto (barra naranja) y de la pandemia (rayado).",
        legend=("soto_band", "pandemic_band"),
        nrows=nrows,
        ncols=ncols,
        height_ratios=hr,
        width_ratios=wr,
        hspace=0.32,
        wspace=0.35,
        left=0.95,
        right=0.45,
    )
    ax, ax_blocks = axes.ravel()
    ax.grid(False)
    off = sim[~np.eye(n, dtype=bool)]
    vmin, vmax = np.percentile(off, 2), np.percentile(off, 99.5)
    mesh = ax.pcolormesh(
        np.arange(n + 1),
        np.arange(n + 1),
        sim,
        cmap=st.SEQUENTIAL_CMAP,
        vmin=vmin,
        vmax=vmax,
        rasterized=True,
    )
    ax.set_aspect("equal")
    ax.set_xlim(0, n)
    ax.set_ylim(n, -11)  # rows above the matrix hold the period markers
    dates = pd.to_datetime(meta["meeting_date"])
    changes = (
        np.flatnonzero(
            meta["format_regime"].to_numpy()[1:] != meta["format_regime"].to_numpy()[:-1]
        )
        + 1
    )
    for c in changes:  # inside the matrix only, so the period markers above stay whole
        ax.plot([c, c], [0, n], color="white", linewidth=1.0)
        ax.plot([0, n], [c, c], color="white", linewidth=1.0)
    years = dates.dt.year
    step = 2
    ticks = [int(np.flatnonzero(years == y)[0]) for y in sorted(years.unique()) if y % step == 0]
    ax.set_xticks([tk + 0.5 for tk in ticks])
    ax.set_xticklabels([str(years.iloc[tk]) for tk in ticks], fontsize=9)
    ax.set_yticks([tk + 0.5 for tk in ticks])
    ax.set_yticklabels([str(years.iloc[tk]) for tk in ticks], fontsize=9)
    ax.tick_params(length=0)
    for side in ("left", "bottom"):
        ax.spines[side].set_visible(False)
    focal = np.flatnonzero(meta["regime"].to_numpy() == "focal")
    f_span = st.focal_span(cfg)
    _top_bar(
        ax,
        focal[0],
        focal[-1] + 1,
        -1.5,
        f"{_short(cfg, 'focal')} ({st.fmt_month(f_span.start)} – {st.fmt_month(f_span.end)})",
        hatch=False,
    )
    pan = st.pandemic_span(cfg)
    if pan is not None:
        inside = np.flatnonzero((dates >= pan.start).to_numpy() & (dates <= pan.end).to_numpy())
        if len(inside):
            _top_bar(ax, inside[0], inside[-1] + 1, -6.5, "Pandemia", hatch=True)
    cax = ax.inset_axes([1.03, 0.0, 0.025, 0.35])
    cb = fig.colorbar(mesh, cax=cax, orientation="vertical")
    cb.outline.set_visible(False)
    cb.ax.tick_params(labelsize=8.5, length=0)
    cb.ax.yaxis.set_major_formatter(st.number_formatter(2))
    cax.set_title("coseno", fontsize=8.5, color=st.INK_2, loc="left")

    blocks = block_means(meta, sim)
    ax_blocks.grid(False)
    ax_blocks.pcolormesh(
        np.arange(4),
        np.arange(4),
        blocks.to_numpy(dtype=float),
        cmap=st.SEQUENTIAL_CMAP,
        vmin=vmin,
        vmax=vmax,
        edgecolors=st.SURFACE,
        linewidth=3,
    )
    for i, p in enumerate(PERIODS):
        for j, q in enumerate(PERIODS):
            v = float(blocks.loc[p, q])
            ax_blocks.text(
                j + 0.5,
                i + 0.5,
                st.fmt_number(v, 2),
                ha="center",
                va="center",
                fontsize=12,
                fontweight="semibold",
                color="white" if v > vmin + 0.6 * (vmax - vmin) else st.INK,
            )
    short = {"pre": "Antes de Soto", "focal": "Soto", "post": "Después"}
    ax_blocks.set_xticks(np.arange(3) + 0.5)
    ax_blocks.set_xticklabels([short[p] for p in PERIODS], fontsize=9.5)
    ax_blocks.set_yticks(np.arange(3) + 0.5)
    ax_blocks.set_yticklabels([short[p] for p in PERIODS], fontsize=9.5)
    ax_blocks.set_ylim(3, 0)
    ax_blocks.set_aspect("equal")
    ax_blocks.tick_params(length=0)
    for side in ("left", "bottom"):
        ax_blocks.spines[side].set_visible(False)
    st.panel_title(ax_blocks, "Similitud promedio dentro y entre periodos")
    return fig


def alt_similarity_matrix(terms: pd.DataFrame, cfg: Config) -> str:
    labels = _labels(cfg)
    meta, sim = similarity_matrix(terms)
    b = block_means(meta, sim)
    within = ", ".join(
        f"{st.lower_first(labels[p])} {st.fmt_number(b.loc[p, p], 2)}" for p in PERIODS
    )
    return (
        f"Mapa de calor de {len(meta)} por {len(meta)} minutas en orden cronológico con la "
        "similitud de coseno de sus vectores TF-IDF de palabras, sobre el núcleo comparable sin "
        "boilerplate, con los cambios de formato, el periodo de Soto y la pandemia "
        f"marcados. Similitud promedio dentro de cada periodo: {within}. Entre el periodo "
        f"de Soto y el anterior: {st.fmt_number(b.loc['pre', 'focal'], 2)}; con el posterior: "
        f"{st.fmt_number(b.loc['focal', 'post'], 2)}; entre el anterior y el posterior: "
        f"{st.fmt_number(b.loc['pre', 'post'], 2)}. Los bloques siguen sobre todo los formatos."
    )


# --------------------------------------------------------------------------
# 19. Distribution of sentence length
# --------------------------------------------------------------------------


def _ridges(
    ax: Axes,
    groups: list[tuple[str, np.ndarray, str]],
    x_max: float,
    pandemic: list[np.ndarray] | None = None,
) -> None:
    """One ridge per group. `pandemic[i]`: the group's values from pandemic minutes; their
    part of the density (the mixture component, same scale) is hatched."""
    from scipy.stats import gaussian_kde

    grid = np.linspace(1, x_max, 300)
    n = len(groups)
    for i, (label, values, color) in enumerate(groups):
        base = n - 1 - i
        v = values[values <= x_max]
        kde = gaussian_kde(v, bw_method=0.25)
        raw = kde(grid)
        scale = 0.9 / raw.max()
        dens = raw * scale
        ax.fill_between(
            grid,
            base,
            base + dens,
            color=mpl.colors.to_rgba(color, 0.42 if color == st.ORANGE else 0.3),
            linewidth=0,
            zorder=2 + i,
        )
        sub = pandemic[i] if pandemic is not None else np.array([])
        sub = sub[sub <= x_max]
        if len(sub) > 5:
            part = gaussian_kde(sub, bw_method=kde.factor * np.std(v) / np.std(sub))(grid)
            part = part * len(sub) / len(v) * scale
            mpl.rcParams["hatch.linewidth"] = 0.6
            ax.fill_between(grid, base, base + part, facecolor="none",
                            edgecolor=mpl.colors.to_rgba(st.INK_2, 0.55),
                            hatch=st.PANDEMIC_PATTERN, linewidth=0, zorder=2 + i + 0.5)  # fmt: skip
        ax.plot(grid, base + dens, color=color, linewidth=1.6, zorder=2 + i)
        med = float(np.median(values))
        ax.plot(
            [med, med],
            [base, base + 0.9 * float(np.interp(med, grid, dens / 0.9))],
            color=st.INK,
            linewidth=1.2,
            zorder=10,
        )
        ax.text(
            x_max,
            base + 0.25,
            f"{label}\nmediana {st.fmt_number(med)} · {st.fmt_number(len(values))} oraciones",
            ha="right",
            va="bottom",
            fontsize=9,
            color=st.INK,
            zorder=11,
        )
    ax.set_yticks([])
    ax.set_ylim(-0.1, n + 0.1)
    ax.set_xlim(0, x_max)
    ax.grid(False)
    ax.grid(axis="x", color=st.GRID, linewidth=0.8)
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("Palabras por oración")


def plot_sentence_lengths(t: TextTables, cfg: Config, lay: st.Layout) -> Figure:
    fmt_labels = cfg.raw["viz"]["format_labels"]
    s = _comparable(t.sentences)
    x_max = float(np.percentile(s["n_tokens"], 99))
    nrows, ncols = (2, 1) if lay.portrait else (1, 2)
    fig, axes = st.new_figure(
        cfg,
        lay,
        "Cuántas palabras tiene cada oración, por periodo y por formato",
        "Distribución de la longitud de las oraciones del núcleo (densidad suavizada; línea "
        f"vertical: mediana). Se corta en el percentil 99 ({st.fmt_number(x_max)} palabras). "
        "Rayado: la parte de cada curva que aportan las oraciones de minutas de la pandemia. "
        f"Los formatos cambian dentro del periodo de Soto: el panel "
        f"{'de abajo' if lay.portrait else 'derecho'} los separa.",
        legend=("periods", "pandemic_hatch"),
        nrows=nrows,
        ncols=ncols,
        hspace=0.35,
        wspace=0.12,
        left=0.45,
        right=0.45,
    )
    ax_p, ax_f = axes.ravel()
    groups = [
        (_short(cfg, p), s.loc[s["regime"] == p, "n_tokens"].to_numpy(), st.PERIOD_COLORS[p])
        for p in PERIODS
    ]
    pan = st.pandemic_mask(s["meeting_date"], cfg)
    shares = [s.loc[(s["regime"] == p).to_numpy() & pan, "n_tokens"].to_numpy() for p in PERIODS]
    _ridges(ax_p, groups, x_max, shares)
    st.panel_title(ax_p, "Por periodo")
    order = list(dict.fromkeys(s.sort_values("meeting_date")["format_regime"]))
    fgroups = [
        (fmt_labels.get(r, r), s.loc[s["format_regime"] == r, "n_tokens"].to_numpy(), st.REFERENCE)
        for r in order
    ]
    _ridges(ax_f, fgroups, x_max)
    st.panel_title(ax_f, "Por formato de la minuta")
    return fig


def alt_sentence_lengths(t: TextTables, cfg: Config) -> str:
    labels = _labels(cfg)
    fmt_labels = cfg.raw["viz"]["format_labels"]
    s = _comparable(t.sentences)
    per = s.groupby("regime")["n_tokens"].median()
    per_f = s.groupby("format_regime")["n_tokens"].median()
    order = list(dict.fromkeys(s.sort_values("meeting_date")["format_regime"]))
    return (
        "Dos gráficos de crestas con la distribución de palabras por oración del núcleo "
        "comparable sin boilerplate, por periodo y por formato de la minuta. Medianas por "
        "periodo: "
        + ", ".join(f"{st.lower_first(labels[p])} {st.fmt_number(per[p])}" for p in PERIODS)
        + ". Medianas por formato: "
        + ", ".join(f"{fmt_labels.get(r, r).lower()} {st.fmt_number(per_f[r])}" for r in order)
        + "."
    )


# --------------------------------------------------------------------------
# 20. Novelty and similarity with earlier minutes
# --------------------------------------------------------------------------

NOVELTY_PANELS = (
    ("bigram_novelty", "Bigramas nuevos frente a las {k} minutas previas", 100, "%"),
    ("tfidf_similarity_prev", "Similitud TF-IDF con la minuta anterior", 1, ""),
)


def plot_novelty(minutes: pd.DataFrame, cfg: Config, lay: st.Layout) -> Figure:
    k = int(cfg.raw["features"]["novelty_history"])
    window = int(cfg.raw["viz"]["rolling_meetings"])
    first, last = fd._range(minutes["meeting_date"])
    fig, axes = st.time_series_grid(
        cfg,
        lay,
        "Cuánto lenguaje nuevo trae cada minuta",
        f"Arriba: porcentaje de los pares de palabras seguidas (bigramas) de cada minuta que no "
        f"aparecen en ninguna de las {k} minutas anteriores (cerca de un año). Abajo: similitud "
        f"con la minuta anterior. Línea: mediana móvil de {window} reuniones. " + _period_key(cfg),
        2,
        first,
        last,
    )
    for ax, (metric, label, scale, unit) in zip(axes, NOVELTY_PANELS, strict=True):
        col = f"{metric}_{BASE}"
        st.series_with_trend(ax, minutes["meeting_date"], scale * minutes[col], window)
        period_median_segments(ax, minutes, col, cfg, 0 if scale == 100 else 2, scale=scale)
        st.panel_title(
            ax,
            label.format(k=k),
            fd._rho_note(fd._spearman(minutes[col], minutes[f"n_tokens_{BASE}"])),
        )
        ax.yaxis.set_major_formatter(
            st.FuncFormatter(
                lambda x, _p, u=unit, d=0 if scale == 100 else 2: (
                    f"{st.fmt_number(x, d)}{' %' if u else ''}"
                )
            )
        )
    return fig


def alt_novelty(minutes: pd.DataFrame, cfg: Config) -> str:
    k = int(cfg.raw["features"]["novelty_history"])
    nov = fd._median_by_period(minutes, f"bigram_novelty_{BASE}", cfg)
    sim = fd._median_by_period(minutes, f"tfidf_similarity_prev_{BASE}", cfg)
    return (
        f"Dos paneles de series de tiempo por minuta, {fd._years(minutes['meeting_date'])}, sobre "
        f"el núcleo comparable sin boilerplate: porcentaje de bigramas que no aparecen en las {k} "
        "minutas anteriores y similitud TF-IDF con la minuta anterior. Medianas de bigramas "
        "nuevos: "
        + ", ".join(f"{st.lower_first(n)} {_pct(v, 0)}" for n, v in nov)
        + ". Medianas de similitud: "
        + ", ".join(f"{st.lower_first(n)} {st.fmt_number(v, 2)}" for n, v in sim)
        + ". "
        + fd._context_sentence(cfg)
    )


# --------------------------------------------------------------------------
# 21. Characteristic phrases (bigrams and trigrams), log-odds as in figure 5
# --------------------------------------------------------------------------


def _phrase_hidden(ngram: pd.Series, stop: frozenset[str]) -> pd.Series:
    """Phrases that start or end with a function word, or hold a roman numeral."""
    parts = ngram.str.split(" ")
    return parts.map(
        lambda ws: (
            ws[0] in stop
            or ws[-1] in stop
            or any(len(w) < 2 or bool(re.match(fd.ROMAN_NUMERAL, w)) for w in ws)
        )
    )


def distinctive_phrases(
    t: TextTables, stop: frozenset[str], cfg: Config, a: str, b: str
) -> pd.DataFrame:
    """Log-odds z of period b against a over bigrams and trigrams (figure 5's method)."""
    ng = t.ngrams
    p = cfg.raw["viz"]["log_odds"]
    counts = {
        period: g.groupby("ngram")["count"].sum().to_dict() for period, g in ng.groupby("period")
    }
    background = ng.groupby("ngram")["count"].sum().to_dict()
    res = log_odds_dirichlet(
        counts.get(b, {}), counts.get(a, {}), background, float(p["prior_scale"])
    )
    res = res.rename(columns={"count_i": f"count_{b}", "count_j": f"count_{a}"})
    res["n"] = res[f"count_{a}"] + res[f"count_{b}"]
    res["is_stopword"] = _phrase_hidden(res["term"], stop)
    pandemic = t.pandemic_words
    multi = {" ".join(w.split()) for w in pandemic}
    res["is_pandemic"] = res["term"].map(
        lambda g: any(fold(w) in pandemic for w in g.split()) or g in multi
    )
    return res.sort_values("z", ascending=False).reset_index(drop=True)


def plot_distinctive_phrases(
    t: TextTables, stop: frozenset[str], cfg: Config, lay: st.Layout
) -> Figure:
    top_n = int(cfg.raw["viz"]["log_odds"]["top_n"][lay.name])
    nrows, ncols = (2, 1) if lay.portrait else (1, 2)
    fig, axes = st.new_figure(
        cfg,
        lay,
        "Frases que distinguen cada periodo",
        "Bigramas y trigramas con mayor diferencia de frecuencia relativa entre periodos, con el "
        "mismo método de la figura 5 (log-odds con prior informativo de Dirichlet). Se ocultan "
        "las frases que empiezan o terminan en palabra funcional. Barra rayada y texto gris: "
        "frases con términos del léxico de pandemia.",
        legend=("periods", "pandemic_terms"),
        nrows=nrows,
        ncols=ncols,
        hspace=0.38,
        wspace=0.12,
        left=0.45,
        right=0.45,
    )
    tops = [
        fd._top_words(distinctive_phrases(t, stop, cfg, a, b), cfg, top_n)
        for a, b in fd.COMPARISONS
    ]
    zmax = max(float(max(u["z"].abs().max(), d["z"].abs().max())) for u, d in tops)
    for ax, (a, b), (up, down) in zip(axes.ravel(), fd.COMPARISONS, tops, strict=True):
        fd._diverging_words(ax, up, down, a, b, cfg, zmax * 2.0)
        st.panel_title(ax, f"{_short(cfg, a)} frente a {st.lower_first(_short(cfg, b))}")
    return fig


def alt_distinctive_phrases(
    t: TextTables, stop: frozenset[str], cfg: Config, lay_name: str = "wide"
) -> str:
    labels = _labels(cfg)
    top_n = int(cfg.raw["viz"]["log_odds"]["top_n"][lay_name])
    parts = []
    for a, b in fd.COMPARISONS:
        up, down = fd._top_words(distinctive_phrases(t, stop, cfg, a, b), cfg, top_n)
        parts.append(
            f"{labels[a]} frente a {st.lower_first(labels[b])}: más frecuentes en "
            f"{st.lower_first(labels[b])}: {_list_or_none(up['term'].head(4).tolist())}; más "
            f"frecuentes en {st.lower_first(labels[a])}: "
            f"{_list_or_none(down['term'].head(4).tolist())}"
        )
    return (
        f"Dos gráficos de barras divergentes con las {top_n} frases de dos o tres palabras que "
        "más distinguen cada periodo en cada dirección, con el z del log-odds con prior "
        "informativo de Dirichlet sobre el núcleo comparable sin boilerplate. Las cuatro "
        "primeras de cada lado. " + ". ".join(parts) + "."
    )


# --------------------------------------------------------------------------
# 22. Vocabulary lost and gained around the exit
# --------------------------------------------------------------------------


def vocabulary_turnover(
    terms: pd.DataFrame, cfg: Config
) -> tuple[pd.DataFrame, pd.DataFrame, int, int]:
    """Words of the last focal minutes absent afterwards, and words new afterwards.

    The window is the focal minutes from `viz.vocab_turnover.start` to the exit; "after"
    is every minute of the post period, the transition minute included, so "absent
    after" is the strictest reading. Returns (lost, gained, n_window, n_after).
    """
    v = cfg.raw["viz"]["vocab_turnover"]
    start = pd.Timestamp(v["start"])
    d = pd.to_datetime(terms["meeting_date"])
    window = terms[(terms["regime"] == "focal") & (d >= start)]
    after = terms[terms["regime"] == "post"]
    show = ~terms["is_stopword"] & fd._displayable(terms["term"], cfg)

    def summary(df: pd.DataFrame) -> pd.DataFrame:
        sub = df[show.loc[df.index]]
        out = sub.groupby("term").agg(count=("count", "sum"), n_minutes=("minute_id", "nunique"))
        out["is_pandemic"] = sub.groupby("term")["is_pandemic"].first()
        return out

    w, a = summary(window), summary(after)
    lost = w[~w.index.isin(a.index)].sort_values(["count", "n_minutes"], ascending=False)
    gained = a[~a.index.isin(w.index)].sort_values(["count", "n_minutes"], ascending=False)
    return (
        lost.reset_index(),
        gained.reset_index(),
        window["minute_id"].nunique(),
        after["minute_id"].nunique(),
    )


def plot_vocabulary_turnover(terms: pd.DataFrame, cfg: Config, lay: st.Layout) -> Figure:
    v = cfg.raw["viz"]["vocab_turnover"]
    top_n = int(v["top_n"][lay.name])
    lost, gained, n_w, n_a = vocabulary_turnover(terms, cfg)
    exit_ = st.focal_span(cfg).end
    start = pd.Timestamp(v["start"])
    nrows, ncols = (2, 1) if lay.portrait else (1, 2)
    fig, axes = st.new_figure(
        cfg,
        lay,
        "Palabras que salen y que entran al terminar el periodo de Soto",
        f"La salida es en {st.fmt_month(exit_)}. "
        f"{'Arriba' if lay.portrait else 'Izquierda'}: palabras de las {n_w} minutas de "
        f"{st.fmt_month(start)} a "
        f"{st.fmt_month(exit_ - pd.Timedelta(days=28))} que no vuelven a aparecer en ninguna de "
        f"las {n_a} minutas posteriores. {'Abajo' if lay.portrait else 'Derecha'}: palabras de "
        f"esas {n_a} minutas que no están en "
        f"las {n_w}. La base es desigual ({n_w} frente a {n_a} minutas): muchas palabras "
        '"nuevas" lo son solo porque hay más texto.',
        legend=("period:focal", "period:post", "pandemic_terms"),
        nrows=nrows,
        ncols=ncols,
        hspace=0.38,
        wspace=0.55,
        left=1.6,
        right=0.6,
    )

    def note(df: pd.DataFrame) -> str:
        once = int((df["count"] == 1).sum())
        return f"{st.fmt_number(len(df))} palabras; {st.fmt_number(once)} aparecen una vez"

    sides = (
        (
            lost.head(top_n),
            f"En las {n_w} minutas y no después",
            st.PERIOD_COLORS["focal"],
            n_w,
            note(lost),
        ),
        (
            gained.head(top_n),
            f"Después y no en las {n_w} minutas",
            st.PERIOD_COLORS["post"],
            n_a,
            note(gained),
        ),
    )
    for ax, (df, title, color, n_total, note_text) in zip(axes.ravel(), sides, strict=True):
        ys = np.arange(len(df))[::-1]
        pan = df["is_pandemic"].fillna(False).to_numpy(dtype=bool)
        slot_in = ax.get_position().height * lay.height / max(len(df), 1)
        h = min(0.66, 0.1 / slot_in)
        ax.barh(ys[~pan], df["count"][~pan], height=h, color=color, linewidth=0, zorder=3)
        if pan.any():
            ax.barh(
                ys[pan],
                df["count"][pan],
                height=h,
                color=st.SURFACE,
                edgecolor=st.REFERENCE,
                hatch="////",
                linewidth=0.6,
                zorder=3,
            )
        xmax = float(df["count"].max()) if len(df) else 1.0
        for y, (_, r) in zip(ys, df.iterrows(), strict=True):
            ax.text(
                r["count"] + xmax * 0.02,
                y,
                f"{r['count']} · en {r['n_minutes']} de {n_total} minutas",
                va="center",
                ha="left",
                fontsize=9,
                color=st.INK_2,
            )
        ax.set_yticks(ys)
        ax.set_yticklabels(df["term"], fontsize=10)
        for lbl, p in zip(ax.get_yticklabels(), pan, strict=True):
            if p:
                lbl.set_color(st.MUTED)
        ax.set_xlim(0, xmax * 1.7)
        ax.set_ylim(-0.7, max(len(df), 1) - 0.3)
        ax.tick_params(axis="y", length=0)
        ax.grid(False)
        ax.grid(axis="x", color=st.GRID, linewidth=0.8)
        ax.spines["left"].set_visible(False)
        ax.set_xlabel(f"Apariciones ({note_text})")
        ax.xaxis.set_major_locator(mpl.ticker.MaxNLocator(integer=True))
        ax.xaxis.set_major_formatter(st.number_formatter())
        st.panel_title(ax, title)
    return fig


def alt_vocabulary_turnover(terms: pd.DataFrame, cfg: Config, lay_name: str = "wide") -> str:
    top_n = int(cfg.raw["viz"]["vocab_turnover"]["top_n"][lay_name])
    lost, gained, n_w, n_a = vocabulary_turnover(terms, cfg)

    def items(df: pd.DataFrame) -> str:
        return _list_or_none([f"{r.term} ({r.count})" for r in df.head(6).itertuples()])

    return (
        f"Dos gráficos de barras horizontales con las {top_n} palabras de contenido más "
        "frecuentes que aparecen de un solo lado del fin del periodo de Soto, sobre "
        f"el núcleo comparable sin boilerplate. En las {n_w} últimas minutas del periodo y en "
        f"ninguna de las {n_a} posteriores ({len(lost)} palabras): {items(lost)}. En las "
        f"posteriores y no en esas {n_w} ({len(gained)} palabras): {items(gained)}. La base es "
        "desigual: hay muchas más minutas después."
    )


# --------------------------------------------------------------------------
# 23. Trajectory of selected words (small multiples)
# --------------------------------------------------------------------------


def word_rates(terms: pd.DataFrame, words: list[str]) -> pd.DataFrame:
    """Rate per 1,000 words of the core, per minute, for each word (zeros included)."""
    totals = terms.groupby("minute_id")["count"].sum()
    meta = terms.drop_duplicates("minute_id").set_index("minute_id")[
        ["meeting_date", "regime", "transition"]
    ]
    sub = terms[terms["term"].isin(words)].pivot_table(
        index="minute_id", columns="term", values="count", aggfunc="sum", fill_value=0
    )
    sub = sub.reindex(index=totals.index, columns=words, fill_value=0)
    rates = sub.div(totals, axis=0) * 1000
    return meta.join(rates).sort_values("meeting_date").reset_index()


def plot_word_trajectories(terms: pd.DataFrame, cfg: Config, lay: st.Layout) -> Figure:
    words = list(cfg.raw["viz"]["words_over_time"])
    window = int(cfg.raw["viz"]["rolling_meetings"])
    rates = word_rates(terms, words)
    pandemic = set(terms.loc[terms["is_pandemic"], "term"]) if "is_pandemic" in terms else set()
    nrows, ncols = (4, 3) if lay.portrait else (3, 4)
    p = st.pandemic_span(cfg)
    fig, axes = st.new_figure(
        cfg,
        lay,
        "Doce palabras a lo largo del tiempo",
        "Frecuencia por cada 1.000 palabras del núcleo de cada minuta (puntos) y su mediana móvil "
        f"de {window} reuniones (línea). Cada panel tiene su propia escala.",
        legend=st.SERIES_LEGEND if p is not None else ("soto_band", "format_line"),
        nrows=nrows,
        ncols=ncols,
        hspace=0.62,
        wspace=0.28,
        left=0.6,
        right=0.4,
    )
    first, last = fd._range(rates["meeting_date"])
    spans = st.format_spans(cfg, first, last)
    for ax, w in zip(axes.ravel(), words, strict=True):
        st.shade_focal(ax, cfg)
        st.shade_pandemic(ax, cfg)
        st.mark_format_changes(ax, spans)
        st.series_with_trend(ax, rates["meeting_date"], rates[w], window)
        ticks = [pd.Timestamp(y, 1, 1) for y in (2014, 2018, 2022, 2026)]
        ax.set_xticks(ticks)
        ax.set_xticklabels([str(t.year) for t in ticks], fontsize=9)
        ax.set_xlim(first - pd.Timedelta(days=60), last + pd.Timedelta(days=60))
        ax.set_ylim(0, max(1.0, float(rates[w].quantile(0.98)) * 1.15))
        ax.tick_params(axis="y", labelsize=9)
        ax.yaxis.set_major_formatter(st.number_formatter())
        mark = " (léxico de pandemia)" if w in pandemic else ""
        st.panel_title(ax, w + mark)
    return fig


def alt_word_trajectories(terms: pd.DataFrame, cfg: Config) -> str:
    words = list(cfg.raw["viz"]["words_over_time"])
    rates = _comparable(word_rates(terms, words))
    labels = _labels(cfg)
    parts = []
    for w in words:
        med = rates.groupby("regime")[w].mean()
        parts.append(
            f"{w}: " + ", ".join(f"{st.fmt_number(med[p], 1)}" for p in PERIODS if p in med)
        )
    return (
        "Doce paneles pequeños con la frecuencia por cada 1.000 palabras de "
        f"{_list_or_none(words)} "
        "en cada minuta, sobre el núcleo comparable sin boilerplate, con una mediana móvil. "
        "Promedio por periodo ("
        + ", ".join(st.lower_first(labels[p]) for p in PERIODS)
        + "): "
        + "; ".join(parts)
        + ". "
        + fd._context_sentence(cfg)
    )


# --------------------------------------------------------------------------
# 24. How positions are reported
# --------------------------------------------------------------------------


def position_matrix(t: TextTables, cfg: Config) -> pd.DataFrame:
    """Counts per minute and category, every minute present (zeros included)."""
    cats = list(cfg.raw["viz"]["position_labels"])
    minutes = t.by_minute[["minute_id", "meeting_date", "regime", "transition"]]
    counts = t.positions.pivot_table(
        index="minute_id", columns="category", values="count", aggfunc="sum", fill_value=0
    )
    counts = counts.reindex(index=minutes["minute_id"], columns=cats, fill_value=0)
    return minutes.set_index("minute_id").join(counts).reset_index().sort_values("meeting_date")


def plot_positions(t: TextTables, cfg: Config, lay: st.Layout) -> Figure:
    labels = cfg.raw["viz"]["position_labels"]
    m = position_matrix(t, cfg)
    first, last = fd._range(m["meeting_date"])
    fig, (ax,) = st.time_series_grid(
        cfg,
        lay,
        "Cómo cuentan las minutas las posiciones de la Junta",
        "Cada círculo es una minuta; su área, cuántas veces usa expresiones de cada tipo "
        '("por unanimidad", "la mayoría de los miembros", "algunos directores", "un '
        'codirector", "cuatro miembros", "votaron"). El recuento de expresiones como '
        '"algunos miembros" o "la mayoría" también refleja el cambio de plantilla en cómo se '
        "reporta el voto, no solo el matiz del debate. Cuenta el núcleo, que incluye la "
        "oración del voto (D39); el conteo sobre el texto completo está en la figura 29.",
        1,
        first,
        last,
        right=0.45,
        left=2.0 if lay.portrait else 2.1,
    )
    cats = list(labels)
    ys = {c: len(cats) - 1 - i for i, c in enumerate(cats)}
    vmax = float(m[cats].to_numpy().max()) or 1.0
    for c in cats:
        nz = m[m[c] > 0]
        ax.scatter(
            nz["meeting_date"],
            [ys[c]] * len(nz),
            s=nz[c] / vmax * 260 + 12,
            color=mpl.colors.to_rgba(st.SERIES, 0.55),
            edgecolor=st.SURFACE,
            linewidth=0.8,
            zorder=4,
        )
        zero = m[m[c] == 0]
        ax.scatter(zero["meeting_date"], [ys[c]] * len(zero), s=4, color=st.GRID, zorder=3)
    ax.set_yticks(list(ys.values()))
    ax.set_yticklabels([labels[c] for c in cats])
    ax.set_ylim(-0.7, len(cats) - 0.3)
    ax.grid(False)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    # size key
    for k in (1, 3, int(vmax)):
        ax.scatter(
            [], [], s=k / vmax * 260 + 12, color=mpl.colors.to_rgba(st.SERIES, 0.55), label=f"{k}"
        )
    leg = ax.legend(
        title="Veces por minuta",
        loc="lower right",
        bbox_to_anchor=(1.0, 1.0),
        ncol=3,
        fontsize=9,
        title_fontsize=9,
        frameon=False,
        borderaxespad=0.2,
        columnspacing=1.0,
        handletextpad=0.3,
    )
    leg._legend_box.align = "left"
    leg.set_zorder(20)
    return fig


def alt_positions(t: TextTables, cfg: Config) -> str:
    labels = cfg.raw["viz"]["position_labels"]
    m = _comparable(position_matrix(t, cfg))
    period_labels = _labels(cfg)
    parts = []
    for c, name in labels.items():
        share = m.groupby("regime")[c].apply(lambda s: (s > 0).mean())
        parts.append(
            f"{name.lower()}: " + ", ".join(f"{_pct(share[p], 0)}" for p in PERIODS if p in share)
        )
    return (
        "Gráfico de círculos en el tiempo: una fila por tipo de expresión con la que las minutas "
        "reportan posiciones de la Junta (unanimidad, mayoría, grupos sin número, un miembro, "
        "número explícito de miembros, votación) y un círculo por minuta con área proporcional a "
        "las veces que la usa, sobre el núcleo comparable sin boilerplate. Porcentaje de minutas "
        "que usan cada tipo, en este orden: "
        + ", ".join(st.lower_first(period_labels[p]) for p in PERIODS)
        + ". "
        + st.upper_first("; ".join(parts))
        + ". El recuento de expresiones como «algunos miembros» o «la mayoría» también refleja "
        "el cambio de plantilla en cómo se reporta el voto, no solo el matiz del debate. "
        "Cuenta el núcleo, que desde D39 incluye la oración de la decisión o del voto que en "
        "2020 y 2021 había quedado en el contexto; el conteo sobre el texto completo, que "
        "incluye el resumen inicial, está en la figura 29. El léxico es preliminar y está sin "
        "revisar. " + fd._context_sentence(cfg)
    )


# --------------------------------------------------------------------------
# 25. How much text is behind each comparison
# --------------------------------------------------------------------------


def base_counts(minutes: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    """Minutes and core tokens by period and format (transition minutes apart), with the
    part that falls in the pandemic window (`minutes_pandemic`, `tokens_pandemic`)."""
    df = minutes.copy()
    df["group"] = np.where(df["transition"].astype(bool), "transition", df["regime"])
    pan = st.pandemic_mask(df["meeting_date"], cfg)
    df["pan_minute"] = pan.astype(int)
    df["pan_tokens"] = np.where(pan, df[f"n_tokens_{BASE}"], 0)
    out = (
        df.groupby(["group", "format_regime"], sort=False)
        .agg(
            minutes=("minute_id", "size"),
            tokens=(f"n_tokens_{BASE}", "sum"),
            minutes_pandemic=("pan_minute", "sum"),
            tokens_pandemic=("pan_tokens", "sum"),
            first=("meeting_date", "min"),
        )
        .reset_index()
        .sort_values("first")
    )
    order = {"pre": 0, "focal": 1, "post": 2, "transition": 3}
    return out.sort_values(
        ["group", "first"], key=lambda s: s.map(order) if s.name == "group" else s
    ).reset_index(drop=True)


def plot_base_counts(minutes: pd.DataFrame, cfg: Config, lay: st.Layout) -> Figure:
    fmt_labels = cfg.raw["viz"]["format_labels"]
    b = base_counts(minutes, cfg)
    main = b[b["group"] != "transition"].reset_index(drop=True)
    n_trans = int(b.loc[b["group"] == "transition", "minutes"].sum())
    nrows, ncols = (2, 1) if lay.portrait else (1, 2)
    fig, axes = st.new_figure(
        cfg,
        lay,
        "Cuánto texto hay detrás de cada comparación",
        "Número de minutas y de palabras del núcleo por periodo y formato. El periodo de Soto "
        "mezcla cuatro formatos con pocas minutas cada uno; el posterior tiene un solo formato. "
        "La parte rayada de cada barra son las minutas de la pandemia. Fuera de las barras: "
        f"{n_trans} minutas de transición (la primera de cada periodo), que las comparaciones "
        "excluyen.",
        legend=("periods", "pandemic_hatch"),
        nrows=nrows,
        ncols=ncols,
        wspace=0.12,
        hspace=0.4,
        left=2.6 if lay.portrait else 2.75,
        right=0.5,
    )
    ys = np.arange(len(main))[::-1]
    for ax, col, title in zip(
        axes.ravel(), ("minutes", "tokens"), ("Minutas", "Palabras del núcleo"), strict=True
    ):
        colors = [st.PERIOD_COLORS[g] for g in main["group"]]
        slot_in = ax.get_position().height * lay.height / len(main)
        h = min(0.68, 0.11 / slot_in)
        ax.barh(ys, main[col], height=h, color=colors, linewidth=0, zorder=3)
        # pandemic part of each bar: the minutes of the window come last in every group
        pan = main[f"{col}_pandemic"].to_numpy(dtype=float)
        st.hatch_bar(ax, ys, pan, left=main[col].to_numpy(dtype=float) - pan, height=h)
        xmax = float(main[col].max())
        for y, v in zip(ys, main[col], strict=True):
            ax.text(
                v + xmax * 0.015,
                y,
                st.fmt_number(v),
                va="center",
                ha="left",
                fontsize=10,
                color=st.INK,
            )
        ax.set_xlim(0, xmax * 1.18)
        ax.set_ylim(-0.7, len(main) - 0.3)
        ax.grid(False)
        ax.grid(axis="x", color=st.GRID, linewidth=0.8)
        ax.spines["left"].set_visible(False)
        ax.tick_params(axis="y", length=0)
        ax.xaxis.set_major_formatter(st.number_formatter())
        st.panel_title(ax, title)
        if ax is axes.ravel()[0] or lay.portrait:
            ax.set_yticks(ys)
            ax.set_yticklabels(
                [
                    f"{_short(cfg, g)} · {fmt_labels.get(f, f).lower()}"
                    for g, f in zip(main["group"], main["format_regime"], strict=True)
                ],
                fontsize=10,
            )
        else:
            ax.set_yticks([])
    return fig


def alt_base_counts(minutes: pd.DataFrame, cfg: Config) -> str:
    labels = _labels(cfg)
    fmt_labels = cfg.raw["viz"]["format_labels"]
    b = base_counts(minutes, cfg)
    main = b[b["group"] != "transition"]
    parts = [
        f"{st.lower_first(labels[r.group])}, formato "
        f"{fmt_labels.get(r.format_regime, r.format_regime).lower()}: "
        f"{r.minutes} minutas y {st.fmt_number(r.tokens)} palabras"
        + (f" ({r.minutes_pandemic} minutas en la pandemia)" if r.minutes_pandemic else "")
        for r in main.itertuples()
    ]
    n_trans = int(b.loc[b["group"] == "transition", "minutes"].sum())
    return (
        "Dos gráficos de barras horizontales con el número de minutas y de palabras del núcleo "
        "comparable sin boilerplate por periodo y formato: " + "; ".join(parts) + f". Además, "
        f"{n_trans} minutas de transición quedan fuera de las comparaciones."
    )
