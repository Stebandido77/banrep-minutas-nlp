"""Pandemic vocabulary: continuous control and lexical robustness (docs/decisiones.md D32).

- Lexicon: `lexicons/pandemic_terms.csv`, written before looking at any result,
  from the WHO naming of the disease, Colombian health-emergency norms and general
  epidemiological vocabulary. Ambiguous economic words ("reactivación", "cierre",
  "emergencia" alone) are left out on purpose.
- Control: share of pandemic tokens in the comparable core without boilerplate
  (per 100 tokens), one value per minute.
- Lexical robustness: MTLD, MATTR and segment TTR recomputed on the same core with
  the pandemic terms removed. Removing tokens joins the words around them, which
  can only matter where a term was removed.

Writes data/processed/pandemic_by_minute.csv and segments_core_no_pandemic.csv
(numbers only, no text) and fills the count columns of the lexicon.
"""

from __future__ import annotations

import csv
from collections.abc import Sequence
from dataclasses import dataclass
from math import nan
from pathlib import Path
from typing import Any

from banrep_minutas import features as f
from banrep_minutas.config import Config
from banrep_minutas.metrics import (
    VARIANTS,
    Settings,
    lexicon_sha256,
    load_inputs,
    load_lexicon,
    select_sentences,
)

CORE = next(v for v in VARIANTS if v.name == "core_clean")
FULL_ALL = next(v for v in VARIANTS if v.name == "full_all")
CORE_ALL = next(v for v in VARIANTS if v.name == "core_all")


@dataclass(frozen=True)
class PandemicResult:
    minutes: Path
    segments: Path
    lexicon_sha256: str
    n_minutes_with_terms: int


def lexicon_path(cfg: Config) -> Path:
    return cfg.root / cfg.raw["features"]["pandemic_lexicon"]


def minute_values(
    tokens: Sequence[str], lexicon: frozenset[f.Term], settings: Settings
) -> dict[str, Any]:
    """Pandemic share of `tokens` and lexical diversity without the pandemic terms."""
    matches = f.lexicon_matches(tokens, lexicon)
    kept = f.remove_lexicon_terms(tokens, lexicon)
    n, k = len(tokens), len(kept)
    return {
        "n_tokens_core_clean": n,
        "n_pandemic_terms": len(matches),
        "n_pandemic_tokens": n - k,
        "pandemic_share": f.per_100_tokens(n - k, n),
        "n_tokens_no_pandemic": k,
        "mtld_no_pandemic": (
            nan if k < settings.mtld_min_tokens else f.mtld(kept, settings.mtld_threshold)
        ),
        "mattr_no_pandemic": nan
        if k < settings.mattr_window
        else f.mattr(kept, settings.mattr_window),
    }


def segment_values(
    tokens: Sequence[str], lexicon: frozenset[f.Term], settings: Settings
) -> list[dict[str, Any]]:
    kept = f.remove_lexicon_terms(tokens, lexicon)
    return [
        {"segment_idx": i, "n_tokens": len(seg), "ttr": f.ttr(seg)}
        for i, seg in enumerate(f.segments(kept, settings.segment_size))
    ]


def lexicon_counts(
    rows: Sequence[dict[str, str]], by_minute: dict[str, list[dict[str, Any]]], settings: Settings
) -> list[dict[str, str]]:
    """Fill `n_minutes_core` and `n_minutes_full` (minutes where each term appears)."""
    out = []
    for r in rows:
        term = f.compile_lexicon([r["term"]])
        counts = {}
        for col, variant in (("n_minutes_core", CORE_ALL), ("n_minutes_full", FULL_ALL)):
            n = 0
            for sentences in by_minute.values():
                chosen = select_sentences(sentences, variant, settings.excluded_blocks)
                tokens = [t for s in chosen for t in s["tokens"].split()]
                n += bool(f.lexicon_matches(tokens, term))
            counts[col] = str(n)
        out.append({**r, **counts})
    return out


def write_lexicon(path: Path, rows: Sequence[dict[str, str]]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def build_pandemic_tables(cfg: Config) -> PandemicResult:
    import pandas as pd

    settings = Settings.from_config(cfg)
    meta, by_minute = load_inputs(cfg)
    path = lexicon_path(cfg)
    rows = lexicon_counts(load_lexicon(path), by_minute, settings)
    write_lexicon(path, rows)  # counts are informative; they do not change the terms
    lexicon = f.compile_lexicon(r["term"] for r in rows)
    digest = lexicon_sha256(path)
    minute_rows, segment_rows = [], []
    for m in meta.to_dict("records"):
        chosen = select_sentences(by_minute.get(m["minute_id"], []), CORE, settings.excluded_blocks)
        tokens = [t for s in chosen for t in s["tokens"].split()]
        minute_rows.append(
            {"minute_id": m["minute_id"], "meeting_date": m["meeting_date"],
             **minute_values(tokens, lexicon, settings), "pandemic_lexicon_sha256": digest}
        )  # fmt: skip
        for seg in segment_values(tokens, lexicon, settings):
            segment_rows.append({"minute_id": m["minute_id"], **seg})
    processed = cfg.path("processed")
    out_m = processed / "pandemic_by_minute.csv"
    out_s = processed / "segments_core_no_pandemic.csv"
    pd.DataFrame(minute_rows).to_csv(out_m, index=False, float_format="%.6g", lineterminator="\n")
    pd.DataFrame(segment_rows).to_csv(out_s, index=False, float_format="%.6g", lineterminator="\n")
    n_with = sum(r["n_pandemic_terms"] > 0 for r in minute_rows)
    return PandemicResult(out_m, out_s, digest, n_with)
