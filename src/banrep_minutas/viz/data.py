"""Loaders for the figures. They read only data/processed/ and lexicons/.

Figure functions never read files: the notebook and the exporter call these loaders
and pass the DataFrames in.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from banrep_minutas.config import Config

BASE = "core_clean"  # comparable core without boilerplate: the base of every figure


def load_minutes(cfg: Config) -> pd.DataFrame:
    """`metrics_by_minute.csv`, one row per meeting, sorted by date."""
    path = cfg.path("processed") / "metrics_by_minute.csv"
    df = pd.read_csv(path, parse_dates=["meeting_date"])
    return df.sort_values("meeting_date").reset_index(drop=True)


def load_segments(cfg: Config) -> pd.DataFrame:
    """`segments_core.csv` restricted to the base variant."""
    path = cfg.path("processed") / "segments_core.csv"
    df = pd.read_csv(path, parse_dates=["meeting_date"])
    return df[df["variant"] == BASE].reset_index(drop=True)


def lexical_series(minutes: pd.DataFrame, segments: pd.DataFrame) -> pd.DataFrame:
    """Long table for figure 2: MATTR and MTLD per minute, TTR per 100-token segment.

    Columns: minute_id, meeting_date, metric (mattr | mtld | ttr_segment), unit
    (minute | segment), value, n_tokens (tokens of the minute's base text).
    """
    keep = ["minute_id", "meeting_date", f"n_tokens_{BASE}"]
    rows = []
    for metric in ("mattr", "mtld"):
        part = minutes[[*keep, f"{metric}_{BASE}"]].rename(columns={f"{metric}_{BASE}": "value"})
        rows.append(part.assign(metric=metric, unit="minute"))
    seg = segments[["minute_id", "meeting_date", "ttr"]].rename(columns={"ttr": "value"})
    seg = seg.merge(minutes[["minute_id", f"n_tokens_{BASE}"]], on="minute_id", how="left")
    rows.append(seg.assign(metric="ttr_segment", unit="segment"))
    out = pd.concat(rows, ignore_index=True).rename(columns={f"n_tokens_{BASE}": "n_tokens"})
    return out[["minute_id", "meeting_date", "metric", "unit", "value", "n_tokens"]]


def load_stopwords(cfg: Config) -> frozenset[str]:
    path = cfg.root / cfg.raw["viz"]["stopwords"]
    words = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            words.append(line)
    return frozenset(words)


TERM_META = ["minute_id", "meeting_date", "regime", "transition", "format_regime"]


def load_pandemic_words(cfg: Config) -> frozenset[str]:
    """Single-word terms of the pandemic lexicon, folded (D32); empty if not configured.

    Multi-word terms ("emergencia sanitaria") cannot be flagged on unigram counts, so
    their words are not marked one by one.
    """
    import csv

    from banrep_minutas.features import fold

    key = cfg.raw["features"].get("pandemic_lexicon")
    if not key:
        return frozenset()
    with open(cfg.root / key, encoding="utf-8", newline="") as fh:
        terms = [r["term"].strip() for r in csv.DictReader(fh)]
    return frozenset(fold(t) for t in terms if len(t.split()) == 1)


def load_term_counts(cfg: Config, minutes: pd.DataFrame | None = None) -> pd.DataFrame:
    """`term_counts_core.csv` joined to the minute labels, with an `is_stopword` flag.

    The flag is a display filter only (figures 5 and 6); the counts keep every word.
    """
    path = cfg.path("processed") / cfg.raw["viz"]["term_counts"]
    if not path.exists():
        raise FileNotFoundError(f"{path} not found: run `banrep-minutas terms` first")
    counts = pd.read_csv(path, keep_default_na=False, dtype={"term": str, "count": int})
    minutes = load_minutes(cfg) if minutes is None else minutes
    df = counts.merge(minutes[TERM_META], on="minute_id", how="left", validate="many_to_one")
    if df["meeting_date"].isna().any():
        raise ValueError("term_counts_core.csv has minutes missing from metrics_by_minute.csv")
    df["transition"] = df["transition"].astype(bool)
    stop = load_stopwords(cfg)
    df["is_stopword"] = df["term"].isin(stop)
    from banrep_minutas.features import fold

    pandemic = load_pandemic_words(cfg)
    df["is_pandemic"] = df["term"].map(lambda t: fold(t) in pandemic)
    return df


# --------------------------------------------------------------------------
# Tables of figures 14-25 (`banrep-minutas textstats`, D34)
# --------------------------------------------------------------------------


@dataclass
class TextTables:
    """Tables written by `textstats.build_text_stats`, joined to the minute labels."""

    by_minute: pd.DataFrame
    growth: pd.DataFrame
    fixed_n: pd.DataFrame
    removal: pd.DataFrame
    sentences: pd.DataFrame
    ngrams: pd.DataFrame
    positions: pd.DataFrame
    pandemic_words: frozenset[str]


def load_text_tables(cfg: Config, minutes: pd.DataFrame | None = None) -> TextTables:
    """Every table of figures 14-25; FileNotFoundError if `textstats` has not run."""
    from banrep_minutas.textstats import FILES

    folder = cfg.path("processed")
    missing = [n for n in FILES.values() if not (folder / n).exists()]
    if missing:
        raise FileNotFoundError(f"{missing} not found: run `banrep-minutas textstats` first")
    minutes = load_minutes(cfg) if minutes is None else minutes
    meta = minutes[[*TERM_META, f"n_tokens_{BASE}"]]

    def read(key: str, **kw) -> pd.DataFrame:  # noqa: ANN003
        return pd.read_csv(folder / FILES[key], keep_default_na=False, na_values=[""], **kw)

    def labelled(df: pd.DataFrame) -> pd.DataFrame:
        out = df.merge(meta, on="minute_id", how="left", validate="many_to_one")
        out["transition"] = out["transition"].astype(bool)
        return out

    return TextTables(
        by_minute=labelled(read("by_minute").drop(columns="n_tokens")),
        growth=read("growth"),
        fixed_n=read("fixed_n"),
        removal=read("removal", dtype={"term": str}),
        sentences=labelled(read("sentences")),
        ngrams=read("ngrams", dtype={"ngram": str}),
        positions=labelled(read("positions")),
        pandemic_words=load_pandemic_words(cfg),
    )


def load_vote_counts(cfg: Config, minutes: pd.DataFrame | None = None) -> pd.DataFrame:
    """`vote_counts_by_minute.csv` (figure 29, D36) joined to the minute labels."""
    from banrep_minutas.votes import TABLE

    path = cfg.path("processed") / TABLE
    if not path.exists():
        raise FileNotFoundError(f"{path} not found: run `banrep-minutas votes` first")
    votes = pd.read_csv(path).drop(columns="meeting_date")
    minutes = load_minutes(cfg) if minutes is None else minutes
    out = votes.merge(minutes[TERM_META], on="minute_id", how="left", validate="one_to_one")
    out["transition"] = out["transition"].astype(bool)
    return out.sort_values("meeting_date").reset_index(drop=True)


def load_nlp_tables(cfg: Config, minutes: pd.DataFrame | None = None):  # noqa: ANN201
    """Tables of figures 26-28 (D37); FileNotFoundError if `nlp-tables` has not run."""
    from banrep_minutas.nlp_tables import FILES
    from banrep_minutas.viz.language import NlpTables

    folder = cfg.path("processed")
    missing = [n for n in FILES.values() if not (folder / n).exists()]
    if missing:
        raise FileNotFoundError(f"{missing} not found: run `banrep-minutas nlp-tables` first")
    minutes = load_minutes(cfg) if minutes is None else minutes
    meta = minutes[TERM_META]

    def labelled(df: pd.DataFrame) -> pd.DataFrame:
        out = df.merge(meta, on="minute_id", how="left", validate="many_to_one")
        out["transition"] = out["transition"].astype(bool)
        return out

    return NlpTables(
        umap=labelled(pd.read_csv(folder / FILES["umap"])),
        topics=pd.read_csv(folder / FILES["topics"], keep_default_na=False),
        pos=labelled(pd.read_csv(folder / FILES["pos"])),
    )


# --------------------------------------------------------------------------
# Phase 5 results of figures 7-9 (`banrep-minutas analyze` and `rebuild`, D25, D39)
# --------------------------------------------------------------------------

V1_DIR = "core_v1"  # robustness copy of the v1 tables (D39)


@dataclass
class ResultTables:
    """Tables of figures 7-9: v1 metrics (robustness) and the Phase 5 outputs."""

    v1_minutes: pd.DataFrame
    v1_segments: pd.DataFrame
    event_study: pd.DataFrame
    placebo_draws: pd.DataFrame
    placebo_summary: pd.DataFrame


def load_results(cfg: Config) -> ResultTables:
    """FileNotFoundError if `analyze` / `rebuild` have not written their tables."""
    tables = cfg.root / cfg.raw["analysis"]["tables_dir"]
    v1 = cfg.path("processed") / V1_DIR
    paths = {
        "v1_minutes": v1 / "metrics_by_minute.csv",
        "v1_segments": v1 / "segments_core.csv",
        "event_study": tables / "event_study.csv",
        "placebo_draws": tables / "placebo_draws.csv",
        "placebo_summary": tables / "placebo_summary.csv",
    }
    missing = [p.name for p in paths.values() if not p.exists()]
    if missing:
        raise FileNotFoundError(f"{missing} not found: run `banrep-minutas rebuild` first")
    v1_minutes = pd.read_csv(paths["v1_minutes"], parse_dates=["meeting_date"])
    v1_segments = pd.read_csv(paths["v1_segments"], parse_dates=["meeting_date"])
    return ResultTables(
        v1_minutes.sort_values("meeting_date").reset_index(drop=True),
        v1_segments[v1_segments["variant"] == BASE].reset_index(drop=True),
        pd.read_csv(paths["event_study"], parse_dates=["meeting_date"]),
        pd.read_csv(paths["placebo_draws"], parse_dates=["cut_date"]),
        pd.read_csv(paths["placebo_summary"]),
    )
