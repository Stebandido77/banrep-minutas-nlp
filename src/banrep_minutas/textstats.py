"""Derived tables for figures 14-25 (docs/figuras.md, D34).

The figures may read only data/processed/, but several of them need the order of the
tokens (vocabulary growth, MTLD without a word, n-grams, sentence lengths, phrases of
the position lexicon). `build_text_stats` is the only function with I/O: it reads the
interim sentences once and writes small tables to data/processed/. Every other
function here is pure.

Base text: the comparable core without boilerplate (`in_core` and not `boilerplate`),
sentences in text order, the same token stream as `mtld_core_clean` in
`metrics_by_minute.csv` (the build checks that it reproduces that column).
"""

from __future__ import annotations

import csv
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from banrep_minutas import features as f
from banrep_minutas.config import Config

FILES = {
    "by_minute": "text_stats_by_minute.csv",
    "growth": "vocab_growth_core.csv",
    "fixed_n": "vocab_fixed_n_core.csv",
    "removal": "mtld_word_removal_core.csv",
    "sentences": "sentence_lengths_core.csv",
    "ngrams": "ngram_counts_core.csv",
    "positions": "positions_by_minute.csv",
}
PERIODS = ("pre", "focal", "post")


# --------------------------------------------------------------------------
# Token streams
# --------------------------------------------------------------------------


def core_sentences(sentences: pd.DataFrame) -> dict[str, list[list[str]]]:
    """Token lists of the core sentences without boilerplate, per minute, in text order."""
    core = sentences[sentences["in_core"] & ~sentences["boilerplate"]]
    core = core.sort_values(["minute_id", "paragraph_idx", "sentence_idx"])
    return {
        str(k): [t.split() for t in g["tokens"]] for k, g in core.groupby("minute_id", sort=False)
    }


def flatten(token_lists: Iterable[Sequence[str]]) -> list[str]:
    return [t for toks in token_lists for t in toks]


# --------------------------------------------------------------------------
# Concentration, hapax and vocabulary growth
# --------------------------------------------------------------------------


def top_share(tokens: Sequence[str], k: int) -> float:
    """Share of the tokens that belong to the `k` most frequent types of the same text."""
    if not tokens:
        return float("nan")
    counts = sorted(Counter(tokens).values(), reverse=True)
    return sum(counts[:k]) / len(tokens)


def hapax_share(tokens: Sequence[str]) -> float:
    """Share of the types that occur once (hapax legomena over types)."""
    counts = Counter(tokens)
    if not counts:
        return float("nan")
    return sum(1 for v in counts.values() if v == 1) / len(counts)


def growth_curve(tokens: Sequence[str], checkpoints: Sequence[int]) -> list[float]:
    """Distinct types after the first n tokens, for every n in `checkpoints`.

    Checkpoints beyond the length of the text get NaN.
    """
    out: list[float] = []
    seen: set[str] = set()
    marks = sorted(checkpoints)
    j = 0
    for i, tok in enumerate(tokens, start=1):
        seen.add(tok)
        while j < len(marks) and marks[j] == i:
            out.append(float(len(seen)))
            j += 1
        if j == len(marks):
            break
    out += [float("nan")] * (len(marks) - len(out))
    return out


def pooled_streams(minutes: Sequence[Sequence[str]], n_perm: int, seed: int) -> list[list[str]]:
    """`n_perm` streams, each the minutes of a period concatenated in a random order.

    A vocabulary growth curve depends on the order of the texts; averaging over random
    orders leaves only what belongs to the period.
    """
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n_perm):
        order = rng.permutation(len(minutes))
        out.append([t for i in order for t in minutes[i]])
    return out


def growth_table(
    by_period: Mapping[str, Sequence[Sequence[str]]],
    step: int,
    n_perm: int,
    seed: int,
) -> pd.DataFrame:
    """Mean and 5-95 % band of the pooled growth curve of every period."""
    rows = []
    for p, (period, minutes) in enumerate(by_period.items()):
        streams = pooled_streams(minutes, n_perm, seed + p)
        total = len(streams[0])
        checkpoints = list(range(step, total + 1, step))
        curves = np.array([growth_curve(s, checkpoints) for s in streams])
        for i, n in enumerate(checkpoints):
            col = curves[:, i]
            rows.append((period, n, col.mean(), np.percentile(col, 5), np.percentile(col, 95)))
    return pd.DataFrame(rows, columns=["period", "n_tokens", "types", "types_p05", "types_p95"])


def fixed_n_table(
    by_period: Mapping[str, Sequence[Sequence[str]]],
    n_tokens: int,
    n_perm: int,
    seed: int,
) -> pd.DataFrame:
    """Types, hapax share and MTLD of the first `n_tokens` of each pooled stream.

    Every period gets the same number of tokens, so length does not drive the
    comparison. Returns mean and 5-95 % band over the random orders.
    """
    rows = []
    for p, (period, minutes) in enumerate(by_period.items()):
        for s in pooled_streams(minutes, n_perm, seed + p):
            cut = s[:n_tokens]
            rows.append((period, len(set(cut)), hapax_share(cut)))
    df = pd.DataFrame(rows, columns=["period", "types", "hapax_share"])
    out = []
    for period, g in df.groupby("period", sort=False):
        for metric in ("types", "hapax_share"):
            v = g[metric].to_numpy()
            out.append(
                (period, metric, n_tokens, v.mean(), np.percentile(v, 5), np.percentile(v, 95))
            )
    return pd.DataFrame(out, columns=["period", "metric", "n_tokens", "mean", "p05", "p95"])


# --------------------------------------------------------------------------
# MTLD without one word
# --------------------------------------------------------------------------


def mtld_or_nan(tokens: Sequence[str], min_tokens: int, threshold: float) -> float:
    return f.mtld(list(tokens), threshold) if len(tokens) >= min_tokens else float("nan")


def mtld_word_removal(
    tokens_a: Sequence[Sequence[str]],
    tokens_b: Sequence[Sequence[str]],
    words: Sequence[str],
    min_tokens: int,
    threshold: float,
) -> pd.DataFrame:
    """How much of the gap mean MTLD(a) - mean MTLD(b) goes away without each word.

    For every word, it is removed from every minute of both groups and MTLD is
    recomputed. `contribution` = gap with all words - gap without the word: positive
    means the word accounts for part of the gap. A minute with fewer than
    `min_tokens` tokens after the removal drops out, as in the base metric (D23).
    The last row (`term` = "*") removes every word in `words` at once.
    """

    def gap(drop: frozenset[str]) -> tuple[float, float]:
        ma = [mtld_or_nan([t for t in m if t not in drop], min_tokens, threshold) for m in tokens_a]
        mb = [mtld_or_nan([t for t in m if t not in drop], min_tokens, threshold) for m in tokens_b]
        return float(np.nanmean(ma)), float(np.nanmean(mb))

    base_a, base_b = gap(frozenset())
    count_a = Counter(t for m in tokens_a for t in m)
    count_b = Counter(t for m in tokens_b for t in m)
    n_a, n_b = sum(count_a.values()), sum(count_b.values())
    rows = []
    for w in [*words, "*"]:
        drop = frozenset(words) if w == "*" else frozenset([w])
        a, b = gap(drop)
        ca = sum(count_a[x] for x in drop)
        cb = sum(count_b[x] for x in drop)
        rows.append(
            (
                w,
                ca,
                cb,
                1000 * ca / n_a,
                1000 * cb / n_b,
                base_a,
                base_b,
                a,
                b,
                (base_a - base_b) - (a - b),
            )
        )
    return pd.DataFrame(
        rows,
        columns=[
            "term",
            "count_a",
            "count_b",
            "per_1000_a",
            "per_1000_b",
            "mtld_a",
            "mtld_b",
            "mtld_a_without",
            "mtld_b_without",
            "contribution",
        ],
    )


# --------------------------------------------------------------------------
# N-grams and phrases
# --------------------------------------------------------------------------


def ngrams(token_lists: Iterable[Sequence[str]], n: int) -> Counter[str]:
    """Counts of n-grams inside each sentence (never across a boundary), joined by spaces."""
    out: Counter[str] = Counter()
    for toks in token_lists:
        out.update(" ".join(toks[i : i + n]) for i in range(len(toks) - n + 1))
    return out


def count_phrase(text: str, phrase: str) -> int:
    """Non-overlapping occurrences of a whole-token phrase in a space-joined text."""
    return f" {text} ".count(f" {phrase} ")


@dataclass(frozen=True)
class Expression:
    expression: str
    category: str
    reviewed: str
    note: str


def load_positions_lexicon(path: Path) -> list[Expression]:
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    return [
        Expression(
            r["expression"].strip(), r["category"].strip(), r.get("reviewed", ""), r.get("note", "")
        )
        for r in rows
        if r["expression"].strip()
    ]


def position_counts(
    minute_sentences: Mapping[str, Sequence[Sequence[str]]], lexicon: Sequence[Expression]
) -> pd.DataFrame:
    """Occurrences of every expression of the position lexicon in every minute.

    Matching is on accent-folded tokens, so "unánime" and "unanime" count the same.
    Each sentence is matched on its own: an expression never spans two sentences.
    """
    rows = []
    folded = {e.expression: " ".join(f.fold(t) for t in e.expression.split()) for e in lexicon}
    for minute_id, sents in minute_sentences.items():
        texts = [" ".join(f.fold(t) for t in s) for s in sents]
        for e in lexicon:
            n = sum(count_phrase(t, folded[e.expression]) for t in texts)
            if n:
                rows.append((minute_id, e.expression, e.category, n))
    return pd.DataFrame(rows, columns=["minute_id", "expression", "category", "count"])


# --------------------------------------------------------------------------
# Build (the only I/O)
# --------------------------------------------------------------------------


@dataclass
class TextStatsResult:
    paths: list[Path]
    mtld_max_abs_diff: float
    positions_sha256: str


def _period_minutes(
    minutes: pd.DataFrame, streams: Mapping[str, list[str]]
) -> dict[str, list[list[str]]]:
    sub = minutes[~minutes["transition"].astype(bool)]
    return {
        p: [streams.get(m, []) for m in sub.loc[sub["regime"] == p, "minute_id"]] for p in PERIODS
    }


def build_text_stats(cfg: Config) -> TextStatsResult:
    """Write the tables of figures 14-25 from the interim sentences (D34)."""
    import hashlib

    t = cfg.raw["textstats"]
    lex = cfg.raw["lexical"]
    threshold = float(lex["mtld_threshold"])
    min_mtld = int(lex["min_tokens"])  # same rule as mtld_core_clean (D23)
    seed = int(cfg.raw["random_seed"])
    processed = cfg.path("processed")
    from banrep_minutas.core_version import read_sentences

    sentences = read_sentences(cfg)
    minutes = pd.read_csv(processed / "metrics_by_minute.csv", parse_dates=["meeting_date"])
    minutes = minutes.sort_values("meeting_date").reset_index(drop=True)
    by_sentence = core_sentences(sentences)
    streams = {k: flatten(v) for k, v in by_sentence.items()}
    paths: list[Path] = []

    # per-minute concentration and hapax; MTLD recomputed to check the token stream
    rows = []
    for m in minutes["minute_id"]:
        toks = streams.get(m, [])
        rows.append(
            {
                "minute_id": m,
                "n_tokens": len(toks),
                "n_types": len(set(toks)),
                **{f"top{k}_share": top_share(toks, k) for k in t["top_k"]},
                "hapax_share": hapax_share(toks),
                "mtld": mtld_or_nan(toks, min_mtld, threshold),
            }
        )
    by_minute = pd.DataFrame(rows)
    check = by_minute.merge(minutes[["minute_id", "mtld_core_clean"]], on="minute_id")
    diff = (check["mtld"] - check["mtld_core_clean"]).abs()
    max_diff = float(diff.max()) if diff.notna().any() else 0.0
    both_nan = check["mtld"].isna() == check["mtld_core_clean"].isna()
    if max_diff > 1e-3 or not both_nan.all():
        raise ValueError(f"token stream does not reproduce mtld_core_clean (max diff {max_diff})")
    paths.append(processed / FILES["by_minute"])
    by_minute.drop(columns="mtld").to_csv(paths[-1], index=False)

    # pooled vocabulary growth and the fixed-N comparison
    periods = _period_minutes(minutes, streams)
    n_perm = int(t["permutations"])
    growth = growth_table(periods, int(t["growth_step"]), n_perm, seed)
    paths.append(processed / FILES["growth"])
    growth.to_csv(paths[-1], index=False)
    smallest = min(sum(len(m) for m in ms) for ms in periods.values())
    step = int(t["growth_step"])
    n_fixed = int(smallest * float(t["fixed_n_share"])) // step * step
    fixed = fixed_n_table(periods, n_fixed, n_perm, seed)
    paths.append(processed / FILES["fixed_n"])
    fixed.to_csv(paths[-1], index=False)

    # MTLD without each of the most repeated words, between two periods
    a, b = t["removal"]["periods"]
    pool = Counter(tok for p in (a, b) for m in periods[p] for tok in m)
    words = [w for w, _ in pool.most_common(int(t["removal"]["top_n"]))]
    removal = mtld_word_removal(periods[a], periods[b], words, min_mtld, threshold)
    removal.insert(0, "period_b", b)
    removal.insert(0, "period_a", a)
    paths.append(processed / FILES["removal"])
    removal.to_csv(paths[-1], index=False)

    # sentence lengths
    srows = [(m, i, len(s)) for m, sents in by_sentence.items() for i, s in enumerate(sents) if s]
    paths.append(processed / FILES["sentences"])
    pd.DataFrame(srows, columns=["minute_id", "sentence_idx", "n_tokens"]).to_csv(
        paths[-1], index=False
    )

    # bigrams and trigrams per period, kept if frequent enough in the whole corpus
    min_ng = int(t["ngram_min_count"])
    group = minutes.set_index("minute_id")
    label = {
        m: "transition" if bool(group.at[m, "transition"]) else str(group.at[m, "regime"])
        for m in group.index
    }
    nrows = []
    for n in (2, 3):
        per_period: dict[str, Counter[str]] = {}
        for m, s in by_sentence.items():
            per_period.setdefault(label[m], Counter()).update(ngrams(s, n))
        total: Counter[str] = Counter()
        for c in per_period.values():
            total.update(c)
        keep = {g for g, c in total.items() if c >= min_ng}
        for period, c in per_period.items():
            nrows += [(period, n, g, k) for g, k in c.items() if g in keep]
    ng = pd.DataFrame(nrows, columns=["period", "n", "ngram", "count"])
    ng = ng.sort_values(["period", "n", "count", "ngram"], ascending=[True, True, False, True])
    paths.append(processed / FILES["ngrams"])
    ng.to_csv(paths[-1], index=False)

    # expressions that report positions inside the Board
    lex_path = cfg.root / t["positions_lexicon"]
    lexicon = load_positions_lexicon(lex_path)
    pos = position_counts(by_sentence, lexicon)
    paths.append(processed / FILES["positions"])
    pos.to_csv(paths[-1], index=False)
    sha = hashlib.sha256(lex_path.read_bytes()).hexdigest()
    return TextStatsResult(paths, max_diff, sha)
