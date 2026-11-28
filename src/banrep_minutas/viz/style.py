"""Common theme and visual grammar of the publication figures (docs/figuras.md, D27, D40).

Two layers, always in the same order of weight (D40):

1. **Main axis: the three periods around Carolina Soto's time on the Board** (before,
   during, after). Each period has a fixed colour. The Soto period is the highlighted
   one: a marked band with edge lines in the time series, and the most saturated hue
   in the comparisons; the other two periods use toned-down hues.
2. **Secondary layer: the pandemic** (health emergency, `controls.pandemic`, D29/D32).
   It is never a period colour: a light 45° hatch in the series and in bars, and a
   hollow marker for minutes or paragraphs inside the window in the comparisons.

`header_legend` draws the compact key of both layers under the subtitle.

Palette: blue, orange and aqua, validated all-pairs in light mode with the dataviz
validator (worst CVD delta E 11.5, normal vision 18.3, all >= 3:1 on the surface). It
is a generic chart palette, not derived from any institution's brand. Every series
also carries a direct text label, so identity never rests on colour alone.

Each figure is built with `new_figure`, which draws the header (title, subtitle, base
note and key) and the footer (source and disclaimer), so that what the notebook shows
is exactly what the exporter saves.
"""

from __future__ import annotations

import textwrap
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from typing import Any

import matplotlib as mpl
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from banrep_minutas.config import Config

# Surfaces and text tokens
SURFACE = "#fcfcfb"
INK = "#1f1f1d"  # primary text
INK_2 = "#52514e"  # secondary text
MUTED = "#6b6a64"  # axes, notes
GRID = "#e6e5e0"  # hairline grid, one step off the surface
BAND = "#efeee9"  # neutral blocks of the format strip

# Categorical slots, fixed order. Colour follows the period, never its rank. The Soto
# period (focal) is the saturated hue; before and after are toned down (D40).
BLUE, ORANGE, AQUA = "#4a78bf", "#e65a17", "#39a17a"
PERIODS = ("pre", "focal", "post")
PERIOD_COLORS = {"pre": BLUE, "focal": ORANGE, "post": AQUA, "focal_pre_pandemic": ORANGE}
PERIOD_ALPHA = {"pre": 0.55, "focal": 0.9, "post": 0.55, "focal_pre_pandemic": 0.9}
SERIES = "#33415c"  # a series that spans the three periods: neutral slate, not a period hue
REFERENCE = "#8a8983"  # a context series drawn in neutral grey (e.g. the full minute)
FOCAL_WASH = (*mpl.colors.to_rgb(ORANGE), 0.16)  # marked band of the Soto period
FOCAL_EDGE = (*mpl.colors.to_rgb(ORANGE), 0.85)  # entry and exit lines of the band
PANDEMIC_HATCH = (*mpl.colors.to_rgb(MUTED), 0.3)  # light 45° texture, no fill (D32, D40)
PANDEMIC_PATTERN = "///"

# Sequential blue ramp, steps 100 -> 700 of the reference palette
SEQUENTIAL_BLUE = [
    "#cde2fb",
    "#9ec5f4",
    "#6da7ec",
    "#3987e5",
    "#256abf",
    "#184f95",
    "#0d366b",
]
SEQUENTIAL_CMAP = LinearSegmentedColormap.from_list("seq_blue", ["#f4f8fd", *SEQUENTIAL_BLUE])

FONT_FAMILY = ["Source Sans 3", "Inter", "Segoe UI", "Helvetica Neue", "Arial", "DejaVu Sans"]

MONTHS_ES = [
    "ene.",
    "feb.",
    "mar.",
    "abr.",
    "may.",
    "jun.",
    "jul.",
    "ago.",
    "sep.",
    "oct.",
    "nov.",
    "dic.",
]  # noqa: E501


@dataclass(frozen=True)
class Layout:
    """One export format: size in inches and resolution."""

    name: str  # "wide" (16:9) or "portrait" (4:5)
    width: float
    height: float
    dpi: int

    @property
    def portrait(self) -> bool:
        return self.height > self.width

    @property
    def suffix(self) -> str:
        return "4x5" if self.portrait else "16x9"


def layouts(cfg: Config) -> dict[str, Layout]:
    """Both export formats from `viz.formats` in config."""
    out = {}
    for name, f in cfg.raw["viz"]["formats"].items():
        out[name] = Layout(name, float(f["width"]), float(f["height"]), int(f["dpi"]))
    return out


def layout(cfg: Config, name: str = "wide") -> Layout:
    return layouts(cfg)[name]


# --------------------------------------------------------------------------
# Theme
# --------------------------------------------------------------------------

THEME_RC: dict[str, Any] = {
    "font.family": "sans-serif",
    "font.sans-serif": FONT_FAMILY,
    "font.size": 11,
    "text.color": INK,
    "axes.facecolor": SURFACE,
    "figure.facecolor": SURFACE,
    "savefig.facecolor": SURFACE,
    "axes.edgecolor": MUTED,
    "axes.labelcolor": INK_2,
    "axes.labelsize": 10.5,
    "axes.linewidth": 0.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "axes.grid.axis": "y",
    "axes.axisbelow": True,
    "grid.color": GRID,
    "grid.linewidth": 0.8,
    "grid.linestyle": "-",
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "xtick.labelcolor": INK_2,
    "ytick.labelcolor": INK_2,
    "xtick.labelsize": 10,
    "ytick.labelsize": 10,
    "xtick.major.size": 3,
    "ytick.major.size": 0,
    "lines.linewidth": 2.0,
    "lines.solid_capstyle": "round",
    "lines.solid_joinstyle": "round",
    "legend.frameon": False,
    "axes.unicode_minus": True,
}


def apply_theme() -> None:
    """Set the theme in matplotlib's global rcParams (idempotent)."""
    mpl.rcParams.update(THEME_RC)


# --------------------------------------------------------------------------
# Spanish number formats
# --------------------------------------------------------------------------


def fmt_number(x: float, decimals: int = 0) -> str:
    """1234.5 -> '1.234,5' (Spanish separators)."""
    x = round(float(x), decimals) + 0.0  # no "-0,0"
    s = f"{x:,.{decimals}f}"
    return s.replace(",", " ").replace(".", ",").replace(" ", ".")


def number_formatter(decimals: int = 0) -> FuncFormatter:
    return FuncFormatter(lambda x, _pos: fmt_number(x, decimals))


def fmt_month(d: date | pd.Timestamp) -> str:
    return f"{MONTHS_ES[d.month - 1]} {d.year}"


# --------------------------------------------------------------------------
# Figure scaffolding: header, footer and panel grid
# --------------------------------------------------------------------------

TITLE_PT, SUBTITLE_PT, NOTE_PT, FOOTER_PT = 19, 12, 10, 9

# --------------------------------------------------------------------------
# Lexicons still under review: "léxico preliminar" in the subtitle
# --------------------------------------------------------------------------

# lexicon key -> (config section, config key, display name)
LEXICONS: dict[str, tuple[str, str, str]] = {
    "technical": ("features", "technical_lexicon", "técnico"),
    "hedging": ("features", "hedging_lexicon", "cautela"),
    "adversatives": ("features", "adversatives_lexicon", "adversativos"),
    "pandemic": ("features", "pandemic_lexicon", "pandemia"),
    "positions": ("textstats", "positions_lexicon", "posiciones"),
    "votes": ("features", "vote_count_patterns", "conteo de votos"),
}

_SUBTITLE_SUFFIX: list[str] = []  # set by `preliminary_lexicons` while a figure is drawn


def lexicon_reviewed(cfg: Config, key: str) -> bool:
    """True only if every row of the lexicon has `reviewed = sí` (or yes)."""
    import csv

    section, name, _ = LEXICONS[key]
    path = cfg.root / cfg.raw[section][name]
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    return bool(rows) and all(
        r.get("reviewed", "").strip().lower() in {"sí", "si", "yes"} for r in rows
    )


def preliminary_note(cfg: Config, keys: Sequence[str]) -> str:
    """'Léxico preliminar (...)' for the lexicons in `keys` not yet reviewed; '' if none."""
    names = [LEXICONS[k][2] for k in keys if not lexicon_reviewed(cfg, k)]
    if not names:
        return ""
    return f"Léxico preliminar, sin revisión manual: {', '.join(names)}."


@contextmanager
def preliminary_lexicons(cfg: Config, keys: Sequence[str]) -> Iterator[None]:
    """Append the 'léxico preliminar' note to the subtitle of figures drawn inside."""
    note = preliminary_note(cfg, keys)
    _SUBTITLE_SUFFIX.append(note)
    try:
        yield
    finally:
        _SUBTITLE_SUFFIX.pop()


def _wrap(text: str, width_in: float, pt: float) -> list[str]:
    chars = max(20, int(width_in * 72 / (pt * 0.52)))
    return textwrap.wrap(text, chars) or [""]


def new_figure(
    cfg: Config,
    lay: Layout,
    title: str,
    subtitle: str,
    *,
    nrows: int = 1,
    ncols: int = 1,
    height_ratios: Sequence[float] | None = None,
    width_ratios: Sequence[float] | None = None,
    sharex: bool = False,
    hspace: float = 0.35,
    wspace: float = 0.25,
    left: float = 0.85,
    right: float = 0.35,
    note: str | None = None,
    first_row_in: float | None = None,
    legend: Sequence[str] | None = None,
) -> tuple[Figure, np.ndarray]:
    """Figure with header and footer drawn, and a grid of axes in between.

    `left` and `right` are margins in inches. `first_row_in` fixes the height of the
    first row in inches (e.g. a context strip); the other rows share the rest. `legend`
    lists the key items of `legend_handles`, drawn under the note. Returns the figure
    and a 2-D array of axes (nrows x ncols).
    """
    apply_theme()
    fig = Figure(figsize=(lay.width, lay.height), dpi=lay.dpi)
    w, h = lay.width, lay.height
    pad = 0.45  # outer padding, inches
    text_w = w - 2 * pad
    y = h - 0.42  # baseline of the title, inches from the bottom

    title_lines = _wrap(title, text_w, TITLE_PT)
    for line in title_lines:
        fig.text(pad / w, y / h, line, fontsize=TITLE_PT, fontweight="semibold", color=INK)
        y -= TITLE_PT * 1.3 / 72
    y -= 0.06
    suffix = " ".join(n for n in _SUBTITLE_SUFFIX if n)
    if suffix:
        subtitle = f"{subtitle} {suffix}"
    for line in _wrap(subtitle, text_w, SUBTITLE_PT):
        fig.text(pad / w, y / h, line, fontsize=SUBTITLE_PT, color=INK_2)
        y -= SUBTITLE_PT * 1.35 / 72
    note = cfg.raw["viz"]["base_note"] if note is None else note
    if note:
        fig.text(pad / w, y / h, note, fontsize=NOTE_PT, color=MUTED, style="italic")
        y -= NOTE_PT * 1.35 / 72
    if legend:
        y = header_legend(fig, cfg, lay, legend, y + 0.02, pad) - 0.12  # room for panel titles
    top_in = y - 0.2

    add_footer(fig, cfg, lay)
    bottom_in = 1.1 if lay.portrait else 1.05

    if first_row_in is not None and nrows > 1:
        rest = max(0.5, (top_in - bottom_in - first_row_in) / (nrows - 1))
        height_ratios = [first_row_in, *([rest] * (nrows - 1))]
    gs = fig.add_gridspec(
        nrows,
        ncols,
        left=left / w,
        right=1 - right / w,
        top=top_in / h,
        bottom=bottom_in / h,
        height_ratios=height_ratios,
        width_ratios=width_ratios,
        hspace=hspace,
        wspace=wspace,
    )
    axes = np.empty((nrows, ncols), dtype=object)
    for i in range(nrows):
        for j in range(ncols):
            share = axes[0, j] if (sharex and i > 0) else None
            axes[i, j] = fig.add_subplot(gs[i, j], sharex=share)
    return fig, axes


def add_footer(fig: Figure, cfg: Config, lay: Layout) -> None:
    """Source line and disclaimer at the bottom, above a hairline rule."""
    v = cfg.raw["viz"]
    w, h = lay.width, lay.height
    pad = 0.45
    rule_y = (0.62 if lay.portrait else 0.55) / h
    fig.add_artist(
        mpl.lines.Line2D([pad / w, 1 - pad / w], [rule_y, rule_y], color=GRID, linewidth=0.8)
    )
    lines = [v["footer_source"], v["footer_disclaimer"]]
    if not lay.portrait:
        fig.text(pad / w, 0.25 / h, lines[0], fontsize=FOOTER_PT, color=MUTED)
        fig.text(1 - pad / w, 0.25 / h, lines[1], fontsize=FOOTER_PT, color=MUTED, ha="right")
    else:
        fig.text(pad / w, 0.36 / h, lines[0], fontsize=FOOTER_PT, color=MUTED)
        fig.text(pad / w, 0.18 / h, lines[1], fontsize=FOOTER_PT, color=MUTED)


def panel_title(ax: Axes, text: str, note: str | None = None) -> None:
    """Small left-aligned panel title, with an optional muted note on the right."""
    ax.set_title(text, loc="left", fontsize=12, fontweight="semibold", color=INK, pad=6)
    if note:
        ax.set_title(note, loc="right", fontsize=9.5, color=MUTED, pad=6)


# --------------------------------------------------------------------------
# Time context: the focal period and the format regimes
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Span:
    label: str
    start: pd.Timestamp
    end: pd.Timestamp


def focal_span(cfg: Config) -> Span:
    """Entry and exit dates of the focal member, from config."""
    events = sorted(cfg.focal_events(), key=lambda e: e.date)
    entry = next(e for e in events if e.kind == "entry")
    exit_ = next((e for e in events if e.kind == "exit"), None)
    end = pd.Timestamp(exit_.date) if exit_ else pd.Timestamp.today()
    return Span(cfg.raw["viz"]["period_labels"]["focal"], pd.Timestamp(entry.date), end)


def format_spans(cfg: Config, first: pd.Timestamp, last: pd.Timestamp) -> list[Span]:
    """Format regimes clipped to the data range, with their display labels."""
    from banrep_minutas.regimes import format_regimes_from_config

    labels = cfg.raw["viz"]["format_labels"]
    regimes = format_regimes_from_config(cfg.raw)
    starts = [max(pd.Timestamp(r.start), first) for r in regimes]
    ends = [*starts[1:], last]
    return [
        Span(labels.get(r.name, r.name), a, b)
        for r, a, b in zip(regimes, starts, ends, strict=True)
        if b > a
    ]


def period_label(cfg: Config, p: str, short: bool = False) -> str:
    """Display label of a period; `short` for tight spaces (`viz.period_short`)."""
    key = "period_short" if short else "period_labels"
    return cfg.raw["viz"][key][p]


def shade_focal(ax: Axes, cfg: Config) -> None:
    """Marked band over the Soto period, with thin lines at the entry and the exit."""
    span = focal_span(cfg)
    ax.axvspan(span.start, span.end, color=FOCAL_WASH, linewidth=0, zorder=0)
    for x in (span.start, span.end):
        ax.axvline(x, color=FOCAL_EDGE, linewidth=1.1, zorder=0.6)


def pandemic_span(cfg: Config) -> Span | None:
    """Health-emergency window of `controls.pandemic` (D29, D32), if configured."""
    pan = cfg.raw.get("controls", {}).get("pandemic")
    if not pan:
        return None
    return Span("Pandemia", pd.Timestamp(pan["start"]), pd.Timestamp(pan["end"]))


def pandemic_mask(dates: Any, cfg: Config) -> np.ndarray:
    """True for the dates inside the pandemic window (both ends included)."""
    d = pd.to_datetime(pd.Series(np.asarray(dates)))
    span = pandemic_span(cfg)
    if span is None:
        return np.zeros(len(d), dtype=bool)
    return ((d >= span.start) & (d <= span.end)).to_numpy()


def pandemic_text(cfg: Config) -> str:
    span = pandemic_span(cfg)
    return f"{fmt_month(span.start)} – {fmt_month(span.end)}" if span else ""


def shade_pandemic(ax: Axes, cfg: Config) -> None:
    """Light 45° hatch over the pandemic window: secondary layer, under the Soto band."""
    span = pandemic_span(cfg)
    if span is None:
        return
    mpl.rcParams["hatch.linewidth"] = 0.5
    ax.axvspan(
        span.start, span.end, facecolor="none", edgecolor=PANDEMIC_HATCH,
        hatch=PANDEMIC_PATTERN, linewidth=0, zorder=0.5,
    )  # fmt: skip


def hatch_bar(ax: Axes, y: Any, width: Any, left: Any = 0, height: float = 0.6,
              horizontal: bool = True, zorder: float = 3.5) -> None:  # fmt: skip
    """Pandemic texture over (part of) a bar: hatch only, the period colour shows through."""
    mpl.rcParams["hatch.linewidth"] = 0.6
    kw = {"facecolor": "none", "edgecolor": (*mpl.colors.to_rgb(SURFACE), 0.95),
          "hatch": PANDEMIC_PATTERN, "linewidth": 0, "zorder": zorder}  # fmt: skip
    if horizontal:
        ax.barh(y, width, left=left, height=height, **kw)
    else:
        ax.bar(y, width, bottom=left, width=height, **kw)


def period_points(
    ax: Axes, x: Any, y: Any, period: str, in_pandemic: Any, *, s: float = 30,
    alpha: float | None = None, zorder: float = 4, **kw: Any,
) -> None:  # fmt: skip
    """Points of one period: filled outside the pandemic, hollow (same hue) inside it."""
    color = PERIOD_COLORS[period]
    a = PERIOD_ALPHA[period] if alpha is None else alpha
    x, y = np.asarray(x), np.asarray(y)
    pan = np.asarray(in_pandemic, dtype=bool)
    ax.scatter(x[~pan], y[~pan], s=s, color=mpl.colors.to_rgba(color, a), edgecolor=SURFACE,
               linewidth=0.4, zorder=zorder, **kw)  # fmt: skip
    if pan.any():
        ax.scatter(x[pan], y[pan], s=s, facecolor="none", edgecolor=mpl.colors.to_rgba(color, 0.95),
                   linewidth=0.9, zorder=zorder + 0.1, **kw)  # fmt: skip


# --------------------------------------------------------------------------
# Compact key of the two layers (D40)
# --------------------------------------------------------------------------

LEGEND_PT = 9.5


def legend_handles(cfg: Config, items: Sequence[str]) -> list[tuple[Any, str]]:
    """(handle, label) for each key item.

    Items: "soto_band", "pandemic_band", "format_line" (time series); "periods" (the
    three period colours); "pandemic_marker", "pandemic_hatch", "pandemic_terms" (how
    a comparison shows the pandemic).
    """
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch

    pan = pandemic_text(cfg)
    out: list[tuple[Any, str]] = []
    for item in items:
        if item == "soto_band":
            out.append((Patch(facecolor=FOCAL_WASH, edgecolor=FOCAL_EDGE, linewidth=1.1),
                        period_label(cfg, "focal")))  # fmt: skip
        elif item == "pandemic_band":
            out.append((Patch(facecolor="none", edgecolor=MUTED, hatch=PANDEMIC_PATTERN,
                              linewidth=0), f"Pandemia, emergencia sanitaria ({pan})"))  # fmt: skip
        elif item == "format_line":
            out.append((Line2D([], [], color=MUTED, linewidth=0.9, linestyle=(0, (1.5, 2.5))),
                        "Cambio de formato"))  # fmt: skip
        elif item == "periods":
            for p in PERIODS:
                out.append((Patch(facecolor=PERIOD_COLORS[p], linewidth=0),
                            period_label(cfg, p)))  # fmt: skip
        elif item.startswith("period:"):
            p = item.removeprefix("period:")
            out.append((Patch(facecolor=PERIOD_COLORS[p], linewidth=0), period_label(cfg, p)))
        elif item == "pandemic_marker":
            out.append((Line2D([], [], linestyle="none", marker="o", markersize=6.5,
                               markerfacecolor="none", markeredgecolor=INK_2,
                               markeredgewidth=1.0), f"Hueco: en la pandemia ({pan})"))  # fmt: skip
        elif item == "pandemic_hatch":
            out.append((Patch(facecolor=REFERENCE, edgecolor=SURFACE, hatch=PANDEMIC_PATTERN,
                              linewidth=0), f"Rayado: en la pandemia ({pan})"))  # fmt: skip
        elif item == "pandemic_terms":
            out.append((Patch(facecolor=SURFACE, edgecolor=REFERENCE, hatch="////", linewidth=0.6),
                        "Rayado: término del léxico de pandemia"))  # fmt: skip
        elif item == "v1_marker":  # figure 7
            out.append((Line2D([], [], linestyle="none", marker="D", markersize=5.5,
                               markerfacecolor=SURFACE, markeredgecolor=REFERENCE,
                               markeredgewidth=1.2),
                        "Rombo gris: núcleo v1 (robustez)"))  # fmt: skip
        elif item == "reference_ring":  # figure 8
            out.append((Line2D([], [], linestyle="none", marker="o", markersize=6.5,
                               markerfacecolor=SURFACE, markeredgecolor=INK,
                               markeredgewidth=1.2), "Referencia (k = −1), fija en 0"))  # fmt: skip
        elif item == "other_format":  # figure 8
            out.append((Line2D([], [], linestyle="none", marker="o", markersize=6.5,
                               color=mpl.colors.to_rgba(REFERENCE, 0.45)),
                        "Tenue: minuta en otro formato que la de referencia"))  # fmt: skip
        elif item == "null_hist":  # figure 9
            out.append((Patch(facecolor=mpl.colors.to_rgba(REFERENCE, 0.45), linewidth=0),
                        "500 fechas de corte aleatorias"))  # fmt: skip
        elif item == "board_ticks":  # figure 9
            out.append((Line2D([], [], color=INK_2, linewidth=1.2, marker="|", markersize=9,
                               linestyle="none"),
                        "Otros cambios de la Junta (fechas verificadas)"))  # fmt: skip
        elif item == "observed_line":  # figure 9
            out.append((Line2D([], [], color=ORANGE, linewidth=2.2),
                        "Corte real: entrada o salida de Soto"))  # fmt: skip
        else:
            raise ValueError(f"unknown legend item {item!r}")
    return out


def _legend_rows(pairs: list[tuple[Any, str]], width_in: float) -> list[list[tuple[Any, str]]]:
    rows: list[list[tuple[Any, str]]] = [[]]
    used = 0.0
    for h, lab in pairs:
        w = len(lab) * LEGEND_PT * 0.5 / 72 + 0.55
        if rows[-1] and used + w > width_in:
            rows.append([])
            used = 0.0
        rows[-1].append((h, lab))
        used += w
    return rows


def header_legend(fig: Figure, cfg: Config, lay: Layout, items: Sequence[str], y_in: float,
                  x_in: float = 0.45) -> float:  # fmt: skip
    """Key rows from `y_in` (inches from the bottom) downwards; returns the next free y."""
    rows = _legend_rows(legend_handles(cfg, items), lay.width - 2 * x_in)
    for row in rows:
        leg = fig.legend(
            [h for h, _ in row], [lab for _, lab in row], loc="center left",
            bbox_to_anchor=(x_in / lay.width - 0.006, (y_in - 0.09) / lay.height), ncol=len(row),
            fontsize=LEGEND_PT, frameon=False, handlelength=1.6, handleheight=0.9,
            columnspacing=1.4, handletextpad=0.5, borderaxespad=0, borderpad=0,
        )  # fmt: skip
        for t in leg.get_texts():
            t.set_color(INK_2)
        y_in -= LEGEND_PT * 1.75 / 72
    return y_in


def mark_format_changes(ax: Axes, spans: Sequence[Span]) -> None:
    """Thin dotted verticals at the start of every format regime but the first."""
    for s in spans[1:]:
        ax.axvline(s.start, color=MUTED, linewidth=0.9, linestyle=(0, (1.5, 2.5)), zorder=1)


def context_strip(ax: Axes, cfg: Config, spans: Sequence[Span], lay: Layout) -> None:
    """Timeline strip above the panels: focal period on top, format regimes below.

    Rows (y from 0 to 5): format blocks in 0-1.8, names of blocks too short to hold
    their name in 2.0-2.8 (with a short leader), the pandemic window in 3.0-3.6
    (hatched bar, label to its right) and the focal period in 4.0-5.0.
    """
    ax.set_ylim(0, 5)
    ax.set_axis_off()
    pandemic = pandemic_span(cfg)
    if pandemic is not None:
        ax.fill_between(
            [pandemic.start, pandemic.end], 3.05, 3.55, facecolor="none",
            edgecolor=PANDEMIC_HATCH, hatch=PANDEMIC_PATTERN, linewidth=0,
        )  # fmt: skip
        ax.text(
            pandemic.end + pd.Timedelta(days=40),
            3.3,
            f"Pandemia ({fmt_month(pandemic.start)} – {fmt_month(pandemic.end)})",
            ha="left",
            va="center",
            fontsize=8.5,
            color=INK_2,
            clip_on=False,
        )
    focal = focal_span(cfg)
    ax.fill_between([focal.start, focal.end], 3.85, 4.25, color=ORANGE, linewidth=0)
    ax.text(
        focal.start + (focal.end - focal.start) / 2,
        4.35,
        focal.label,
        ha="center",
        va="bottom",
        fontsize=9.5,
        color=INK,
        clip_on=False,
    )
    x0, x1 = ax.get_xlim()
    days_per_in = (x1 - x0) / (ax.get_position().width * lay.width)
    fs = 8.5
    for s in spans:
        a, b = mpl.dates.date2num(s.start), mpl.dates.date2num(s.end)
        # 1-day inset on each side leaves a thin surface gap between neighbours
        ax.fill_between(
            [a + 1.5 * days_per_in / 72, b - 1.5 * days_per_in / 72],
            0.0,
            1.8,
            color=BAND,
            linewidth=0,
        )
        text_w_in = len(s.label) * fs * 0.55 / 72 + 0.1
        mid = a + (b - a) / 2
        if (b - a) / days_per_in >= text_w_in:
            ax.text(mid, 0.9, s.label, ha="center", va="center", fontsize=fs, color=INK_2)
        else:
            ax.plot([mid, mid], [1.2, 2.05], color=MUTED, linewidth=0.6)
            ax.text(mid, 2.1, s.label, ha="center", va="bottom", fontsize=fs, color=INK_2)


def year_axis(ax: Axes, lay: Layout, first: pd.Timestamp, last: pd.Timestamp) -> None:
    """Yearly ticks (every second year in portrait), labelled with the year."""
    step = 2 if lay.portrait else 1
    years = range(first.year + (1 if first.month > 1 else 0), last.year + 1)
    ticks = [pd.Timestamp(y, 1, 1) for y in years if (y - years.start) % step == 0]
    ax.set_xticks(ticks)
    ax.set_xticklabels([str(t.year) for t in ticks])
    pad = pd.Timedelta(days=60)
    ax.set_xlim(first - pad, last + pad)


SERIES_LEGEND = ("soto_band", "pandemic_band", "format_line")


def time_series_grid(
    cfg: Config,
    lay: Layout,
    title: str,
    subtitle: str,
    n_panels: int,
    first: pd.Timestamp,
    last: pd.Timestamp,
    right: float = 0.35,
    left: float | None = None,
    note: str | None = None,
) -> tuple[Figure, list[Axes]]:
    """Context strip plus `n_panels` stacked time panels sharing the x axis.

    `note` replaces the default base note (`viz.base_note`) for figures with another base.

    The key under the subtitle explains the Soto band, the pandemic hatch and the
    format lines (D40).
    """
    fig, axes = new_figure(
        cfg,
        lay,
        title,
        subtitle,
        nrows=n_panels + 1,
        first_row_in=1.0,
        sharex=True,
        hspace=0.42 if n_panels > 1 else 0.3,
        left=left if left is not None else (0.9 if lay.portrait else 0.95),
        right=right,
        note=note,
        legend=SERIES_LEGEND if pandemic_span(cfg) else ("soto_band", "format_line"),
    )
    ax_list = list(axes[:, 0])
    # the strip shares x with the panels but is drawn last, once the limits are final
    year_axis(ax_list[-1], lay, first, last)
    for ax in ax_list[1:-1]:
        ax.tick_params(labelbottom=False)
    spans = format_spans(cfg, first, last)
    for ax in ax_list[1:]:
        shade_focal(ax, cfg)
        shade_pandemic(ax, cfg)
        mark_format_changes(ax, spans)
    context_strip(ax_list[0], cfg, spans, lay)
    return fig, ax_list[1:]


def rolling_median(series: pd.Series, window: int) -> pd.Series:
    return series.rolling(window, center=True, min_periods=max(2, window // 2)).median()


def series_with_trend(
    ax: Axes,
    dates: pd.Series,
    values: pd.Series,
    window: int,
    color: str = SERIES,
) -> None:
    """Each meeting as a ringed dot, and its centred rolling median as a 2 px line."""
    ok = values.notna()
    ax.plot(
        dates[ok],
        values[ok],
        linestyle="none",
        marker="o",
        markersize=4.6,
        markerfacecolor=mpl.colors.to_rgba(color, 0.45),
        markeredgecolor=SURFACE,
        markeredgewidth=0.9,
        zorder=3,
    )
    ax.plot(
        dates[ok],
        rolling_median(values[ok].reset_index(drop=True), window).values,
        color=color,
        linewidth=2.2,
        zorder=4,
    )


def lower_first(text: str) -> str:
    """'Periodo de Carolina Soto en la Junta' -> 'periodo de Carolina Soto en la Junta'.

    A label that starts with a proper name ('Soto antes de la pandemia') stays as is.
    """
    if text.split(" ", 1)[0] in PROPER_NAMES:
        return text
    return text[:1].lower() + text[1:]


PROPER_NAMES = {"Soto", "Carolina"}


def upper_first(text: str) -> str:
    return text[:1].upper() + text[1:]


def end_labels(ax: Axes, x: Any, items: Sequence[tuple[float, str]], min_gap_frac: float) -> None:
    """Direct labels at the right end of lines, pushed apart vertically if they collide.

    `items` are (y, text); `min_gap_frac` is the minimum gap as a fraction of the y range.
    A thin leader joins a label to its line end when it had to move.
    """
    y0, y1 = ax.get_ylim()
    gap = (y1 - y0) * min_gap_frac
    order = sorted(items)
    placed: list[float] = []
    for y, _ in order:
        placed.append(max(y, placed[-1] + gap) if placed else y)
    for (y, text), py in zip(order, placed, strict=True):
        moved = abs(py - y) > 1e-9
        ax.annotate(
            text,
            xy=(x, y),
            xytext=(14, py),
            textcoords=("offset points", "data"),
            ha="left",
            va="center",
            fontsize=10.5,
            fontweight="semibold",
            color=INK,
            annotation_clip=False,
            arrowprops={
                "arrowstyle": "-",
                "color": MUTED,
                "linewidth": 0.6,
                "shrinkA": 0,
                "shrinkB": 4,
            }
            if moved
            else None,
        )
