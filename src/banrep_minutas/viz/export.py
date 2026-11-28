"""Catalogue of publication figures and the exporter (docs/figuras.md).

`FIGURES` lists every planned figure in implementation order with its status. The
exporter draws each ready figure in both formats (16:9 and 4:5), saves high-resolution
PNGs to `viz.figures_dir` and writes the alternative text next to them, plus an index
`README.md` with every alt text.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd
from matplotlib.figure import Figure

from banrep_minutas.config import Config
from banrep_minutas.viz import data as vd
from banrep_minutas.viz import descriptive as fd
from banrep_minutas.viz import language as fl
from banrep_minutas.viz import results as fr
from banrep_minutas.viz import structure as fs
from banrep_minutas.viz import style as st
from banrep_minutas.viz import timeline as ft
from banrep_minutas.viz import votes as fv


@dataclass
class FigureData:
    """Everything the figures read, loaded once from data/processed/."""

    minutes: pd.DataFrame
    segments: pd.DataFrame
    lexical: pd.DataFrame
    terms: pd.DataFrame | None
    text: vd.TextTables | None = None
    stopwords: frozenset[str] = frozenset()
    votes: pd.DataFrame | None = None
    nlp: Any = None  # viz.language.NlpTables, figures 26-28
    results: vd.ResultTables | None = None  # figures 7-9


def load_all(cfg: Config) -> FigureData:
    minutes = vd.load_minutes(cfg)
    segments = vd.load_segments(cfg)
    try:
        terms = vd.load_term_counts(cfg, minutes)
    except FileNotFoundError:
        terms = None
    try:
        text = vd.load_text_tables(cfg, minutes)
    except FileNotFoundError:
        text = None
    try:
        votes = vd.load_vote_counts(cfg, minutes)
    except FileNotFoundError:
        votes = None
    try:
        nlp = vd.load_nlp_tables(cfg, minutes)
    except FileNotFoundError:
        nlp = None
    try:
        results = vd.load_results(cfg)
    except FileNotFoundError:
        results = None
    return FigureData(
        minutes,
        segments,
        vd.lexical_series(minutes, segments),
        terms,
        text,
        vd.load_stopwords(cfg),
        votes,
        nlp,
        results,
    )


@dataclass(frozen=True)
class FigureSpec:
    number: int
    name: str
    batch: str  # "A"-"C" (D27), "D"-"G" (groups 1-4 of D34), "H" (timeline, D40)
    status: str  # "ready" or "pending: <reason>"
    plot: Callable[[FigureData, Config, st.Layout], Figure] | None = None
    alt: Callable[[FigureData, Config, str], str] | None = None
    needs: tuple[str, ...] = field(default_factory=tuple)
    # lexicons the figure draws (keys of style.LEXICONS); while any of them has
    # `reviewed = no`, the subtitle says "léxico preliminar"
    lexicons: tuple[str, ...] = field(default_factory=tuple)

    @property
    def stem(self) -> str:
        return f"{self.number:02d}_{self.name}"

    @property
    def ready(self) -> bool:
        return self.status == "ready"


LEXICON_PENDING = "pendiente de revisión de léxicos"

# Group 4 (figures 26-28) reads tables built in a separate environment with PyTorch and
# the Spanish spaCy model (`banrep-minutas nlp-tables`, D37); drawing them needs neither.

FIGURES: tuple[FigureSpec, ...] = (
    FigureSpec(
        1,
        "longitud_formato",
        "A",
        "ready",
        lambda d, c, lay: fd.plot_length_history(d.minutes, c, lay),
        lambda d, c, _n: fd.alt_length_history(d.minutes, c),
    ),
    FigureSpec(
        2,
        "variedad_lexica",
        "A",
        "ready",
        lambda d, c, lay: fd.plot_lexical_diversity(d.lexical, c, lay),
        lambda d, c, _n: fd.alt_lexical_diversity(d.lexical, d.minutes, c),
    ),
    FigureSpec(
        3,
        "oracion_legibilidad",
        "A",
        "ready",
        lambda d, c, lay: fd.plot_readability(d.minutes, c, lay),
        lambda d, c, _n: fd.alt_readability(d.minutes, c),
    ),
    FigureSpec(
        4,
        "densidades_lexicos",
        "A",
        f"pending: {LEXICON_PENDING} (D24)",
        lexicons=("technical", "hedging", "adversatives"),
    ),
    FigureSpec(
        5,
        "palabras_distintivas",
        "A",
        "ready",
        lambda d, c, lay: fd.plot_distinctive_words(d.terms, c, lay),
        lambda d, c, n: fd.alt_distinctive_words(d.terms, c, n),
        needs=("terms",),
        lexicons=("pandemic",),
    ),
    FigureSpec(
        6,
        "terminos_por_ano",
        "A",
        "ready",
        lambda d, c, lay: fd.plot_term_heatmap(d.terms, c, lay),
        lambda d, c, n: fd.alt_term_heatmap(d.terms, c, n),
        needs=("terms",),
    ),
    # Batch B: the Phase 5 results (outputs/tables), core v2 with v1 as robustness (D39)
    FigureSpec(
        7,
        "promedios_periodo",
        "B",
        "ready",
        lambda d, c, lay: fr.plot_period_means(d.minutes, d.segments, d.results, c, lay),
        lambda d, c, _n: fr.alt_period_means(d.minutes, d.segments, d.results, c),
        needs=("results",),
    ),
    FigureSpec(
        8,
        "event_study",
        "B",
        "ready",
        lambda d, c, lay: fr.plot_event_study(d.results, c, lay),
        lambda d, c, _n: fr.alt_event_study(d.results, c),
        needs=("results",),
    ),
    FigureSpec(
        9,
        "placebo",
        "B",
        "ready",
        lambda d, c, lay: fr.plot_placebos(d.results, c, lay),
        lambda d, c, _n: fr.alt_placebos(d.results, c),
        needs=("results",),
    ),
    FigureSpec(10, "embeddings", "C", "pending: extra nlp (modelo preentrenado)"),
    FigureSpec(11, "topicos", "C", "pending: extra nlp (BERTopic)"),
    FigureSpec(12, "tono", "C", "pending: opcional, requiere 50 oraciones etiquetadas"),
    FigureSpec(
        13,
        "palabras_distintivas_prepandemia",
        "A",
        "ready",
        lambda d, c, lay: fd.plot_distinctive_words_prepandemic(d.terms, c, lay),
        lambda d, c, n: fd.alt_distinctive_words_prepandemic(d.terms, c, n),
        needs=("terms",),
        lexicons=("pandemic",),
    ),
    FigureSpec(
        14,
        "concentracion",
        "D",
        "ready",
        lambda d, c, lay: fs.plot_concentration(d.text, c, lay),
        lambda d, c, _n: fs.alt_concentration(d.text, c),
        needs=("text",),
    ),
    FigureSpec(
        15,
        "crecimiento_vocabulario",
        "D",
        "ready",
        lambda d, c, lay: fs.plot_vocabulary_growth(d.text, c, lay),
        lambda d, c, _n: fs.alt_vocabulary_growth(d.text, c),
        needs=("text",),
    ),
    FigureSpec(
        16,
        "rango_frecuencia",
        "D",
        "ready",
        lambda d, c, lay: fs.plot_rank_frequency(d.terms, c, lay),
        lambda d, c, _n: fs.alt_rank_frequency(d.terms, c),
        needs=("terms",),
    ),
    FigureSpec(
        17,
        "mtld_sin_cada_palabra",
        "D",
        "ready",
        lambda d, c, lay: fs.plot_mtld_word_removal(d.text, c, lay),
        lambda d, c, _n: fs.alt_mtld_word_removal(d.text, c),
        needs=("text",),
    ),
    FigureSpec(
        18,
        "similitud_minutas",
        "E",
        "ready",
        lambda d, c, lay: fs.plot_similarity_matrix(d.terms, c, lay),
        lambda d, c, _n: fs.alt_similarity_matrix(d.terms, c),
        needs=("terms",),
    ),
    FigureSpec(
        19,
        "longitud_oracion",
        "E",
        "ready",
        lambda d, c, lay: fs.plot_sentence_lengths(d.text, c, lay),
        lambda d, c, _n: fs.alt_sentence_lengths(d.text, c),
        needs=("text",),
    ),
    FigureSpec(
        20,
        "novedad",
        "E",
        "ready",
        lambda d, c, lay: fs.plot_novelty(d.minutes, c, lay),
        lambda d, c, _n: fs.alt_novelty(d.minutes, c),
    ),
    FigureSpec(
        21,
        "frases_distintivas",
        "E",
        "ready",
        lambda d, c, lay: fs.plot_distinctive_phrases(d.text, d.stopwords, c, lay),
        lambda d, c, n: fs.alt_distinctive_phrases(d.text, d.stopwords, c, n),
        needs=("text",),
        lexicons=("pandemic",),
    ),
    FigureSpec(
        22,
        "vocabulario_salida",
        "F",
        "ready",
        lambda d, c, lay: fs.plot_vocabulary_turnover(d.terms, c, lay),
        lambda d, c, n: fs.alt_vocabulary_turnover(d.terms, c, n),
        needs=("terms",),
        lexicons=("pandemic",),
    ),
    FigureSpec(
        23,
        "trayectoria_palabras",
        "F",
        "ready",
        lambda d, c, lay: fs.plot_word_trajectories(d.terms, c, lay),
        lambda d, c, _n: fs.alt_word_trajectories(d.terms, c),
        needs=("terms",),
    ),
    FigureSpec(
        24,
        "posiciones",
        "F",
        "ready",
        lambda d, c, lay: fs.plot_positions(d.text, c, lay),
        lambda d, c, _n: fs.alt_positions(d.text, c),
        needs=("text",),
        lexicons=("positions",),
    ),
    FigureSpec(
        25,
        "base_comparaciones",
        "F",
        "ready",
        lambda d, c, lay: fs.plot_base_counts(d.minutes, c, lay),
        lambda d, c, _n: fs.alt_base_counts(d.minutes, c),
    ),
    FigureSpec(
        26,
        "umap_parrafos",
        "G",
        "ready",
        lambda d, c, lay: fl.plot_paragraph_map(d.nlp, c, lay),
        lambda d, c, _n: fl.alt_paragraph_map(d.nlp, c),
        needs=("nlp",),
    ),
    FigureSpec(
        27,
        "topicos_bertopic",
        "G",
        "ready",
        lambda d, c, lay: fl.plot_topics_over_time(d.nlp, c, lay),
        lambda d, c, _n: fl.alt_topics_over_time(d.nlp, c),
        needs=("nlp",),
    ),
    FigureSpec(
        28,
        "gramatica_spacy",
        "G",
        "ready",
        lambda d, c, lay: fl.plot_pos(d.nlp, c, lay),
        lambda d, c, _n: fl.alt_pos(d.nlp, c),
        needs=("nlp",),
    ),
    FigureSpec(
        29,
        "conteo_votos",
        "F",
        "ready",
        lambda d, c, lay: fv.plot_vote_counts(d.votes, c, lay),
        lambda d, c, _n: fv.alt_vote_counts(d.votes, c),
        needs=("votes",),
        lexicons=("votes",),
    ),
    # D40: the timeline every other figure refers to; first figure of the notebook
    FigureSpec(
        30,
        "linea_de_tiempo",
        "H",
        "ready",
        lambda d, c, lay: ft.plot_timeline(d.minutes, c, lay),
        lambda d, c, _n: ft.alt_timeline(d.minutes, c),
    ),
)


def spec(name_or_number: str | int) -> FigureSpec:
    for s in FIGURES:
        if name_or_number in (s.number, s.name, s.stem):
            return s
    raise KeyError(name_or_number)


def figure_status() -> pd.DataFrame:
    """Catalogue as a table: number, name, batch and status."""
    return pd.DataFrame(
        [(s.number, s.name, s.batch, s.status) for s in FIGURES],
        columns=["figura", "nombre", "tanda", "estado"],
    )


def lexicon_status(cfg: Config) -> pd.DataFrame:
    """Review state of each lexicon and the figures that draw it (README, docs/figuras.md).

    Core v2 (D38) also selects the vote sentences with the vote patterns, so every v2
    figure depends on them indirectly; this table lists only the figures that draw a
    lexicon directly.
    """
    rows = []
    for key, (section, name, label) in st.LEXICONS.items():
        figs = [s.number for s in FIGURES if key in s.lexicons]
        rows.append(
            (
                label,
                cfg.raw[section][name],
                "sí" if st.lexicon_reviewed(cfg, key) else "no",
                ", ".join(str(n) for n in figs) or "—",
            )
        )
    return pd.DataFrame(rows, columns=["léxico", "archivo", "revisado", "figuras"])


def render(s: FigureSpec, d: FigureData, cfg: Config, layout_name: str = "wide") -> Figure:
    """Draw one ready figure in one layout."""
    if not s.ready or s.plot is None:
        raise ValueError(f"Figure {s.stem} is not ready: {s.status}")
    if "terms" in s.needs and d.terms is None:
        raise FileNotFoundError("term_counts_core.csv missing: run `banrep-minutas terms`")
    if "text" in s.needs and d.text is None:
        raise FileNotFoundError("text tables missing: run `banrep-minutas textstats`")
    if "nlp" in s.needs and d.nlp is None:
        raise FileNotFoundError("figure 26-28 tables missing: run `banrep-minutas nlp-tables`")
    if "results" in s.needs and d.results is None:
        raise FileNotFoundError("figure 7-9 tables missing: run `banrep-minutas rebuild`")
    if "votes" in s.needs and d.votes is None:
        raise FileNotFoundError("vote_counts_by_minute.csv missing: run `banrep-minutas votes`")
    with st.preliminary_lexicons(cfg, s.lexicons):
        return s.plot(d, cfg, st.layout(cfg, layout_name))


def export_all(cfg: Config, only: list[str] | None = None) -> list[Path]:
    """Save every ready figure in both formats, plus alt texts and an index."""
    d = load_all(cfg)
    out_dir = cfg.root / cfg.raw["viz"]["figures_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    index: list[tuple[FigureSpec, dict[str, str]]] = []
    for s in FIGURES:
        if not s.ready:
            continue
        # one alt text per format: figures 5 and 6 show fewer items in one of them
        alts = {
            lay.suffix: s.alt(d, cfg, name) if s.alt else ""
            for name, lay in st.layouts(cfg).items()
        }
        index.append((s, alts))
        if only and s.name not in only and s.stem not in only:
            continue
        for name, lay in st.layouts(cfg).items():
            fig = render(s, d, cfg, name)
            path = out_dir / f"{s.stem}_{lay.suffix}.png"
            fig.savefig(path, dpi=lay.dpi, metadata={"Software": "banrep-minutas-nlp"})
            alt_path = out_dir / f"{s.stem}_{lay.suffix}.alt.txt"
            alt_path.write_text(alts[lay.suffix] + "\n", encoding="utf-8")
            written += [path, alt_path]
    written.append(_write_index(out_dir, index))
    return written


def _write_index(out_dir: Path, index: list[tuple[FigureSpec, dict[str, str]]]) -> Path:
    lines = [
        "# Figuras para publicar",
        "",
        "Generado por `banrep-minutas figures` (no editar a mano). Qué muestra cada figura y "
        "sus limitaciones: `docs/figuras.md`.",
        "",
    ]
    for s, alts in index:
        lines += [f"## {s.number}. `{s.stem}`", ""]
        if len(set(alts.values())) == 1:
            lines += [f"- `{s.stem}_{k}.png`" for k in alts]
            lines += ["", f"**Texto alternativo:** {next(iter(alts.values()))}", ""]
        else:
            for k, alt in alts.items():
                lines += [f"- `{s.stem}_{k}.png`. **Texto alternativo:** {alt}", ""]
    pending = [s for s in FIGURES if not s.ready]
    if pending:
        lines += ["## Pendientes", ""]
        lines += [
            f"- {s.number}. `{s.name}`: {s.status.removeprefix('pending: ')}" for s in pending
        ]
        lines.append("")
    path = out_dir / "README.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def show_or_notice(s: FigureSpec, d: FigureData, cfg: Config, layout_name: str = "wide"):  # noqa: ANN201
    """Preview a ready figure; for a pending one, a visible notice instead of an error.

    The notebook calls this for figures that can be pending (figure 4 waits for the
    lexicon review, D24), so running it top to bottom never fails because of them.
    """
    if s.ready:
        return show(render(s, d, cfg, layout_name))
    from IPython.display import Markdown

    reason = s.status.removeprefix("pending: ")
    return Markdown(f"> **Figura {s.number} ({s.name}): {reason}.** No se dibuja todavía.")


def show(fig: Figure, dpi: int = 90):  # noqa: ANN201 (IPython is an optional extra)
    """Preview a figure in a notebook at screen resolution (the PNGs stay high-res)."""
    import io

    from IPython.display import Image

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi)
    return Image(data=buf.getvalue())
