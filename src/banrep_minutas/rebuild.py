"""Recompute everything for the principal core and for the robustness core (D39).

Order: the robustness version first (its processed data under
data/processed/core_<v>/, its tables in a scratch folder), then the principal
version in the usual places, then every result table that both runs wrote is
merged into outputs/tables/ with a `core_version` column. Rows of the robustness
version whose role was "principal" become "robustez".

Figures, notebook tables and documents use only the principal version.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from banrep_minutas.config import Config
from banrep_minutas.core_version import principal_version, with_core_version

ROBUSTNESS_VERSION = "v1"


def build_processed(cfg: Config, say: Callable[[str], None], figures_data: bool) -> None:
    """Metrics, segments, pandemic and function-word tables for the config's core."""
    from banrep_minutas import function_words, metrics, pandemic, units

    cfg.path("processed").mkdir(parents=True, exist_ok=True)
    say("metrics")
    result = metrics.build_metrics_table(cfg)
    units.build_unit_tables(cfg, result.rows)
    say("pandemic and function words")
    pandemic.build_pandemic_tables(cfg)
    function_words.build_function_word_table(cfg)
    if figures_data:
        from banrep_minutas import terms, textstats, votes

        say("figure tables")
        terms.build_term_counts(cfg)
        textstats.build_text_stats(cfg)
        votes.build_vote_table(cfg)


def analyze(cfg: Config, say: Callable[[str], None]) -> None:
    from banrep_minutas import analysis, batch2

    say("batch 1")
    analysis.run_all(cfg)
    say("batch 2")
    batch2.run_batch2(cfg)


def merge_tables(principal_dir: Path, other_dir: Path, principal: str, other: str) -> list[Path]:
    """Prepend a `core_version` column and append the other version's rows."""
    import pandas as pd

    merged = []
    for other_path in sorted(other_dir.glob("*.csv")):
        path = principal_dir / other_path.name
        if not path.exists():
            continue
        a = pd.read_csv(path, keep_default_na=False, na_values=[""])
        b = pd.read_csv(other_path, keep_default_na=False, na_values=[""])
        if "core_version" in a.columns:  # already merged by an earlier run
            continue
        if "role" in b.columns:
            b["role"] = b["role"].replace({"principal": "robustez"})
        a.insert(0, "core_version", principal)
        b.insert(0, "core_version", other)
        pd.concat([a, b], ignore_index=True).to_csv(
            path, index=False, float_format="%.6g", lineterminator="\n"
        )
        merged.append(path)
    return merged


def rebuild_all(cfg: Config, say: Callable[[str], None] = lambda _: None) -> list[Path]:
    import tempfile

    principal = principal_version(cfg)
    tables = cfg.root / cfg.raw["analysis"].get("tables_dir", "outputs/tables")
    with tempfile.TemporaryDirectory() as tmp:
        other = with_core_version(cfg, ROBUSTNESS_VERSION, tables_dir=Path(tmp))
        say(f"core {ROBUSTNESS_VERSION} (robustness)")
        build_processed(other, say, figures_data=False)
        analyze(other, say)
        main = with_core_version(cfg, principal)
        say(f"core {principal} (principal)")
        build_processed(main, say, figures_data=True)
        analyze(main, say)
        merged = merge_tables(tables, Path(tmp), principal, ROBUSTNESS_VERSION)
    from banrep_minutas.period_columns import label_tables

    say("period and pandemic columns (D40)")
    label_tables(cfg)
    return merged
