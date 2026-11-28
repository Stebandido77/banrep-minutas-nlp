"""Finer units of analysis (docs/decisiones.md D24).

- Segment: consecutive, non-overlapping blocks of `features.segment_size` tokens of
  the comparable core; the incomplete rest of each minute is dropped. All segments
  have the same length, so TTR is comparable across them. MATTR uses a window of
  `features.segment_mattr_window`: with a window equal to the segment it would be
  the TTR again.
- Paragraph: sentence length, Fernández-Huerta, numeric and technical density. No
  lexical diversity: most paragraphs are shorter than the MATTR window (D24).

Writes data/processed/segments_core.csv, paragraph_metrics.csv and
segment_contrasts.csv. Period contrasts are descriptive: a cluster bootstrap by
minute gives an interval, but controls and placebos are Phase 5.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from math import isnan, nan
from pathlib import Path
from typing import Any

from banrep_minutas import features as f
from banrep_minutas.config import Config
from banrep_minutas.metrics import (
    VARIANTS,
    Settings,
    load_inputs,
    load_lexicons,
    select_sentences,
)

UNIT_META = ["minute_id", "meeting_date", "regime", "format_regime", "transition"]
SEGMENT_VARIANTS = tuple(v for v in VARIANTS if v.scope == "core")


def segment_rows(
    meta: dict[str, Any], sentences: Sequence[dict[str, Any]], settings: Settings
) -> list[dict[str, Any]]:
    """TTR and MATTR of every full segment of the core, in each core variant."""
    out = []
    for v in SEGMENT_VARIANTS:
        chosen = select_sentences(sentences, v, settings.excluded_blocks)
        tokens = [t for s in chosen for t in s["tokens"].split()]
        for i, seg in enumerate(f.segments(tokens, settings.segment_size)):
            out.append(
                {
                    **{c: meta.get(c) for c in UNIT_META},
                    "variant": v.name,
                    "segment_idx": i,
                    "n_tokens": len(seg),
                    "ttr": f.ttr(seg),
                    "mattr": f.mattr(seg, settings.segment_mattr_window),
                }
            )
    return out


def paragraph_rows(
    meta: dict[str, Any],
    sentences: Sequence[dict[str, Any]],
    lexicon: frozenset[f.Term],
    settings: Settings,
) -> list[dict[str, Any]]:
    """Per paragraph (blocks in `excluded_blocks` left out): metrics without lexical
    diversity, with all sentences (`_all`) and without boilerplate (`_clean`)."""
    by_par: dict[int, list[dict[str, Any]]] = {}
    for s in sentences:
        if s["block"] in settings.excluded_blocks:
            continue
        by_par.setdefault(int(s["paragraph_idx"]), []).append(s)
    out = []
    for idx in sorted(by_par):
        group = by_par[idx]
        row: dict[str, Any] = {
            **{c: meta.get(c) for c in UNIT_META},
            "paragraph_idx": idx,
            "block": group[0]["block"],
            "in_core": bool(group[0]["in_core"]),
            "n_boilerplate_sentences": sum(bool(s["boilerplate"]) for s in group),
        }
        for suffix, chosen in (
            ("all", group),
            ("clean", [s for s in group if not s["boilerplate"]]),
        ):
            tokens = [t for s in chosen for t in s["tokens"].split()]
            lengths = [int(s["n_tokens"]) for s in chosen]
            n, n_sent = len(tokens), sum(1 for x in lengths if x > 0)
            row[f"n_tokens_{suffix}"] = n
            row[f"n_sentences_{suffix}"] = n_sent
            row[f"mean_sentence_length_{suffix}"] = f.mean_sentence_length(lengths)
            row[f"fernandez_huerta_{suffix}"] = f.fernandez_huerta(
                sum(int(s["n_syllables"]) for s in chosen), n, n_sent
            )
            row[f"numeric_density_{suffix}"] = f.per_100_tokens(
                sum(int(s["n_numbers"]) for s in chosen), n
            )
            row[f"technical_density_{suffix}"] = f.per_100_tokens(
                len(f.lexicon_matches(tokens, lexicon)), n
            )
        out.append(row)
    return out


# --------------------------------------------------------------------------
# Period contrasts with a cluster bootstrap by minute
# --------------------------------------------------------------------------


def _mean(xs: Sequence[float]) -> float:
    return sum(xs) / len(xs) if xs else nan


def _clean(x: Any) -> bool:
    return x is not None and not (isinstance(x, float) and isnan(x))


def cluster_contrast(
    units: Sequence[dict[str, Any]],
    value: str,
    a: str,
    b: str,
    reps: int,
    seed: int,
    cluster: str = "minute_id",
    group: str = "regime",
) -> dict[str, Any]:
    """Mean of `value` in group `b` minus group `a`, over units, with a 95% interval
    from resampling whole clusters (minutes) within each group.

    Units of one minute are not independent, so resampling units would understate
    the uncertainty. Returns NaN when a group is empty.
    """
    clusters: dict[str, dict[str, list[float]]] = {a: {}, b: {}}
    for u in units:
        g = u[group]
        if g in clusters and _clean(u[value]):
            clusters[g].setdefault(u[cluster], []).append(float(u[value]))
    if not clusters[a] or not clusters[b]:
        return {"diff": nan, "ci_low": nan, "ci_high": nan, "n_a": 0, "n_b": 0}

    def mean_of(cl: Sequence[list[float]]) -> float:
        return _mean([x for c in cl for x in c])

    ca, cb = list(clusters[a].values()), list(clusters[b].values())
    diff = mean_of(cb) - mean_of(ca)
    rng = random.Random(seed)
    draws = sorted(
        mean_of(rng.choices(cb, k=len(cb))) - mean_of(rng.choices(ca, k=len(ca)))
        for _ in range(reps)
    )
    lo, hi = draws[int(0.025 * (reps - 1))], draws[int(0.975 * (reps - 1))]
    return {
        "diff": diff,
        "ci_low": lo,
        "ci_high": hi,
        "n_a": len(ca),
        "n_b": len(cb),
        "units_a": sum(len(c) for c in ca),
        "units_b": sum(len(c) for c in cb),
    }


def contrast_table(
    units: Sequence[dict[str, Any]],
    measures: Sequence[tuple[str, str, str]],
    reps: int,
    seed: int,
) -> list[dict[str, Any]]:
    """focal - pre and post - focal for each (label, variant, column) measure, overall
    and within each format regime where both periods have minutes."""
    out = []
    formats = sorted({u["format_regime"] for u in units})
    for label, variant, column in measures:
        subset = [u for u in units if u.get("variant", variant) == variant]
        for scope in ["all", *formats]:
            pool = subset if scope == "all" else [u for u in subset if u["format_regime"] == scope]
            for a, b in (("pre", "focal"), ("focal", "post")):
                c = cluster_contrast(pool, column, a, b, reps, seed)
                if c["n_a"] == 0 or c["n_b"] == 0:
                    continue
                out.append(
                    {
                        "measure": label,
                        "variant": variant,
                        "format_regime": scope,
                        "contrast": f"{b} - {a}",
                        **c,
                    }
                )
    return out


@dataclass(frozen=True)
class UnitsResult:
    segments: Path
    paragraphs: Path
    contrasts: Path
    segment_rows: list[dict[str, Any]]
    paragraph_rows: list[dict[str, Any]]
    contrast_rows: list[dict[str, Any]]


def build_unit_tables(cfg: Config, minute_rows: Sequence[dict[str, Any]]) -> UnitsResult:
    """Segment and paragraph tables, and the period contrasts at minute and segment
    level (`minute_rows` are the rows of metrics_by_minute)."""
    import pandas as pd

    settings = Settings.from_config(cfg)
    meta, by_minute = load_inputs(cfg)
    lexicons, _ = load_lexicons(cfg)
    seg, par = [], []
    for m in meta.to_dict("records"):
        sentences = by_minute.get(m["minute_id"], [])
        seg += segment_rows(m, sentences, settings)
        par += paragraph_rows(m, sentences, lexicons["technical"], settings)

    analysis = cfg.raw.get("analysis", {})
    reps, seed = int(analysis.get("bootstrap_reps", 2000)), cfg.random_seed
    minute_units = [
        {**r, "variant": v.name, "mtld": r[f"mtld_{v.name}"], "mattr": r[f"mattr_{v.name}"]}
        for r in minute_rows
        for v in SEGMENT_VARIANTS
    ]
    contrasts = contrast_table(
        minute_units,
        [(f"minute {m}", v.name, m) for m in ("mtld", "mattr") for v in SEGMENT_VARIANTS],
        reps,
        seed,
    ) + contrast_table(
        seg,
        [(f"segment {m}", v.name, m) for m in ("ttr", "mattr") for v in SEGMENT_VARIANTS],
        reps,
        seed,
    )

    processed = cfg.path("processed")
    processed.mkdir(parents=True, exist_ok=True)
    paths = {
        "segments": processed / "segments_core.csv",
        "paragraphs": processed / "paragraph_metrics.csv",
        "contrasts": processed / "segment_contrasts.csv",
    }
    for key, data in (("segments", seg), ("paragraphs", par), ("contrasts", contrasts)):
        pd.DataFrame(data).to_csv(paths[key], index=False, float_format="%.6g", lineterminator="\n")
    return UnitsResult(
        paths["segments"], paths["paragraphs"], paths["contrasts"], seg, par, contrasts
    )
