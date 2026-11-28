"""Figure 29: does each minute say how many members voted for each option? (D36).

The detection is `banrep_minutas.votes` (criterion in lexicons/vote_count_patterns.csv);
this module only draws `data/processed/vote_counts_by_minute.csv`.
"""

from __future__ import annotations

import matplotlib as mpl
import pandas as pd
from matplotlib.figure import Figure

from banrep_minutas.config import Config
from banrep_minutas.viz import descriptive as fd
from banrep_minutas.viz import style as st

PERIODS = ("pre", "focal", "post")
ROWS = {  # row -> (y, label)
    "count": (2, "Sí: dice cuántos\nvotaron por cada opción"),
    "unanimous": (1, "No: decisión unánime"),
    "none": (0, "No: ni conteo\nni unanimidad"),
}


def vote_rows(votes: pd.DataFrame) -> pd.Series:
    """Row of each minute: a count wins over a mention of unanimity."""
    return pd.Series(
        [
            "count" if c else ("unanimous" if u else "none")
            for c, u in zip(votes["reports_vote_count"], votes["mentions_unanimity"], strict=True)
        ],
        index=votes.index,
    )


def shares(votes: pd.DataFrame) -> dict[str, tuple[int, int]]:
    """Minutes with a vote count and minutes, by period (transition minutes excluded)."""
    v = votes[~votes["transition"].astype(bool)]
    out = {}
    for p in PERIODS:
        sub = v[v["regime"] == p]
        out[p] = (int(sub["reports_vote_count"].sum()), len(sub))
    return out


def _pct(k: int, n: int) -> str:
    return f"{st.fmt_number(100 * k / n, 0)} %" if n else "—"


def plot_vote_counts(votes: pd.DataFrame, cfg: Config, lay: st.Layout) -> Figure:
    labels = cfg.raw["viz"]["period_labels"]
    sh = shares(votes)
    first, last = fd._range(votes["meeting_date"])
    parts = [f"{st.lower_first(labels[p])}, {_pct(*sh[p])}" for p in PERIODS]
    fig, (ax,) = st.time_series_grid(
        cfg,
        lay,
        "¿Dice la minuta cuántos directores votaron por cada opción?",
        "Una marca por minuta. Minutas con el conteo: "
        + "; ".join(parts)
        + ". Sin conteo, casi siempre porque la decisión fue unánime. Detección automática "
        "con lexicons/vote_count_patterns.csv.",
        1,
        first,
        last,
        right=0.45,
        left=2.3 if lay.portrait else 2.4,
        note="Base: texto completo de cada minuta, sin la lista de asistentes.",
    )
    rows = vote_rows(votes)
    for key, (y, _) in ROWS.items():
        sub = votes[rows == key]
        filled = key == "count"
        ax.scatter(
            sub["meeting_date"],
            [y] * len(sub),
            s=46,
            marker="o",
            facecolor=mpl.colors.to_rgba(st.SERIES, 0.8) if filled else st.SURFACE,
            edgecolor=st.SERIES if filled else st.MUTED,
            linewidth=1.1,
            zorder=4,
        )
    ax.set_yticks([y for y, _ in ROWS.values()])
    ax.set_yticklabels([lab for _, lab in ROWS.values()])
    ax.set_ylim(-0.6, 2.6)
    ax.grid(False)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    return fig


def alt_vote_counts(votes: pd.DataFrame, cfg: Config) -> str:
    labels = cfg.raw["viz"]["period_labels"]
    sh = shares(votes)
    v = votes[~votes["transition"].astype(bool)]
    rows = vote_rows(v)
    unanimous = {p: int(((v["regime"] == p) & (rows == "unanimous")).sum()) for p in PERIODS}
    return (
        "Gráfico de marcas en el tiempo, una por minuta, en tres filas: la minuta dice cuántos "
        "directores votaron por cada opción (marca llena); no lo dice y la decisión fue unánime; "
        "o no lo dice ni menciona unanimidad (marcas vacías). Minutas con el conteo, sin las de "
        "transición: "
        + "; ".join(
            f"{st.lower_first(labels[p])}, {sh[p][0]} de {sh[p][1]} ({_pct(*sh[p])}), y "
            f"{unanimous[p]} unánimes sin conteo"
            for p in PERIODS
        )
        + ". El conteo se vuelve habitual con el formato de 2021, pero ya aparece en minutas "
        "anteriores cuando la decisión no es unánime. La detección es automática y su criterio "
        "está sin revisar. " + fd._context_sentence(cfg)
    )
