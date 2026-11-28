"""Does a minute say how many board members voted for each option? (figure 29, D36).

The criterion is in `lexicons/vote_count_patterns.csv`: a regular expression per
pattern and, optionally, a second expression that must appear in the same sentence.
A minute counts as "yes" if any sentence outside the attendance list matches any
pattern. The text is folded (lowercase, no accents) first, so "votación" matches
"votacion". It reads the sentence text, not the tokens, because the tokens drop
numbers written as digits ("los 3 restantes").

`build_vote_table` needs data/interim/ and writes
data/processed/vote_counts_by_minute.csv: flags and pattern ids, no text.
"""

from __future__ import annotations

import csv
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from banrep_minutas.config import Config
from banrep_minutas.features import fold

TABLE = "vote_counts_by_minute.csv"
UNANIMITY = re.compile(r"\bunanim\w*")
EXCLUDED_BLOCKS = frozenset({"attendance"})


@dataclass(frozen=True)
class Pattern:
    pattern_id: str
    regex: re.Pattern[str]
    requires: re.Pattern[str] | None


def lexicon_path(cfg: Config) -> Path:
    return cfg.root / cfg.raw["features"]["vote_count_patterns"]


def load_patterns(path: Path) -> list[Pattern]:
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        raise ValueError(f"Empty pattern file: {path}")
    out = []
    for r in rows:
        req = r["requires_in_sentence"].strip()
        requires = re.compile(req) if req else None
        out.append(Pattern(r["pattern_id"], re.compile(r["regex"]), requires))
    return out


def fold_text(text: str) -> str:
    """Lowercase without accents, keeping spaces and punctuation."""
    return fold(text)


def sentence_patterns(text: str, patterns: Sequence[Pattern]) -> list[str]:
    """Ids of the patterns that match one sentence."""
    t = fold_text(text)
    return [
        p.pattern_id
        for p in patterns
        if p.regex.search(t) and (p.requires is None or p.requires.search(t))
    ]


def minute_flags(texts: Sequence[str], patterns: Sequence[Pattern]) -> dict[str, Any]:
    ids: list[str] = []
    n = 0
    for text in texts:
        found = sentence_patterns(text, patterns)
        if found:
            n += 1
            ids.extend(found)
    return {
        "reports_vote_count": n > 0,
        "n_sentences_with_count": n,
        "patterns": ";".join(sorted(set(ids))),
        "mentions_unanimity": any(UNANIMITY.search(fold_text(t)) for t in texts),
    }


def build_vote_table(cfg: Config) -> Path:
    import pandas as pd

    from banrep_minutas.metrics import load_inputs

    patterns = load_patterns(lexicon_path(cfg))
    meta, by_minute = load_inputs(cfg)
    rows = []
    for m in meta.to_dict("records"):
        texts = [
            s["text"]
            for s in by_minute.get(m["minute_id"], [])
            if s["block"] not in EXCLUDED_BLOCKS
        ]
        rows.append({"minute_id": m["minute_id"], "meeting_date": m["meeting_date"],
                     **minute_flags(texts, patterns)})  # fmt: skip
    path = cfg.path("processed") / TABLE
    pd.DataFrame(rows).to_csv(path, index=False, lineterminator="\n")
    return path
