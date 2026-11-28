"""Batch A figures: descriptive, independent of Phase 5 (docs/figuras.md).

Every `plot_*` receives DataFrames from `viz.data` plus the config and a layout, and
returns a matplotlib Figure. No I/O. Every `alt_*` returns the alternative text of
the same figure, computed from the same data so it states what the figure shows.

Every figure turns around the period of Carolina Soto on the Board, with the pandemic
as a secondary layer (D40, `viz.style`). Titles and subtitles describe; they never
claim an effect of a person: the minutes are collective texts.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from banrep_minutas.config import Config
from banrep_minutas.terms import log_odds_dirichlet
from banrep_minutas.viz import style as st
from banrep_minutas.viz.data import BASE

# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------


def _range(dates: pd.Series) -> tuple[pd.Timestamp, pd.Timestamp]:
    return pd.Timestamp(dates.min()), pd.Timestamp(dates.max())


def _years(dates: pd.Series) -> str:
    first, last = _range(dates)
    return f"{first.year}–{last.year}"


def _spearman(x: pd.Series, y: pd.Series) -> float:
    ok = x.notna() & y.notna()
    return float(x[ok].rank().corr(y[ok].rank()))


def _rho_note(rho: float) -> str:
    return f"correlación con la longitud: ρ = {st.fmt_number(rho, 2)}"


def _median_by_format(df: pd.DataFrame, col: str, cfg: Config) -> list[tuple[str, float]]:
    labels = cfg.raw["viz"]["format_labels"]
    order = df.drop_duplicates("format_regime")["format_regime"]
    med = df.groupby("format_regime")[col].median()
    return [(labels.get(r, r), float(med[r])) for r in order]


def _median_by_period(df: pd.DataFrame, col: str, cfg: Config) -> list[tuple[str, float]]:
    labels = cfg.raw["viz"]["period_labels"]
    sub = df[~df["transition"].astype(bool)]
    med = sub.groupby("regime")[col].median()
    return [(labels[p], float(med[p])) for p in ("pre", "focal", "post") if p in med]


def _list_es(items: Sequence[str]) -> str:
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " y " + items[-1]


def _context_sentence(cfg: Config) -> str:
    f = st.focal_span(cfg)
    p = st.pandemic_span(cfg)
    pandemic = (
        f", un rayado diagonal más tenue marca la pandemia ({st.fmt_month(p.start)} a "
        f"{st.fmt_month(p.end)})"
        if p is not None
        else ""
    )
    return (
        f"Una banda naranja con bordes marca el {st.lower_first(f.label)}{pandemic} y líneas "
        "punteadas verticales marcan los cambios de formato de las minutas."
    )


# --------------------------------------------------------------------------
# 1. Length and format history
# --------------------------------------------------------------------------

LENGTH_FULL = "n_tokens_full_all"  # full minute, attendance list excluded (D23)
LENGTH_CORE = f"n_tokens_{BASE}"


def plot_length_history(minutes: pd.DataFrame, cfg: Config, lay: st.Layout) -> Figure:
    """Words per minute (full minute and comparable core), formats marked."""
    first, last = _range(minutes["meeting_date"])
    fig, (ax,) = st.time_series_grid(
        cfg,
        lay,
        "La longitud de las minutas sigue sus cambios de formato",
        "Palabras por minuta. La minuta completa (sin lista de asistentes) frente a su núcleo "
        "comparable: la discusión y la decisión de política, presentes en todos los formatos.",
        1,
        first,
        last,
        right=1.75 if lay.portrait else 2.3,
    )
    d = minutes["meeting_date"]
    core_label = "Núcleo comparable\nsin boilerplate" if lay.portrait else "Núcleo comparable"
    series = (
        (LENGTH_FULL, st.REFERENCE, "Minuta completa"),
        (LENGTH_CORE, st.SERIES, core_label),
    )
    for col, color, _label in series:
        ax.plot(d, minutes[col], color=color, linewidth=1.6, zorder=3)
        ax.plot(
            d,
            minutes[col],
            linestyle="none",
            marker="o",
            markersize=4.4,
            markerfacecolor=color,
            markeredgecolor=st.SURFACE,
            markeredgewidth=0.9,
            zorder=4,
        )
    ax.set_ylim(0, minutes[LENGTH_FULL].max() * 1.15)
    st.end_labels(
        ax,
        d.iloc[-1],
        [(float(minutes[col].iloc[-1]), label) for col, _c, label in series],
        0.1 if lay.portrait else 0.07,
    )
    ax.yaxis.set_major_formatter(st.number_formatter())
    ax.set_ylabel("Palabras por minuta")
    return fig


def alt_length_history(minutes: pd.DataFrame, cfg: Config) -> str:
    full = _median_by_format(minutes, LENGTH_FULL, cfg)
    core = _median_by_format(minutes, LENGTH_CORE, cfg)
    parts = [
        f"{name}: {st.fmt_number(f)} y {st.fmt_number(c)}"
        for (name, f), (_, c) in zip(full, core, strict=True)
    ]
    return (
        f"Gráfico de líneas de la longitud de {len(minutes)} minutas de la Junta Directiva del "
        f"Banco de la República, {_years(minutes['meeting_date'])}, en palabras por minuta: la "
        "minuta completa sin lista de asistentes y su núcleo comparable sin boilerplate. "
        "Medianas por formato (completa y núcleo): "
        + "; ".join(parts)
        + ". "
        + _context_sentence(cfg)
    )


# --------------------------------------------------------------------------
# 2. Lexical diversity
# --------------------------------------------------------------------------

LEXICAL_PANELS = (
    ("mattr", "MATTR por minuta (ventana de 100 palabras)", 3),
    ("mtld", "MTLD por minuta", 0),
    ("ttr_segment", "TTR en bloques de 100 palabras", 2),
)


def plot_lexical_diversity(series: pd.DataFrame, cfg: Config, lay: st.Layout) -> Figure:
    """MATTR, MTLD and segment TTR over time, focal period and formats marked."""
    window = int(cfg.raw["viz"]["rolling_meetings"])
    first, last = _range(series["meeting_date"])
    n_short = series[(series["unit"] == "minute") & series["value"].isna()]["minute_id"].nunique()
    short_note = (
        f" {n_short} minutas con núcleo demasiado corto quedan fuera de MATTR o MTLD."
        if n_short
        else ""
    )
    fig, axes = st.time_series_grid(
        cfg,
        lay,
        "Variedad léxica de las minutas",
        "Más alto = vocabulario más variado. Puntos: cada minuta (o cada bloque de 100 "
        f"palabras); línea: mediana móvil de {window} reuniones.{short_note}",
        3,
        first,
        last,
    )
    for ax, (metric, label, decimals) in zip(axes, LEXICAL_PANELS, strict=True):
        part = series[series["metric"] == metric].sort_values("meeting_date")
        if metric == "ttr_segment":
            ax.plot(
                part["meeting_date"],
                part["value"],
                linestyle="none",
                marker="o",
                markersize=2.6,
                markerfacecolor=st.mpl.colors.to_rgba(st.SERIES, 0.18),
                markeredgewidth=0,
                zorder=2,
            )
            per_minute = part.groupby(["meeting_date"], as_index=False).agg(
                value=("value", "mean"), n_tokens=("n_tokens", "first")
            )
            d, v = per_minute["meeting_date"], per_minute["value"]
            ax.plot(
                d.values,
                st.rolling_median(v.reset_index(drop=True), window).values,
                color=st.SERIES,
                linewidth=2.2,
                zorder=4,
            )
            rho = _spearman(per_minute["value"], per_minute["n_tokens"])
        else:
            st.series_with_trend(ax, part["meeting_date"], part["value"], window)
            rho = _spearman(part["value"], part["n_tokens"])
        st.panel_title(ax, label, _rho_note(rho))
        ax.yaxis.set_major_formatter(st.number_formatter(decimals))
    return fig


def alt_lexical_diversity(series: pd.DataFrame, minutes: pd.DataFrame, cfg: Config) -> str:
    parts = []
    names = {"mattr": "MATTR", "mtld": "MTLD", "ttr_segment": "TTR por bloque"}
    for metric, decimals in (("mattr", 3), ("mtld", 1), ("ttr_segment", 3)):
        part = series[series["metric"] == metric]
        per_minute = part.groupby("minute_id")["value"].mean()
        merged = minutes[["minute_id", "regime", "transition"]].merge(
            per_minute.rename("v"), left_on="minute_id", right_index=True
        )
        meds = _median_by_period(merged, "v", cfg)
        parts.append(
            f"{names[metric]}: "
            + ", ".join(f"{st.lower_first(n)} {st.fmt_number(m, decimals)}" for n, m in meds)
        )
    return (
        "Tres paneles de series de tiempo con la variedad léxica de las minutas, "
        f"{_years(series['meeting_date'])}: MATTR y MTLD por minuta, y TTR en bloques de 100 "
        "palabras, sobre el núcleo comparable sin boilerplate, con una mediana móvil. "
        "Medianas por periodo: " + "; ".join(parts) + ". " + _context_sentence(cfg)
    )


# --------------------------------------------------------------------------
# 3. Sentence length and readability
# --------------------------------------------------------------------------

READABILITY_PANELS = (
    ("mean_sentence_length", "Palabras por oración", 0),
    ("fernandez_huerta", "Índice de Fernández-Huerta (más alto = más fácil de leer)", 0),
)


def plot_readability(minutes: pd.DataFrame, cfg: Config, lay: st.Layout) -> Figure:
    window = int(cfg.raw["viz"]["rolling_meetings"])
    first, last = _range(minutes["meeting_date"])
    fig, axes = st.time_series_grid(
        cfg,
        lay,
        "Longitud de oración y legibilidad de las minutas",
        "Promedio de palabras por oración e índice de lectura de Fernández-Huerta por minuta. "
        f"Puntos: cada minuta; línea: mediana móvil de {window} reuniones.",
        2,
        first,
        last,
    )
    n = minutes[f"n_tokens_{BASE}"]
    for ax, (metric, label, decimals) in zip(axes, READABILITY_PANELS, strict=True):
        v = minutes[f"{metric}_{BASE}"]
        st.series_with_trend(ax, minutes["meeting_date"], v, window)
        st.panel_title(ax, label, _rho_note(_spearman(v, n)))
        ax.yaxis.set_major_formatter(st.number_formatter(decimals))
    return fig


def alt_readability(minutes: pd.DataFrame, cfg: Config) -> str:
    parts = []
    for metric, name in (
        ("mean_sentence_length", "palabras por oración"),
        ("fernandez_huerta", "Fernández-Huerta"),
    ):
        meds = _median_by_period(minutes, f"{metric}_{BASE}", cfg)
        values = ", ".join(f"{st.lower_first(n)} {st.fmt_number(m, 1)}" for n, m in meds)
        parts.append(f"{name}: {values}")
    return (
        "Dos paneles de series de tiempo por minuta, "
        f"{_years(minutes['meeting_date'])}: promedio de palabras por oración e índice de "
        "legibilidad de Fernández-Huerta (más alto es más fácil), sobre el núcleo comparable "
        "sin boilerplate. Medianas por periodo: " + "; ".join(parts) + ". " + _context_sentence(cfg)
    )


# --------------------------------------------------------------------------
# 4. Lexicon densities (pending)
# --------------------------------------------------------------------------


def plot_lexicon_densities(minutes: pd.DataFrame, cfg: Config, lay: st.Layout) -> Figure:
    """Technical, hedging and adversative densities: pending until lexicons are frozen.

    The three lexicons are still unreviewed (D24); a figure published now could change
    after the review, so it is not drawn (docs/figuras.md).
    """
    raise NotImplementedError(
        "Figure 4 waits for the lexicons to be reviewed and frozen (D24, docs/figuras.md)"
    )


# --------------------------------------------------------------------------
# 5. Distinctive words between periods (Monroe et al. 2008)
# --------------------------------------------------------------------------

COMPARISONS = (("pre", "focal"), ("focal", "post"))


def period_counts(terms: pd.DataFrame) -> dict[str, dict[str, int]]:
    """Term counts per period (pre, focal, post), transition minutes excluded."""
    sub = terms[~terms["transition"]]
    out = {}
    for period, g in sub.groupby("regime"):
        out[str(period)] = g.groupby("term")["count"].sum().to_dict()
    return out


def distinctive_words(terms: pd.DataFrame, cfg: Config, a: str, b: str) -> pd.DataFrame:
    """z-scores of period b against period a over the whole corpus as prior.

    Positive z: relatively more frequent in b. Stopwords stay in the model and are
    flagged, so the display can hide them.
    """
    p = cfg.raw["viz"]["log_odds"]
    counts = period_counts(terms)
    background = terms.groupby("term")["count"].sum().to_dict()
    res = log_odds_dirichlet(counts[b], counts[a], background, float(p["prior_scale"]))
    res = res.rename(columns={"count_i": f"count_{b}", "count_j": f"count_{a}"})
    stop = set(terms.loc[terms["is_stopword"], "term"])
    res["is_stopword"] = res["term"].isin(stop)
    flagged = terms.loc[terms["is_pandemic"], "term"] if "is_pandemic" in terms else []
    res["is_pandemic"] = res["term"].isin(set(flagged))
    res["n"] = res[f"count_{a}"] + res[f"count_{b}"]
    return res.sort_values("z", ascending=False).reset_index(drop=True)


ROMAN_NUMERAL = r"^[ivxl]+$"


def _displayable(term: pd.Series, cfg: Config) -> pd.Series:
    """Display filter: no tokens shorter than `min_length` and no roman numerals.

    Roman numerals ("iv", "v") are section numbers of some formats, not vocabulary.
    """
    min_len = int(cfg.raw["viz"]["heatmap"]["min_length"])
    return (term.str.len() >= min_len) & ~term.str.match(ROMAN_NUMERAL)


def _top_words(res: pd.DataFrame, cfg: Config, top_n: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    min_count = int(cfg.raw["viz"]["log_odds"]["min_count"])
    shown = res[~res["is_stopword"] & (res["n"] >= min_count) & _displayable(res["term"], cfg)]
    up = shown[shown["z"] > 0].nlargest(top_n, "z")
    down = shown[shown["z"] < 0].nsmallest(top_n, "z")
    return up, down


def _diverging_words(
    ax: Axes, up: pd.DataFrame, down: pd.DataFrame, a: str, b: str, cfg: Config, xmax: float
) -> None:
    short = cfg.raw["viz"]["period_short"]
    k = max(len(up), len(down))
    gap = 1.2
    y_up = np.arange(len(up))[::-1] + k + gap  # largest z on top
    y_down = np.arange(len(down))[::-1]  # most negative z at the bottom
    slot_in = ax.get_position().height * ax.figure.get_figheight() / (2 * k + gap + 1)
    height = min(0.62, 0.1 / max(slot_in, 1e-6))  # <= ~24 px at export resolution
    for frame, ys, color, side in (
        (up, y_up, st.PERIOD_COLORS[b], 1),
        (down, y_down, st.PERIOD_COLORS[a], -1),
    ):
        pandemic = (
            frame["is_pandemic"].to_numpy()
            if "is_pandemic" in frame
            else np.zeros(len(frame), dtype=bool)
        )
        # pandemic terms (D32): grey hatched bar and a mark after the word
        ax.barh(ys[~pandemic], frame["z"][~pandemic], height=height, color=color, linewidth=0,
                zorder=3)  # fmt: skip
        if pandemic.any():
            ax.barh(ys[pandemic], frame["z"][pandemic], height=height, color=st.SURFACE,
                    edgecolor=st.REFERENCE, hatch="////", linewidth=0.6, zorder=3)  # fmt: skip
        for y, (_, row), pan in zip(ys, frame.iterrows(), pandemic, strict=True):
            ax.text(
                row["z"] + side * xmax * 0.02,
                y,
                row["term"],
                ha="left" if side > 0 else "right",
                va="center",
                fontsize=10,
                color=st.MUTED if pan else st.INK,
                zorder=4,
                bbox={"boxstyle": "square,pad=0.05", "facecolor": st.SURFACE, "linewidth": 0},
            )
    for y, period, color in (
        (y_up.max() + 0.95 if len(up) else k + gap, b, st.PERIOD_COLORS[b]),
        (-1.05, a, st.PERIOD_COLORS[a]),
    ):
        x = xmax * 0.04 if period == b else -xmax * 0.04
        ax.plot([x], [y], marker="s", markersize=7, color=color, linestyle="none", clip_on=False)
        ax.text(
            x + (xmax * 0.04 if period == b else -xmax * 0.04),
            y,
            f"Más frecuentes: {st.lower_first(short[period])}",
            ha="left" if period == b else "right",
            va="center",
            fontsize=10,
            color=st.INK_2,
            fontweight="semibold",
        )
    ax.axvline(0, color=st.MUTED, linewidth=0.9, zorder=2)
    for x in (-1.96, 1.96):
        ax.axvline(x, color=st.MUTED, linewidth=0.7, linestyle=(0, (1.5, 2.5)), zorder=1)
    ax.set_xlim(-xmax, xmax)
    ax.set_ylim(-1.8, 2 * k + gap + 0.8)
    ax.set_yticks([])
    ax.grid(False)
    ax.grid(axis="x", color=st.GRID, linewidth=0.8)
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("z del log-odds (líneas punteadas: |z| = 1,96)")
    ax.xaxis.set_major_formatter(st.number_formatter())


def plot_distinctive_words(terms: pd.DataFrame, cfg: Config, lay: st.Layout) -> Figure:
    short = cfg.raw["viz"]["period_short"]
    top_n = int(cfg.raw["viz"]["log_odds"]["top_n"][lay.name])
    nrows, ncols = (2, 1) if lay.portrait else (1, 2)
    fig, axes = st.new_figure(
        cfg,
        lay,
        "Palabras que distinguen cada periodo",
        "Palabras con mayor diferencia de frecuencia relativa entre periodos: log-odds con prior "
        "informativo de Dirichlet (Monroe et al., 2008), sin palabras funcionales. El periodo "
        "de Soto incluye la pandemia: los términos de su léxico van con barra rayada y texto "
        "gris, y la figura 13 compara solo la parte anterior a la pandemia. Los cambios de "
        "formato ocurren dentro del periodo de Soto y explican parte de las diferencias.",
        legend=("periods", "pandemic_terms"),
        nrows=nrows,
        ncols=ncols,
        hspace=0.38,
        wspace=0.12,
        left=0.45,
        right=0.45,
    )
    results = [distinctive_words(terms, cfg, a, b) for a, b in COMPARISONS]
    tops = [_top_words(r, cfg, top_n) for r in results]
    zmax = max(float(max(u["z"].abs().max(), d["z"].abs().max())) for u, d in tops)
    xmax = zmax * 1.55
    for ax, (a, b), (up, down) in zip(axes.ravel(), COMPARISONS, tops, strict=True):
        _diverging_words(ax, up, down, a, b, cfg, xmax)
        st.panel_title(ax, f"{short[a]} frente a {st.lower_first(short[b])}")
    return fig


def alt_distinctive_words(terms: pd.DataFrame, cfg: Config, lay_name: str = "wide") -> str:
    labels = cfg.raw["viz"]["period_labels"]
    top_n = int(cfg.raw["viz"]["log_odds"]["top_n"][lay_name])
    parts = []
    for a, b in COMPARISONS:
        up, down = _top_words(distinctive_words(terms, cfg, a, b), cfg, top_n)
        parts.append(
            f"{labels[a]} frente a {st.lower_first(labels[b])}: más frecuentes en "
            f"{st.lower_first(labels[b])}: {_list_es(up['term'].head(5).tolist())}; "
            f"más frecuentes en {st.lower_first(labels[a])}: "
            f"{_list_es(down['term'].head(5).tolist())}"
        )
    return (
        f"Dos gráficos de barras divergentes con las {top_n} palabras que más distinguen cada "
        "periodo en cada dirección, medidas con el z del log-odds con prior informativo de "
        "Dirichlet sobre el núcleo comparable sin boilerplate. Las cinco primeras de cada lado. "
        + ". ".join(parts)
        + ". Los términos del léxico de pandemia van con barra rayada. Los cambios de formato "
        "de las minutas ocurren dentro del periodo de Soto."
    )


PRE_PANDEMIC = ("pre", "focal_pre_pandemic")


def prepandemic_terms(terms: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    """Terms with the focal minutes split at the start of the pandemic (D32).

    Focal minutes before `controls.pandemic.start` become `focal_pre_pandemic`; the
    later focal minutes become `focal_pandemic` and are not compared.
    """
    span = st.pandemic_span(cfg)
    out = terms.copy()
    focal = out["regime"] == "focal"
    before = pd.to_datetime(out["meeting_date"]) < span.start
    out.loc[focal & before, "regime"] = "focal_pre_pandemic"
    out.loc[focal & ~before, "regime"] = "focal_pandemic"
    return out


def _prepandemic_counts(terms: pd.DataFrame, cfg: Config) -> tuple[int, int]:
    sub = prepandemic_terms(terms, cfg)
    sub = sub[~sub["transition"]].drop_duplicates("minute_id")
    n = sub["regime"].value_counts()
    return int(n.get("pre", 0)), int(n.get("focal_pre_pandemic", 0))


def _prepandemic_dates(terms: pd.DataFrame, cfg: Config) -> tuple[pd.Timestamp, pd.Timestamp]:
    """First and last meeting of the Soto period before the pandemic."""
    sub = prepandemic_terms(terms, cfg)
    d = pd.to_datetime(sub.loc[sub["regime"] == "focal_pre_pandemic", "meeting_date"])
    return d.min(), d.max()


def plot_distinctive_words_prepandemic(terms: pd.DataFrame, cfg: Config, lay: st.Layout) -> Figure:
    """Figure 13 (D40): Soto before the pandemic against the period before Soto."""
    short = cfg.raw["viz"]["period_short"]
    top_n = int(cfg.raw["viz"]["log_odds"]["top_n"][lay.name])
    span = st.pandemic_span(cfg)
    n_pre, n_focal = _prepandemic_counts(terms, cfg)
    d0, d1 = _prepandemic_dates(terms, cfg)
    fig, axes = st.new_figure(
        cfg,
        lay,
        "Soto antes de la pandemia frente al periodo anterior a Soto",
        f"Palabras que distinguen las {n_focal} minutas del periodo de Soto anteriores a la "
        f"emergencia sanitaria ({st.fmt_month(d0)} a {st.fmt_month(d1)}; la emergencia empieza "
        f"en {st.fmt_month(span.start)}) de las {n_pre} minutas antes de Soto. Así el "
        "vocabulario de la pandemia no entra en la comparación. Mismo método que la figura 5 "
        "(log-odds con prior informativo de Dirichlet, sin palabras funcionales).",
        legend=("period:pre", "period:focal_pre_pandemic", "pandemic_terms"),
        nrows=1,
        ncols=1,
        left=0.45,
        right=0.45,
    )
    a, b = PRE_PANDEMIC
    res = distinctive_words(prepandemic_terms(terms, cfg), cfg, a, b)
    up, down = _top_words(res, cfg, top_n)
    xmax = float(max(up["z"].abs().max(), down["z"].abs().max())) * 1.55
    ax = axes.ravel()[0]
    _diverging_words(ax, up, down, a, b, cfg, xmax)
    st.panel_title(
        ax,
        f"{short[a]} ({n_pre} minutas) frente a {st.lower_first(short[b])} ({n_focal} minutas)",
    )
    return fig


def alt_distinctive_words_prepandemic(
    terms: pd.DataFrame, cfg: Config, lay_name: str = "wide"
) -> str:
    labels = cfg.raw["viz"]["period_labels"]
    top_n = int(cfg.raw["viz"]["log_odds"]["top_n"][lay_name])
    a, b = PRE_PANDEMIC
    up, down = _top_words(distinctive_words(prepandemic_terms(terms, cfg), cfg, a, b), cfg, top_n)
    n_pre, n_focal = _prepandemic_counts(terms, cfg)
    d0, d1 = _prepandemic_dates(terms, cfg)
    return (
        f"Gráfico de barras divergentes con las {top_n} palabras que más distinguen las "
        f"{n_focal} minutas del periodo de Soto anteriores a la pandemia ({st.fmt_month(d0)} a "
        f"{st.fmt_month(d1)}) de las {n_pre} minutas {st.lower_first(labels[a])}, con el z del "
        "log-odds con prior informativo de Dirichlet sobre el núcleo comparable sin "
        f"boilerplate. Más frecuentes en {st.lower_first(labels[b])}: "
        f"{_list_es(up['term'].head(5).tolist())}. Más frecuentes "
        f"{st.lower_first(labels[a])}: {_list_es(down['term'].head(5).tolist())}."
    )


# --------------------------------------------------------------------------
# 6. Heatmap of frequent terms by year
# --------------------------------------------------------------------------


def term_year_rates(terms: pd.DataFrame, cfg: Config, top_n: int) -> pd.DataFrame:
    """Rate per 1,000 words of the `top_n` most frequent content terms, by year.

    Rows are terms ordered by the frequency-weighted mean year of use, so terms that
    rise late appear lower. All base tokens (stopwords included) form the denominator.
    """
    t = terms.assign(year=terms["meeting_date"].dt.year)
    totals = t.groupby("year")["count"].sum()
    content = t[~t["is_stopword"] & _displayable(t["term"], cfg)]
    top = content.groupby("term")["count"].sum().nlargest(top_n).index
    counts = (
        content[content["term"].isin(top)]
        .pivot_table(index="term", columns="year", values="count", aggfunc="sum", fill_value=0)
        .reindex(columns=totals.index, fill_value=0)
    )
    rates = counts.div(totals, axis=1) * 1000
    years = rates.columns.to_numpy(dtype=float)
    centroid = (rates * years).sum(axis=1) / rates.sum(axis=1)
    return rates.loc[centroid.sort_values().index]


def year_brackets_pandemic(ax: Axes, cfg: Config, years: list[int], y: float) -> None:
    """Thin hatched bracket over the columns of the pandemic years (secondary layer)."""
    p = st.pandemic_span(cfg)
    if p is None:
        return
    cols = [i for i, yr in enumerate(years) if p.start.year <= yr <= p.end.year]
    if not cols:
        return
    st.mpl.rcParams["hatch.linewidth"] = 0.7
    ax.fill_between([cols[0] + 0.08, cols[-1] + 0.92], y - 0.13, y + 0.04, facecolor="none",
                    edgecolor=st.INK_2, hatch="////", linewidth=0, clip_on=False)  # fmt: skip


def plot_term_heatmap(terms: pd.DataFrame, cfg: Config, lay: st.Layout) -> Figure:
    top_n = int(cfg.raw["viz"]["heatmap"]["top_n"][lay.name])
    rates = term_year_rates(terms, cfg, top_n)
    rel = rates.div(rates.max(axis=1), axis=0)
    years = list(rates.columns)
    fig, axes = st.new_figure(
        cfg,
        lay,
        f"Los {top_n} términos más frecuentes, año por año",
        "Frecuencia por cada 1.000 palabras, relativa al año de mayor uso de cada término "
        "(color más oscuro = año de mayor uso). Ordenados por el año promedio de uso. 2012 y "
        "2026 están incompletos. Arriba, los años del periodo de Soto (barra naranja) y de la "
        "pandemia (rayado).",
        legend=("soto_band", "pandemic_band"),
        left=1.55 if lay.portrait else 1.75,
        right=0.45,
    )
    ax = axes[0, 0]
    ax.grid(False)
    mesh = ax.pcolormesh(
        np.arange(len(years) + 1),
        np.arange(len(rel) + 1),
        rel.to_numpy(),
        cmap=st.SEQUENTIAL_CMAP,
        vmin=0,
        vmax=1,
        edgecolors=st.SURFACE,
        linewidth=1.5,
    )
    ax.set_xticks(np.arange(len(years)) + 0.5)
    step = 2 if lay.portrait else 1
    ax.set_xticklabels([str(y) if i % step == 0 else "" for i, y in enumerate(years)])
    ax.set_yticks(np.arange(len(rel)) + 0.5)
    ax.set_yticklabels(rel.index, fontsize=10)
    ax.invert_yaxis()
    ax.tick_params(axis="both", length=0)
    for side in ("left", "bottom"):
        ax.spines[side].set_visible(False)
    # focal period as a bracket above the columns of the years it touches
    f = st.focal_span(cfg)
    cols = [i for i, y in enumerate(years) if f.start.year <= y <= f.end.year]
    if cols:
        x0, x1 = cols[0] + 0.08, cols[-1] + 0.92
        ax.plot(
            [x0, x1],
            [-0.35, -0.35],
            color=st.ORANGE,
            linewidth=2.5,
            clip_on=False,
            solid_capstyle="butt",
        )
        ax.text(
            (x0 + x1) / 2,
            -0.6,
            f.label,
            ha="center",
            va="bottom",
            fontsize=9.5,
            color=st.INK,
        )
    year_brackets_pandemic(ax, cfg, years, -0.12)
    # compact colour key at the top right (the focal label sits mid-width), labels above its ends
    key_w = 0.36 if lay.portrait else 0.24
    key_y = 1.0 + 0.3 / (ax.get_position().height * lay.height)
    cax = ax.inset_axes([1.0 - key_w, key_y, key_w, 0.014])
    cb = fig.colorbar(mesh, cax=cax, orientation="horizontal", ticks=[])
    for x, text, ha in ((0, "menos uso", "left"), (1, "año de mayor uso", "right")):
        cax.text(
            x, 1.6, text, transform=cax.transAxes, ha=ha, va="bottom", fontsize=8.5, color=st.INK_2
        )
    cb.outline.set_visible(False)
    return fig


def alt_term_heatmap(terms: pd.DataFrame, cfg: Config, lay_name: str = "wide") -> str:
    top_n = int(cfg.raw["viz"]["heatmap"]["top_n"][lay_name])
    rates = term_year_rates(terms, cfg, top_n)
    peak = rates.idxmax(axis=1)
    early = peak.index[:4].tolist()
    late = peak.index[-4:].tolist()
    return (
        f"Mapa de calor de los {top_n} términos de contenido más frecuentes del núcleo "
        f"comparable sin boilerplate (filas) por año (columnas, {rates.columns.min()}–"
        f"{rates.columns.max()}). El color es la frecuencia por cada 1.000 palabras relativa "
        "al año de mayor uso de cada término. Los términos usados sobre todo al principio: "
        f"{_list_es(early)}; los usados sobre todo al final: {_list_es(late)}. Una barra "
        f"naranja marca los años del {st.lower_first(st.focal_span(cfg).label)} y una barra "
        "rayada más fina, los de la pandemia."
    )
