"""Term counts per minute and the log-odds ratio with an informative Dirichlet prior.

`build_term_counts` is the only function with I/O: it turns the interim sentences
(comparable core, without boilerplate) into `data/processed/term_counts_core.csv`, a
bag of words per minute that the notebook and the figures can read without the
uncommitted interim corpus. The rest are pure functions.

Log-odds (Monroe, Colaresi and Quinn 2008, "Fightin' Words", Political Analysis 16(4),
section 3.5): for word w and groups i, j with counts y and totals n, and a prior
alpha_w = a0 * pi_w taken from a background corpus,

    delta_w = log((y_iw + a_w) / (n_i + a0 - y_iw - a_w))
            - log((y_jw + a_w) / (n_j + a0 - y_jw - a_w))
    var_w   = 1 / (y_iw + a_w) + 1 / (y_jw + a_w)
    z_w     = delta_w / sqrt(var_w)

The prior shrinks rare words toward zero, so the ranking is not dominated by words
seen two or three times, and frequent function words do not need to be removed first.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path

import numpy as np
import pandas as pd

from banrep_minutas.config import Config

TERM_COUNTS_FILE = "term_counts_core.csv"


def count_terms(token_strings: Iterable[str]) -> Counter[str]:
    """Counts of whitespace-separated tokens across several token strings."""
    out: Counter[str] = Counter()
    for s in token_strings:
        out.update(s.split())
    return out


def term_counts_table(sentences: pd.DataFrame) -> pd.DataFrame:
    """Long table (minute_id, term, count) over the core without boilerplate sentences.

    Minute labels (date, period, format) are left out on purpose: they live in
    `metrics_by_minute.csv` and the loader joins them, so the file stays small.
    """
    core = sentences[sentences["in_core"] & ~sentences["boilerplate"]]
    rows = []
    for minute_id, group in core.groupby("minute_id", sort=False):
        for term, n in count_terms(group["tokens"]).items():
            rows.append((minute_id, term, n))
    counts = pd.DataFrame(rows, columns=["minute_id", "term", "count"])
    counts = counts.sort_values(["minute_id", "count", "term"], ascending=[True, False, True])
    return counts.reset_index(drop=True)


def build_term_counts(cfg: Config) -> Path:
    """Write `term_counts_core.csv` from the interim sentences."""
    from banrep_minutas.core_version import read_sentences

    sentences = read_sentences(cfg)
    table = term_counts_table(sentences)
    path = cfg.path("processed") / TERM_COUNTS_FILE
    table.to_csv(path, index=False)
    return path


def log_odds_dirichlet(
    counts_i: Mapping[str, int],
    counts_j: Mapping[str, int],
    background: Mapping[str, int],
    prior_scale: float = 1.0,
) -> pd.DataFrame:
    """Monroe et al. (2008) z-scores; positive means more frequent in group i.

    `background` gives pi_w (its relative frequencies); a0 is `prior_scale` times the
    size of the background. Words absent from the background get no prior mass and
    are dropped, so pass a background that contains both groups.
    """
    vocab = sorted(w for w, c in background.items() if c > 0)
    bg = np.array([background[w] for w in vocab], dtype=float)
    a0 = prior_scale * bg.sum()
    alpha = a0 * bg / bg.sum()
    yi = np.array([counts_i.get(w, 0) for w in vocab], dtype=float)
    yj = np.array([counts_j.get(w, 0) for w in vocab], dtype=float)
    ni, nj = yi.sum(), yj.sum()
    delta = np.log((yi + alpha) / (ni + a0 - yi - alpha)) - np.log(
        (yj + alpha) / (nj + a0 - yj - alpha)
    )
    var = 1.0 / (yi + alpha) + 1.0 / (yj + alpha)
    return pd.DataFrame(
        {
            "term": vocab,
            "count_i": yi.astype(int),
            "count_j": yj.astype(int),
            "delta": delta,
            "z": delta / np.sqrt(var),
        }
    )
