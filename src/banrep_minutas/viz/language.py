"""Figures 26-28: paragraph embeddings, topics and parts of speech (D37).

They read the tables of `banrep-minutas nlp-tables` (data/processed/), so the
notebook and the exporter do not need PyTorch or spaCy; only the tables do. Same
visual grammar as the other figures (D40): the three periods by colour, the Soto period
highlighted, the pandemic as hollow markers or a hatch.
"""

from __future__ import annotations

from dataclasses import dataclass

import matplotlib as mpl
import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from banrep_minutas.config import Config
from banrep_minutas.viz import style as st

PERIODS = ("pre", "focal", "post")
POS_LABELS = {
    "noun": "Sustantivos", "adp": "Preposiciones", "det": "Determinantes", "adj": "Adjetivos",
    "verb": "Verbos", "pron": "Pronombres", "sconj": "Conjunciones subordinantes",
    "cconj": "Conjunciones coordinantes", "propn": "Nombres propios", "adv": "Adverbios",
    "aux": "Auxiliares", "num": "Números",
}  # fmt: skip


@dataclass
class NlpTables:
    umap: pd.DataFrame  # one row per core paragraph: x, y, topic and minute labels
    topics: pd.DataFrame
    pos: pd.DataFrame  # one row per minute with share_* columns and labels


def _labels(cfg: Config) -> dict[str, str]:
    return cfg.raw["viz"]["period_labels"]


def _comparable(df: pd.DataFrame) -> pd.DataFrame:
    return df[~df["transition"].astype(bool) & df["regime"].isin(PERIODS)]


# --------------------------------------------------------------------------
# 26. Paragraph map (UMAP)
# --------------------------------------------------------------------------


def plot_paragraph_map(t: NlpTables, cfg: Config, lay: st.Layout) -> Figure:
    u = _comparable(t.umap)
    n = u.groupby("regime").size()
    nrows, ncols = (3, 1) if lay.portrait else (1, 3)
    fig, axes = st.new_figure(
        cfg,
        lay,
        "Mapa de los párrafos según su contenido",
        "Cada punto es un párrafo del núcleo; los párrafos con contenido parecido quedan "
        "cerca. El mapa es el mismo en los tres paneles: en cada uno se resaltan los párrafos "
        "de un periodo sobre el resto en gris; los párrafos de minutas de la pandemia van "
        "huecos. Los ejes no tienen unidades (UMAP sobre embeddings de oraciones, modelo "
        "multilingüe; semilla fija).",
        legend=("periods", "pandemic_marker"),
        nrows=nrows,
        ncols=ncols,
        hspace=0.3,
        wspace=0.08,
        left=0.45,
        right=0.45,
    )
    for ax, p in zip(axes.ravel(), PERIODS, strict=True):
        ax.scatter(u["x"], u["y"], s=6, color=st.GRID, linewidth=0, zorder=2)
        sub = u[u["regime"] == p]
        pan = st.pandemic_mask(sub["meeting_date"], cfg)
        st.period_points(ax, sub["x"], sub["y"], p, pan, s=14,
                         alpha=0.85 if p == "focal" else 0.7, zorder=3)  # fmt: skip
        note = f"{int(pan.sum())} en la pandemia" if pan.any() else None
        st.panel_title(ax, f"{st.period_label(cfg, p, short=True)}: {int(n.get(p, 0))} párrafos",
                       note)  # fmt: skip
        ax.set_xticks([])
        ax.set_yticks([])
        ax.grid(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_visible(False)
    return fig


def alt_paragraph_map(t: NlpTables, cfg: Config) -> str:
    labels = _labels(cfg)
    u = _comparable(t.umap)
    n = u.groupby("regime").size()
    return (
        "Tres paneles con el mismo mapa en dos dimensiones de los párrafos del núcleo "
        "comparable, hecho con UMAP sobre embeddings de oraciones (modelo multilingüe, semilla "
        "fija). En cada panel se resaltan los párrafos de un periodo y el resto queda en gris: "
        + ", ".join(f"{st.lower_first(labels[p])}, {int(n.get(p, 0))}" for p in PERIODS)
        + " párrafos. Los párrafos de minutas de la pandemia van con marcador hueco. Los ejes "
        "no tienen unidades; la cercanía indica contenido parecido. Las minutas de transición "
        "quedan fuera."
    )


# --------------------------------------------------------------------------
# 27. Topics over time (BERTopic)
# --------------------------------------------------------------------------


def topic_year_shares(t: NlpTables) -> pd.DataFrame:
    """Share of each year's core paragraphs in each topic (rows: topics, columns: years)."""
    u = t.umap.copy()
    u["year"] = pd.to_datetime(u["meeting_date"]).dt.year
    counts = u.groupby(["topic", "year"]).size().unstack(fill_value=0)
    return 100 * counts / counts.sum(axis=0)


def _topic_label(row: pd.Series, k: int = 3) -> str:
    return ", ".join(str(row["top_words"]).split()[:k])


def plot_topics_over_time(t: NlpTables, cfg: Config, lay: st.Layout) -> Figure:
    shares = topic_year_shares(t)
    order = t.topics.set_index("topic").loc[shares.index].sort_values("n_paragraphs",
                                                                     ascending=False)  # fmt: skip
    shares = shares.loc[order.index]
    names = [_topic_label(r) for _, r in order.iterrows()]
    fig, (ax,) = st.new_figure(
        cfg,
        lay,
        "De qué hablan los párrafos de cada año",
        f"Exploratoria. Tópicos de los párrafos del núcleo (BERTopic con {len(order)} grupos y "
        "semilla fija), nombrados por sus tres palabras más características. El color es el "
        "porcentaje de los párrafos de cada año en cada tópico. Arriba, los años del periodo de "
        "Soto (barra naranja) y de la pandemia (rayado). Con 6 o 15 grupos los tópicos se "
        "juntan o se parten (D37).",
        legend=("soto_band", "pandemic_band"),
        nrows=1,
        ncols=1,
        left=3.0 if lay.portrait else 3.3,
        right=0.9,
    )
    ax = ax[0] if isinstance(ax, np.ndarray) else ax
    years = list(shares.columns)
    im = ax.imshow(shares.to_numpy(), aspect="auto", cmap=st.SEQUENTIAL_CMAP, vmin=0)
    ax.set_yticks(range(len(names)))
    ax.set_yticklabels(names)
    step = 2 if lay.portrait else 1
    ax.set_xticks(range(0, len(years), step))
    ax.set_xticklabels([str(y) for y in years[::step]])
    ax.tick_params(length=0)
    ax.grid(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_visible(False)
    span = st.focal_span(cfg)
    i0, i1 = years.index(span.start.year), years.index(span.end.year)
    ax.plot([i0 - 0.45, i1 + 0.45], [-0.95, -0.95], color=st.ORANGE, linewidth=2.5,
            solid_capstyle="butt", clip_on=False)  # fmt: skip
    pan = st.pandemic_span(cfg)
    if pan is not None:
        j0, j1 = years.index(pan.start.year), years.index(pan.end.year)
        mpl.rcParams["hatch.linewidth"] = 0.7
        ax.fill_between([j0 - 0.45, j1 + 0.45], -0.8, -0.62, facecolor="none",
                        edgecolor=st.INK_2, hatch="////", linewidth=0, clip_on=False)  # fmt: skip
    cb = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.02)
    cb.set_label("% de los párrafos del año")
    cb.outline.set_visible(False)
    return fig


def alt_topics_over_time(t: NlpTables, cfg: Config) -> str:
    shares = topic_year_shares(t)
    focal = [y for y in shares.columns if 2018 <= y <= 2021]
    other = [y for y in shares.columns if y not in focal]
    diff = shares[focal].mean(axis=1) - shares[other].mean(axis=1)
    top = t.topics.set_index("topic")
    up = diff.sort_values(ascending=False).head(2)
    return (
        f"Mapa de calor con {len(shares)} tópicos de los párrafos del núcleo (BERTopic, semilla "
        "fija) en filas y los años en columnas; el color es el porcentaje de los párrafos de "
        "cada año en cada tópico, con los años del periodo de Soto y de la pandemia marcados. "
        "Tópicos con más peso en los años del periodo de Soto (2018 a 2021) que en el resto: "
        + "; ".join(
            f"«{_topic_label(top.loc[k])}» ({st.fmt_number(v, 0)} puntos más)"
            for k, v in up.items()
        )
        + ". Figura exploratoria: los tópicos se forman de manera automática, sus nombres son "
        "sus palabras más características y cambian si se usan 6 o 15 grupos en vez de 10."
    )


# --------------------------------------------------------------------------
# 28. Parts of speech by period (spaCy)
# --------------------------------------------------------------------------


def pos_means(t: NlpTables) -> pd.DataFrame:
    p = _comparable(t.pos)
    cols = [c for c in p.columns if c.startswith("share_")]
    out = p.groupby("regime")[cols].mean().T
    out.index = [c.removeprefix("share_") for c in out.index]
    return out[[c for c in PERIODS if c in out.columns]].sort_values("pre", ascending=False)


def plot_pos(t: NlpTables, cfg: Config, lay: st.Layout) -> Figure:
    labels = _labels(cfg)
    m = pos_means(t)
    fig, (ax,) = st.new_figure(
        cfg,
        lay,
        "Categorías gramaticales de las minutas",
        "Porcentaje de las palabras del núcleo en cada categoría gramatical, promedio por "
        "minuta en cada periodo (spaCy, modelo es_core_news_md). Las diferencias son de uno o "
        "dos puntos: la gramática de las minutas cambia poco entre periodos. Cada periodo se "
        "toma entero: la parte de la pandemia no se separa aquí.",
        legend=("periods",),
        nrows=1,
        ncols=1,
        left=2.6 if lay.portrait else 2.9,
        right=0.5,
    )
    ax = ax[0] if isinstance(ax, np.ndarray) else ax
    ys = np.arange(len(m))[::-1]
    for y, (_, row) in zip(ys, m.iterrows(), strict=True):
        ax.plot([row.min(), row.max()], [y, y], color=st.GRID, linewidth=2, zorder=2)
    offsets = {"pre": 0.0, "focal": 0.0, "post": 0.0}
    for p in m.columns:
        ax.scatter(m[p], ys + offsets[p], s=70 if p == "focal" else 40, color=st.PERIOD_COLORS[p],
                   edgecolor=st.SURFACE, linewidth=1.0, zorder=5 if p == "focal" else 4,
                   label=labels[p])  # fmt: skip
    ax.set_yticks(ys)
    ax.set_yticklabels([POS_LABELS.get(k, k) for k in m.index])
    ax.set_xlabel("% de las palabras del núcleo")
    ax.xaxis.set_major_formatter(st.number_formatter())
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.grid(axis="x", color=st.GRID, linewidth=0.8)
    ax.grid(axis="y", visible=False)
    return fig


def alt_pos(t: NlpTables, cfg: Config) -> str:
    labels = _labels(cfg)
    m = pos_means(t)
    rng = (m.max(axis=1) - m.min(axis=1)).sort_values(ascending=False).head(3)
    return (
        "Gráfico de puntos: para cada categoría gramatical, el porcentaje promedio de las "
        "palabras del núcleo en cada periodo ("
        + ", ".join(st.lower_first(labels[p]) for p in m.columns)
        + "), según spaCy con el modelo es_core_news_md. Las mayores diferencias entre "
        "periodos: "
        + "; ".join(
            f"{POS_LABELS.get(k, k).lower()}, "
            + ", ".join(st.fmt_number(m.loc[k, p], 1) for p in m.columns)
            for k in rng.index
        )
        + " por ciento. Las minutas de transición quedan fuera."
    )
