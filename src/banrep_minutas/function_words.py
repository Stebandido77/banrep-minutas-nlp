"""Function words and the MTLD exit drop: robustness variants (docs/decisiones.md D35).

Defined before computing them:

- (a) MTLD of the core without boilerplate, with the token "de" removed;
- (b) MTLD with every word of `lexicons/stopwords_es.txt` removed (content words);
- (c) "de" per 1,000 tokens as a covariate of the segmented regression, MTLD as is.

Each variant goes through the main segmented regression (D25/D28 spec, roles
"robustez") and through the local break against three nulls: random dates,
verified board changes (D31) and format changes (D26).

`build_function_word_table` needs data/interim/ and writes
data/processed/function_words_by_minute.csv (numbers only). The rest reads that
table and data/processed/metrics_by_minute.csv.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from math import nan
from pathlib import Path
from typing import Any

from banrep_minutas import analysis, batch2, inference
from banrep_minutas import features as f
from banrep_minutas.config import Config
from banrep_minutas.metrics import VARIANTS, Settings, load_inputs, select_sentences

DE = "de"
TABLE = "function_words_by_minute.csv"
CORE = next(v for v in VARIANTS if v.name == "core_clean")


def load_function_words(cfg: Config) -> frozenset[str]:
    path = cfg.root / cfg.raw["viz"]["stopwords"]
    words = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            words.append(line)
    return frozenset(words)


def minute_values(
    tokens: Sequence[str], function_words: frozenset[str], settings: Settings
) -> dict[str, Any]:
    """Counts and MTLD variants of one minute's core tokens (already lowercase)."""

    def mtld(toks: list[str]) -> float:
        if len(toks) < settings.mtld_min_tokens:
            return nan
        return f.mtld(toks, settings.mtld_threshold)

    n = len(tokens)
    n_de = sum(t == DE for t in tokens)
    without_de = [t for t in tokens if t != DE]
    content = [t for t in tokens if t not in function_words]
    return {
        "n_tokens_core_clean": n,
        "n_de": n_de,
        "de_per_1000": 1000 * n_de / n if n else nan,
        "function_word_share": 100 * (n - len(content)) / n if n else nan,
        "n_tokens_without_de": len(without_de),
        "mtld_without_de": mtld(without_de),
        "n_tokens_content": len(content),
        "mtld_content_words": mtld(content),
    }


def build_function_word_table(cfg: Config) -> Path:
    import pandas as pd

    settings = Settings.from_config(cfg)
    meta, by_minute = load_inputs(cfg)
    words = load_function_words(cfg)
    rows = []
    for m in meta.to_dict("records"):
        chosen = select_sentences(by_minute.get(m["minute_id"], []), CORE, settings.excluded_blocks)
        tokens = [t for s in chosen for t in s["tokens"].split()]
        rows.append({"minute_id": m["minute_id"], "meeting_date": m["meeting_date"],
                     **minute_values(tokens, words, settings)})  # fmt: skip
    path = cfg.path("processed") / TABLE
    pd.DataFrame(rows).to_csv(path, index=False, float_format="%.6g", lineterminator="\n")
    return path


# --------------------------------------------------------------------------
# Regression and placebos
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Variant:
    label: str
    metric: str
    log_n_col: str
    controls: tuple[str, ...] = ()


VARIANTS_D35 = (
    Variant("principal (D28): MTLD", "mtld_core_clean", "n_tokens_core_clean"),
    Variant("(a) MTLD sin «de»", "mtld_without_de", "n_tokens_without_de"),
    Variant("(b) MTLD solo palabras de contenido", "mtld_content_words", "n_tokens_content"),
    Variant("(c) MTLD con «de» por 1.000 como covariable", "mtld_core_clean",
            "n_tokens_core_clean", ("de_per_1000",)),
)  # fmt: skip
QUANTITIES = ("cambio de nivel en la entrada", "durante − después")


def load_table(cfg: Config, minutes: Any) -> Any:
    """Minute table (labels and metrics) joined to the function-word table."""
    import pandas as pd

    fw = pd.read_csv(cfg.path("processed") / TABLE).drop(
        columns=["meeting_date", "n_tokens_core_clean"]
    )
    return minutes.merge(fw, on="minute_id", how="left", validate="one_to_one")


def regression_rows(cfg: Config, table: Any) -> list[dict[str, Any]]:
    entry, exit_ = analysis._focal_dates(cfg)
    maxlags = int(cfg.raw["analysis"]["hac_maxlags"])
    base = next(s for s in analysis.SPECS if s.role == "principal")
    data = table[table["in_base_sample"]]
    out = []
    for v in VARIANTS_D35:
        spec = replace(base, controls=v.controls, role="principal" if v is VARIANTS_D35[0]
                       else "robustez")  # fmt: skip
        fit = analysis.segmented_regression(data, v.metric, spec, entry, exit_, v.log_n_col,
                                            maxlags)  # fmt: skip
        for q in fit.quantities:
            if q["quantity"].startswith(QUANTITIES):
                out.append(
                    {"variant": v.label, "role": spec.role, "quantity": q["quantity"],
                     "estimate": q["estimate"], "ci_low": q["ci_low"], "ci_high": q["ci_high"],
                     "n_minutes_pre": fit.n_by_regime["pre"],
                     "n_minutes_soto": fit.n_by_regime["focal"],
                     "n_minutes_post": fit.n_by_regime["post"],
                     "rank_deficient": fit.rank_deficient}
                )  # fmt: skip
    return out


def placebo_rows(cfg: Config, table: Any) -> list[dict[str, Any]]:
    s = batch2.Settings.from_config(cfg)
    ordered = table.sort_values("meeting_date").reset_index(drop=True)
    first, last = ordered["meeting_date"].iloc[0], ordered["meeting_date"].iloc[-1]
    out = []
    for v in VARIANTS_D35:
        panel = inference.Panel(ordered, ordered, v.metric, v.log_n_col, False, v.controls)
        focal = batch2.focal_cuts(panel, cfg)
        observed = {k: inference.local_break(panel, c, s.window, s.hac_maxlags)
                    for k, c in focal.items()}  # fmt: skip
        rd = batch2.random_cut_dates(first, last, s, mult=40)
        nulls = {
            "a. fechas aleatorias": [
                b.estimate
                for b in inference.placebo_from_dates(
                    panel,
                    rd,
                    s.window,
                    s.hac_maxlags,
                    eligible=lambda c, fc=focal: batch2._clean(c, fc, s.window),
                    target=s.n_random,
                )  # fmt: skip
            ],
            "b'. otros cambios de la Junta (solo fechas verificadas)": [
                b.estimate
                for b, note, _ in batch2.board_placebos(panel, cfg, focal, s, verified_only=True)
                if "contiene" not in note
            ],
            "c. cambios de formato": [
                b.estimate
                for b, note in batch2.format_placebos(panel, cfg, focal, s)
                if "contiene" not in note
            ],
        }
        # d. random cuts inside the post period: the second null of the D28 support rule
        post_lo = focal["salida"] + 1
        post_dates = batch2.random_cut_dates(panel.dates[post_lo], last, s, mult=40)
        nulls["d. cortes dentro del periodo posterior"] = [
            b.estimate
            for b in inference.placebo_from_dates(
                panel,
                post_dates,
                s.window,
                s.hac_maxlags,
                eligible=lambda c, lo_=post_lo: c > lo_,
                target=s.n_random,
                lo=post_lo,
            )  # fmt: skip
        ]
        for name, ob in observed.items():
            for null, vals in nulls.items():
                pos = inference.position_in_null(ob.estimate if ob else nan, vals)
                out.append(
                    {"variant": v.label, "break": name, "null": null,
                     "observed": ob.estimate if ob else nan, "n_null": pos.n_null,
                     "percentile": pos.percentile, "p_two_sided": pos.p_two_sided,
                     "role": "principal" if v is VARIANTS_D35[0] else "robustez"}
                )  # fmt: skip
    return out


FORMAT_CHECK_COLUMNS = ("de_per_1000", "function_word_share", "mean_sentence_length_core_clean",
                        "n_tokens_core_clean", "mtld_core_clean")  # fmt: skip


def format_check_rows(table: Any) -> list[dict[str, Any]]:
    """Mean of each column by group around the 2021 format change (descriptive, D35).

    Groups: focal minutes in the earlier formats, the focal minutes already in
    `elements_2021`, and the later minutes in `elements_2021`.
    """
    t = table[~table["transition"].astype(bool)]
    focal, post = t["regime"] == "focal", t["regime"] == "post"
    new_format = t["format_regime"] == "elements_2021"
    groups = {
        "periodo 2018-2021, formatos anteriores a 2021": focal & ~new_format,
        "periodo 2018-2021, formato de 2021 (abr., jun. y jul. de 2021)": focal & new_format,
        "después, formato de 2021": post & new_format,
    }
    out = []
    for label, mask in groups.items():
        sub = t[mask]
        row: dict[str, Any] = {"group": label, "n_minutes": len(sub)}
        for c in FORMAT_CHECK_COLUMNS:
            row[c] = float(sub[c].mean())
            row[f"{c}_min"] = float(sub[c].min())
            row[f"{c}_max"] = float(sub[c].max())
        out.append(row)
    return out


def write_results(cfg: Config, minutes: Any, tables_dir: Path) -> dict[str, Path]:
    import pandas as pd

    table = load_table(cfg, minutes)
    paths = {
        "function_words_regression": tables_dir / "function_words_regression.csv",
        "function_words_placebo": tables_dir / "function_words_placebo.csv",
        "function_words_format_check": tables_dir / "function_words_format_check.csv",
    }
    for key, rows in (
        ("function_words_regression", regression_rows(cfg, table)),
        ("function_words_placebo", placebo_rows(cfg, table)),
        ("function_words_format_check", format_check_rows(table)),
    ):
        pd.DataFrame(rows).to_csv(paths[key], index=False, float_format="%.6g",
                                  lineterminator="\n")  # fmt: skip
    return paths
