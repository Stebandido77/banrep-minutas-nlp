"""Figure 30: the timeline that every other figure refers to (D40).

Top panel, the whole sample: the three periods around Carolina Soto's time on the
Board, the pandemic window, the format regimes and one mark per minute, with the
number of minutes of each stretch. Bottom panel, a zoom on 2020-2021: the changes of
the Board in 2021, drawn only when their date is verified in config.yaml
(`board_events`, `verified: true`, D30).

Counts leave out the transition minutes (the first one of each period), as every
comparison does.
"""

from __future__ import annotations

from dataclasses import dataclass

import matplotlib as mpl
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from banrep_minutas.config import BoardEvent, Config
from banrep_minutas.viz import style as st

PERIODS = st.PERIODS
ZOOM = (pd.Timestamp("2020-07-01"), pd.Timestamp("2021-12-31"))
EVENT_YEAR = 2021
ROLE_NAMES = {"codirector": "codirector", "gerente": "gerente general",
              "minhacienda": "ministro de Hacienda"}  # fmt: skip


@dataclass(frozen=True)
class Stretch:
    label: str
    start: pd.Timestamp
    end: pd.Timestamp
    n_minutes: int


def _base(minutes: pd.DataFrame) -> pd.DataFrame:
    return minutes[~minutes["transition"].astype(bool)]


def period_stretches(minutes: pd.DataFrame, cfg: Config) -> dict[str, Stretch]:
    """Before, during and after the Soto period, with their minutes (no transition)."""
    f = st.focal_span(cfg)
    first, last = minutes["meeting_date"].min(), minutes["meeting_date"].max()
    bounds = {"pre": (first, f.start), "focal": (f.start, f.end), "post": (f.end, last)}
    n = _base(minutes)["regime"].value_counts()
    return {
        p: Stretch(st.period_label(cfg, p, short=True), a, b, int(n.get(p, 0)))
        for p, (a, b) in bounds.items()
    }


def pandemic_counts(minutes: pd.DataFrame, cfg: Config) -> dict[str, int]:
    """Minutes inside the pandemic window, by period (no transition)."""
    b = _base(minutes)
    pan = st.pandemic_mask(b["meeting_date"], cfg)
    return {p: int(((b["regime"] == p).to_numpy() & pan).sum()) for p in PERIODS}


def format_stretches(minutes: pd.DataFrame, cfg: Config) -> list[Stretch]:
    first, last = minutes["meeting_date"].min(), minutes["meeting_date"].max()
    n = _base(minutes)["format_regime"].value_counts()
    labels = cfg.raw["viz"]["format_labels"]
    out = []
    for s in st.format_spans(cfg, first, last):
        key = next((k for k, v in labels.items() if v == s.label), s.label)
        out.append(Stretch(s.label, s.start, s.end, int(n.get(key, 0))))
    return out


def board_changes(cfg: Config, year: int = EVENT_YEAR) -> list[tuple[pd.Timestamp, str]]:
    """Verified Board changes of `year`, grouped by date: (date, label)."""
    events: dict[pd.Timestamp, list[BoardEvent]] = {}
    for e in cfg.board_events:
        if e.verified and e.date.year == year:
            events.setdefault(pd.Timestamp(e.date), []).append(e)
    out = []
    for d in sorted(events):
        parts = []
        for kind, verb in (("exit", "Sale"), ("entry", "Entra")):
            evs = [e for e in events[d] if e.kind == kind]
            if not evs:
                continue
            roles = {e.role for e in evs}
            names = " y ".join(e.member for e in evs)
            role = ROLE_NAMES.get(next(iter(roles)), "") if len(roles) == 1 else ""
            plural = "n" if len(evs) > 1 else ""
            role_txt = f" ({role}{'es' if plural and role == 'codirector' else ''})" if role else ""
            parts.append(f"{verb}{plural} {names}{role_txt}")
        out.append((d, "\n".join(parts)))
    return out


def _row_label(ax: Axes, y: float, text: str) -> None:
    ax.text(-0.008, y, text, transform=mpl.transforms.blended_transform_factory(ax.transAxes,
            ax.transData), ha="right", va="center", fontsize=9.5, color=st.INK_2)  # fmt: skip


def _block_text(
    ax: Axes, a: pd.Timestamp, b: pd.Timestamp, y: float, text: str, lay: st.Layout,
    color: str = st.INK, fs: float = 9.0, above: float | None = None,
) -> None:  # fmt: skip
    """Text centred in a block, or above it with a leader when the block is too narrow."""
    x0, x1 = ax.get_xlim()
    days_per_in = (x1 - x0) / (ax.get_position().width * lay.width)
    width_in = (mpl.dates.date2num(b) - mpl.dates.date2num(a)) / days_per_in
    lines = text.split("\n")
    need_in = max(len(t) for t in lines) * fs * 0.52 / 72 + 0.08
    mid = a + (b - a) / 2
    if width_in >= need_in or above is None:
        ax.text(mid, y, text, ha="center", va="center", fontsize=fs, color=color,
                linespacing=1.15)  # fmt: skip
    else:
        ax.plot([mid, mid], [y + 0.2, above - 0.05], color=st.MUTED, linewidth=0.6)
        ax.text(mid, above, text.replace("\n", " · "), ha="center", va="bottom",
                fontsize=fs - 0.5, color=st.INK_2)  # fmt: skip


def plot_timeline(minutes: pd.DataFrame, cfg: Config, lay: st.Layout) -> Figure:
    periods = period_stretches(minutes, cfg)
    pan = pandemic_counts(minutes, cfg)
    pspan = st.pandemic_span(cfg)
    n_trans = int(minutes["transition"].astype(bool).sum())
    fig, axes = st.new_figure(
        cfg,
        lay,
        "Línea de tiempo: el periodo de Carolina Soto en la Junta y lo que pasó alrededor",
        "Arriba, toda la muestra: los tres periodos, la pandemia, los formatos de las minutas y "
        "una marca por minuta, con el número de minutas de cada tramo. Abajo, 2020 y 2021 con "
        "los cambios de la Junta de 2021 cuya fecha está verificada. Las minutas son textos "
        f"colectivos de la Junta. Conteos sin las {n_trans} minutas de transición.",
        nrows=2,
        ncols=1,
        height_ratios=[1.25, 1],
        hspace=0.42,
        left=1.35 if lay.portrait else 1.45,
        right=0.45,
        note="",
        legend=("periods", "pandemic_band", "pandemic_marker"),
    )
    ax, zx = axes[0, 0], axes[1, 0]
    first, last = minutes["meeting_date"].min(), minutes["meeting_date"].max()
    st.year_axis(ax, lay, first, last)
    for a in (ax, zx):
        a.grid(False)
        a.set_yticks([])
        a.spines["left"].set_visible(False)

    # rows of the overview, top to bottom
    y_per, y_pan, y_fmt, y_min = 4.3, 3.2, 2.0, 0.8
    ax.set_ylim(0.3, 4.8)
    for p, s in periods.items():
        alpha = 1.0 if p == "focal" else 0.6
        fill = mpl.colors.to_rgba(st.PERIOD_COLORS[p], alpha)
        ax.fill_between([s.start, s.end], y_per - 0.42, y_per + 0.42, color=fill, linewidth=0)
        if p != "pre":  # surface gap between neighbouring periods
            ax.plot([s.start, s.start], [y_per - 0.42, y_per + 0.42], color=st.SURFACE,
                    linewidth=2)  # fmt: skip
        txt = f"{s.label}\n{s.n_minutes} minutas"
        _block_text(ax, s.start, s.end, y_per, txt, lay,
                    color="white" if p == "focal" else st.INK, fs=9.5)  # fmt: skip
    _row_label(ax, y_per, "Periodo")
    if pspan is not None:
        mpl.rcParams["hatch.linewidth"] = 0.6
        ax.fill_between([pspan.start, pspan.end], y_pan - 0.3, y_pan + 0.3, facecolor="none",
                        edgecolor=st.MUTED, hatch=st.PANDEMIC_PATTERN, linewidth=0)  # fmt: skip
        ax.text(pspan.start - pd.Timedelta(days=45), y_pan,
                f"{pan['focal']} minutas en el periodo de Soto y {pan['post']} después",
                ha="right", va="center", fontsize=9, color=st.INK_2)  # fmt: skip
        _row_label(ax, y_pan, "Pandemia")
    for s in format_stretches(minutes, cfg):
        ax.fill_between([s.start + pd.Timedelta(days=6), s.end - pd.Timedelta(days=6)],
                        y_fmt - 0.4, y_fmt + 0.4, color=st.BAND, linewidth=0)  # fmt: skip
        _block_text(ax, s.start, s.end, y_fmt, f"{s.label}\n{s.n_minutes}", lay,
                    color=st.INK_2, fs=8.5, above=y_fmt + 0.5)  # fmt: skip
    _row_label(ax, y_fmt, "Formato")
    _minute_marks(ax, minutes, cfg, y_min, 0.28)
    _row_label(ax, y_min, "Minutas")

    # zoom on 2020-2021
    z0, z1 = ZOOM
    zx.set_xlim(z0, z1)
    st.shade_focal(zx, cfg)
    st.shade_pandemic(zx, cfg)
    sub = minutes[(minutes["meeting_date"] >= z0) & (minutes["meeting_date"] <= z1)]
    zx.set_ylim(-0.2, 5.5)
    _minute_marks(zx, sub, cfg, 0.35, 0.22)
    for s in st.format_spans(cfg, first, last):
        if z0 < s.start < z1:
            zx.axvline(s.start, color=st.MUTED, linewidth=0.9, linestyle=(0, (1.5, 2.5)))
            zx.text(s.start + pd.Timedelta(days=4), 5.4, f"Formato «{s.label.lower()}»",
                    fontsize=8.5, color=st.INK_2, va="top")  # fmt: skip
    n_levels = 8 if lay.portrait else 6
    levels = tuple(float(v) for v in np.linspace(4.4, 1.0, n_levels))
    fs = 8 if lay.portrait else 8.5
    days_per_in = (z1 - z0).days / (zx.get_position().width * lay.width)
    placed: dict[float, list[tuple[float, float]]] = {lv: [] for lv in levels}
    for d, text in board_changes(cfg):
        width = max(len(t) for t in text.split("\n")) * fs * 0.56 / 72 * days_per_in + 8
        right = d > z0 + (z1 - z0) * 0.6  # late events: label to the left of the stem
        x0 = (d - z0).days - (width if right else 0)
        span = (x0, x0 + width)

        def overlap(lv: float, span: tuple[float, float] = span) -> float:
            return sum(max(0.0, min(span[1], b) - max(span[0], a)) for a, b in placed[lv])

        y = min(levels, key=lambda lv: (overlap(lv) > 0, overlap(lv)))
        placed[y].append(span)
        zx.plot([d, d], [0.62, y], color=st.INK_2, linewidth=0.8, zorder=3)
        zx.plot([d], [y], marker="o", markersize=4.5, color=st.INK, zorder=4)
        zx.text(d + pd.Timedelta(days=-3 if right else 3), y, text,
                ha="right" if right else "left", va="center", fontsize=fs, color=st.INK,
                linespacing=1.1, zorder=5,
                bbox={"boxstyle": "square,pad=0.08", "facecolor": st.SURFACE,
                      "edgecolor": "none", "alpha": 0.85})  # fmt: skip
    months = pd.date_range(z0, z1, freq="3MS")
    zx.set_xticks(months)
    zx.set_xticklabels([st.fmt_month(m) for m in months], fontsize=9)
    st.panel_title(zx, f"Cambios de la Junta en {EVENT_YEAR}, solo con fecha verificada",
                   "puntos: cada minuta")  # fmt: skip
    st.panel_title(ax, "Toda la muestra")
    return fig


def _minute_marks(ax: Axes, minutes: pd.DataFrame, cfg: Config, y: float, h: float) -> None:
    """One mark per minute: period colour, hollow inside the pandemic window."""
    for p in PERIODS:
        part = minutes[minutes["regime"] == p]
        pan = st.pandemic_mask(part["meeting_date"], cfg)
        st.period_points(ax, part["meeting_date"], np.full(len(part), y), p, pan, s=26,
                         alpha=0.95 if p == "focal" else 0.75, zorder=4)  # fmt: skip


def alt_timeline(minutes: pd.DataFrame, cfg: Config) -> str:
    periods = period_stretches(minutes, cfg)
    pan = pandemic_counts(minutes, cfg)
    p = st.pandemic_span(cfg)
    fmts = format_stretches(minutes, cfg)
    changes = board_changes(cfg)
    n_trans = int(minutes["transition"].astype(bool).sum())
    return (
        "Línea de tiempo de las minutas de la Junta Directiva del Banco de la República en dos "
        "paneles. Arriba, toda la muestra: "
        + "; ".join(
            f"{st.lower_first(st.period_label(cfg, k))}, {s.n_minutes} minutas"
            for k, s in periods.items()
        )
        + f". La pandemia (emergencia sanitaria, {st.fmt_month(p.start)} a "
        f"{st.fmt_month(p.end)}) abarca {pan['focal']} minutas del periodo de Soto y "
        f"{pan['post']} posteriores. Formatos de las minutas: "
        + ", ".join(
            f"{s.label.lower()} desde {st.fmt_month(s.start)} ({s.n_minutes} minutas)" for s in fmts
        )
        + f". Una marca por minuta, hueca en la pandemia. Conteos sin las {n_trans} minutas de "
        f"transición. Abajo, 2020 y 2021 con los cambios de la Junta de {EVENT_YEAR} cuya fecha "
        "está verificada: "
        + "; ".join(f"{st.fmt_month(d)}: {t.replace(chr(10), '; ')}" for d, t in changes)
        + ". Las minutas son textos colectivos de la Junta."
    )
