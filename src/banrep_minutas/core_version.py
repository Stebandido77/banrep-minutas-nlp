"""Which comparable core the pipeline uses (docs/decisiones.md D38, D39).

- v1 (D21): sentences that the parser put in the `core` block.
- v2 (D39, principal): v1 plus the sentences of the `context` block that report the
  decision or the vote. In the transition formats of 2020-2021 the parser left them
  in the context block.

`read_sentences` is the only place that reads data/interim/sentences.parquet for
the metrics: every module that needs the core goes through it, so the whole
pipeline follows `core.version` in config/config.yaml.

`with_core_version` returns a config for another version whose outputs go to
their own folders (data/processed/core_<v>/ and a scratch tables folder), so a
robustness run never overwrites the principal files.
"""

from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path
from typing import Any

from banrep_minutas import votes
from banrep_minutas.config import Config

VERSIONS = ("v1", "v2")
VOTE_WORDS = re.compile(r"\bvot\w*|\bunanim\w*|\bpor mayoria\b|\bmayoritari\w*")


def version(cfg: Config) -> str:
    v = str(cfg.raw.get("core", {}).get("version", "v1"))
    if v not in VERSIONS:
        raise ValueError(f"core.version must be one of {VERSIONS}, not {v!r}")
    return v


def principal_version(cfg: Config) -> str:
    return str(cfg.raw.get("core", {}).get("principal", version(cfg)))


def reports_vote(text: str, patterns: list[votes.Pattern]) -> bool:
    """Does a sentence report the decision or the vote? (D38)"""
    folded = votes.fold_text(text)
    return bool(VOTE_WORDS.search(folded)) or bool(votes.sentence_patterns(text, patterns))


def apply_version(sentences: Any, v: str, patterns: list[votes.Pattern]) -> Any:
    """Sentences with `in_core` set for version `v` (a copy; v1 leaves it as parsed)."""
    import numpy as np

    out = sentences.copy()
    out["in_core_v1"] = out["in_core"]
    if v == "v2":
        context = out["block"] == "context"
        vote = [reports_vote(t, patterns) if c else False
                for t, c in zip(out["text"], context, strict=True)]  # fmt: skip
        out["in_core"] = out["in_core"].to_numpy(dtype=bool) | np.asarray(vote, dtype=bool)
    return out


def read_sentences(cfg: Config) -> Any:
    import pandas as pd

    sentences = pd.read_parquet(cfg.path("interim") / "sentences.parquet")
    patterns = votes.load_patterns(votes.lexicon_path(cfg)) if version(cfg) == "v2" else []
    return apply_version(sentences, version(cfg), patterns)


def with_core_version(cfg: Config, v: str, tables_dir: Path | None = None) -> Config:
    """Config for core version `v`. If `v` is not the principal one, processed data go
    to data/processed/core_<v>/ and documents to a scratch folder under it."""
    raw = {**cfg.raw, "core": {**cfg.raw.get("core", {}), "version": v}}
    if v != principal_version(cfg):
        sub = f"{cfg.raw['paths']['processed']}/core_{v}"
        raw["paths"] = {**cfg.raw["paths"], "processed": sub}
        raw["features"] = {**cfg.raw["features"], "short_texts_doc": f"{sub}/nucleos_cortos.md"}
        analysis = {**cfg.raw["analysis"], "identification_doc": f"{sub}/identificacion.md"}
        if tables_dir is not None:
            analysis["tables_dir"] = str(tables_dir)
        raw["analysis"] = analysis
    return replace(cfg, raw=raw)
