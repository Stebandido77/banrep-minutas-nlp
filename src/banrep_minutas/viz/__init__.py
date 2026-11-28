"""Figures: exploratory Phase 4 series and the publication figures (docs/figuras.md).

- `style`: common theme, header/footer, time context (focal period, format regimes).
- `data`: loaders that read only data/processed/ and lexicons/.
- `descriptive`: batch A figures, one function per figure, no I/O.
- `results`: figures 7-9, the Phase 5 results (batch B).
- `structure`: figures 14-25 (origin of the MTLD gap, structure, content; D34).
- `export`: figure catalogue and the PNG / alt-text exporter.
- `exploratory`: Phase 4 inspection plots (not for publication).
"""

from __future__ import annotations

from banrep_minutas.viz.descriptive import (
    alt_distinctive_words,
    alt_length_history,
    alt_lexical_diversity,
    alt_readability,
    alt_term_heatmap,
    distinctive_words,
    plot_distinctive_words,
    plot_length_history,
    plot_lexical_diversity,
    plot_lexicon_densities,
    plot_readability,
    plot_term_heatmap,
    term_year_rates,
)
from banrep_minutas.viz.exploratory import plot_exploratory_metrics
from banrep_minutas.viz.export import (
    FIGURES,
    export_all,
    figure_status,
    lexicon_status,
    load_all,
    render,
    show,
    show_or_notice,
    spec,
)
from banrep_minutas.viz.style import layout, layouts


def build_report(cfg):  # noqa: ANN001, ANN201
    """Write figures to outputs/figures and assemble docs/reporte.md."""
    raise NotImplementedError("Phase 6")


__all__ = [
    "FIGURES",
    "alt_distinctive_words",
    "alt_length_history",
    "alt_lexical_diversity",
    "alt_readability",
    "alt_term_heatmap",
    "build_report",
    "distinctive_words",
    "export_all",
    "figure_status",
    "layout",
    "layouts",
    "lexicon_status",
    "load_all",
    "plot_distinctive_words",
    "plot_exploratory_metrics",
    "plot_length_history",
    "plot_lexical_diversity",
    "plot_lexicon_densities",
    "plot_readability",
    "plot_term_heatmap",
    "render",
    "show",
    "show_or_notice",
    "spec",
    "term_year_rates",
]
