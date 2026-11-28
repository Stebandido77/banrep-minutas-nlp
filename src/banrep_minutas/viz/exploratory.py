"""Exploratory metric series (Phase 4): for inspecting artefacts, not for publication."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from banrep_minutas.config import Config

# Validated categorical slots 1-2 (dataviz reference palette, light mode). Colour
# encodes the text scope; line style encodes boilerplate, so identity never rests on
# colour alone.
SCOPE_COLORS = {"core": "#2a78d6", "full": "#eb6834"}
BOILERPLATE_STYLES = {"without": "-", "with": (0, (4, 2))}
INK, MUTED, BAND = "#1f1f1d", "#6b6a64", "#ecebe6"

EXPLORATORY_METRICS = {
    "n_tokens": "Tokens",
    "mattr": "MATTR",
    "mtld": "MTLD",
    "mean_sentence_length": "Palabras por oración",
    "fernandez_huerta": "Fernández-Huerta",
    "numeric_density": "Cifras por 100 tokens",
    "technical_density": "Términos técnicos por 100 tokens",
    "technical_types": "Términos técnicos distintos",
    "hedging_density": "Marcadores de cautela por 100 tokens",
    "adversative_density": "Adversativos y concesivos por 100 tokens",
    "subordination": "Subordinadas por oración",
    "bigram_novelty": "Bigramas nuevos frente a las 8 minutas previas",
    "tfidf_similarity_prev": "Similitud TF-IDF con la minuta anterior",
}


def plot_exploratory_metrics(cfg: Config, table: Path | None = None) -> list[Path]:
    """One PNG per key metric over time: four text versions, format regimes shaded.

    For inspecting artefacts (format changes, short texts), not for the report.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd

    from banrep_minutas.metrics import VARIANTS
    from banrep_minutas.regimes import format_regimes_from_config

    table = table or cfg.path("processed") / "metrics_by_minute.csv"
    df = pd.read_csv(table, parse_dates=["meeting_date"]).sort_values("meeting_date")
    out_dir = cfg.root / cfg.raw["features"]["exploratory_figures"]
    out_dir.mkdir(parents=True, exist_ok=True)
    regimes = format_regimes_from_config(cfg.raw)
    first, last = df["meeting_date"].min(), df["meeting_date"].max()
    focal = list(cfg.focal_events())
    paths = []
    for metric, label in EXPLORATORY_METRICS.items():
        fig, ax = plt.subplots(figsize=(11, 4.2), dpi=130)
        _shade_regimes(ax, regimes, first, last)
        for v in VARIANTS:
            ax.plot(
                df["meeting_date"],
                df[f"{metric}_{v.name}"],
                color=SCOPE_COLORS[v.scope],
                linestyle=BOILERPLATE_STYLES[v.boilerplate],
                linewidth=1.6,
                marker="o",
                markersize=2.8,
                label=_variant_label(v),
            )
        for e in focal:
            ax.axvline(pd.Timestamp(e.date), color=INK, linewidth=1, linestyle=":")
            ax.annotate(
                f"periodo 2018-2021: {'inicio' if e.kind == 'entry' else 'fin'}",
                xy=(pd.Timestamp(e.date), 0.02),
                xycoords=("data", "axes fraction"),
                xytext=(3, 0),
                textcoords="offset points",
                fontsize=8,
                color=INK,
            )
        ax.set_title(
            f"{label} por minuta (exploratorio)", loc="left", fontsize=11, color=INK, pad=26
        )
        ax.set_ylabel(label, color=MUTED, fontsize=9)
        ax.grid(axis="y", color=BAND, linewidth=0.8)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.spines["left"].set_color(MUTED)
        ax.spines["bottom"].set_color(MUTED)
        ax.tick_params(colors=MUTED, labelsize=8)
        ax.legend(loc="upper left", bbox_to_anchor=(1.0, 1.0), fontsize=8, frameon=False)
        fig.tight_layout()
        path = out_dir / f"{metric}.png"
        fig.savefig(path)
        plt.close(fig)
        paths.append(path)
    return paths


def _variant_label(v: Any) -> str:
    scope = "Núcleo" if v.scope == "core" else "Minuta completa"
    return f"{scope}, {'sin' if v.boilerplate == 'without' else 'con'} boilerplate"


def _shade_regimes(ax: Any, regimes: Any, first: Any, last: Any) -> None:
    """Alternating grey bands, one per format regime, named at the top."""
    import pandas as pd

    starts = [max(pd.Timestamp(r.start), first) for r in regimes]
    ends = [*starts[1:], last]
    for i, (r, a, b) in enumerate(zip(regimes, starts, ends, strict=True)):
        if b <= a:
            continue
        if i % 2 == 0:
            ax.axvspan(a, b, color=BAND, linewidth=0, zorder=0)
        # staggered in two rows so short neighbouring regimes do not collide
        ax.annotate(
            r.name,
            xy=(a + (b - a) / 2, 1.0),
            xycoords=("data", "axes fraction"),
            xytext=(0, 2 if i % 2 == 0 else 12),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=7.5,
            color=MUTED,
        )
