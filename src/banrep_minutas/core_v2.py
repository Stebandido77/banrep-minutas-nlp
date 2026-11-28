"""Core v2: the comparable core plus the sentences that report the decision or the vote
(docs/decisiones.md D38). Since D39, v2 is the principal core of the figures and of the
frozen specification (D28); version 1 (D21) is reported side by side as robustness.

v2 = sentences of v1 (in the core, not boilerplate) + sentences of the `context`
block, not boilerplate, that report the decision or the vote: a vote count
(`lexicons/vote_count_patterns.csv`, D36) or a vote word ("vot*", "unanim*",
"por mayoría", "mayoritari*"). The lead stays out, as in v1: it is a summary that
only some formats have, and in them it repeats what the core already says.

`build_core_v2` needs data/interim/ and writes (numbers only, D33):
- data/processed/core_v2_by_minute.csv: v2 metrics per minute and how many
  sentences were added;
- data/processed/segments_core_v2.csv: TTR of the 100-token segments of v2.
"""

from __future__ import annotations

import re
from dataclasses import replace
from math import nan
from pathlib import Path
from typing import Any

from banrep_minutas import analysis, batch2, inference, votes
from banrep_minutas import features as f
from banrep_minutas import function_words as fw
from banrep_minutas.config import Config
from banrep_minutas.metrics import Settings

TABLE = "core_v2_by_minute.csv"
SEGMENTS = "segments_core_v2.csv"
VOTE_WORDS = re.compile(r"\bvot\w*|\bunanim\w*|\bpor mayoria\b|\bmayoritari\w*")


def reports_vote(text: str, patterns: list[votes.Pattern]) -> bool:
    folded = votes.fold_text(text)
    return bool(VOTE_WORDS.search(folded)) or bool(votes.sentence_patterns(text, patterns))


def vote_audit(sentences: Any, patterns: list[votes.Pattern]) -> Any:
    """Per minute: where do the sentences that report the decision or the vote fall?"""
    import pandas as pd

    s = sentences[sentences["block"] != "attendance"].copy()
    s["vote"] = [reports_vote(t, patterns) for t in s["text"]]
    s["count"] = [bool(votes.sentence_patterns(t, patterns)) for t in s["text"]]
    v = s[s["vote"]]
    rows = []
    for mid, g in v.groupby("minute_id"):
        counts = g[g["count"]]
        rows.append({
            "minute_id": mid,
            "n_vote_sentences": len(g),
            "vote_in_core": bool(g["in_core"].any()),
            "vote_only_outside_core": not bool(g["in_core"].any()),
            "vote_in_context": bool((g["block"] == "context").any()),
            "vote_in_lead": bool((g["block"] == "lead").any()),
            "has_count": len(counts) > 0,
            "count_in_core": bool(counts["in_core"].any()) if len(counts) else False,
            "count_only_outside_core": len(counts) > 0 and not bool(counts["in_core"].any()),
        })  # fmt: skip
    return pd.DataFrame(rows)


def select_v2(sentences: list[dict[str, Any]], patterns: list[votes.Pattern]) -> tuple[list, int]:
    """Sentences of v2 in text order and how many were added to v1."""
    out, added = [], 0
    for s in sentences:
        if s["boilerplate"]:
            continue
        if s["in_core"]:
            out.append(s)
        elif s["block"] == "context" and reports_vote(s["text"], patterns):
            out.append(s)
            added += 1
    return out, added


def build_core_v2(cfg: Config) -> tuple[Path, Path]:
    import pandas as pd

    from banrep_minutas.metrics import load_inputs

    settings = Settings.from_config(cfg)
    patterns = votes.load_patterns(votes.lexicon_path(cfg))
    words = fw.load_function_words(cfg)
    from banrep_minutas.core_version import with_core_version

    meta, by_minute = load_inputs(with_core_version(cfg, "v1"))  # v2 is built from v1 here
    rows, segs = [], []
    for m in meta.to_dict("records"):
        chosen, added = select_v2(by_minute.get(m["minute_id"], []), patterns)
        tokens = [t for s in chosen for t in s["tokens"].split()]
        n = len(tokens)
        fwv = fw.minute_values(tokens, words, settings)
        rows.append({
            "minute_id": m["minute_id"],
            "n_sentences_added": added,
            "n_tokens_core_v2": n,
            "mtld_core_v2": (f.mtld(tokens, settings.mtld_threshold)
                             if n >= settings.mtld_min_tokens else nan),
            "mattr_core_v2": f.mattr(tokens, settings.mattr_window)
            if n >= settings.mattr_window else nan,
            "de_per_1000_v2": fwv["de_per_1000"],
            "n_tokens_without_de_v2": fwv["n_tokens_without_de"],
            "mtld_without_de_v2": fwv["mtld_without_de"],
            "n_tokens_content_v2": fwv["n_tokens_content"],
            "mtld_content_words_v2": fwv["mtld_content_words"],
        })  # fmt: skip
        for i, seg in enumerate(f.segments(tokens, settings.segment_size)):
            segs.append({"minute_id": m["minute_id"], "segment_idx": i, "ttr": f.ttr(seg)})
    folder = cfg.path("processed")
    paths = folder / TABLE, folder / SEGMENTS
    pd.DataFrame(rows).to_csv(paths[0], index=False, float_format="%.6g", lineterminator="\n")
    pd.DataFrame(segs).to_csv(paths[1], index=False, float_format="%.6g", lineterminator="\n")
    return paths


# --------------------------------------------------------------------------
# v1 and v2 side by side
# --------------------------------------------------------------------------

# label -> (v1 column, v1 log-n, v2 column, v2 log-n, by segment, controls v1, controls v2)
COMPARISONS = {
    "principal: MTLD": ("mtld_core_clean", "n_tokens_core_clean", "mtld_core_v2",
                        "n_tokens_core_v2", False, (), ()),
    "principal: MATTR": ("mattr_core_clean", "n_tokens_core_clean", "mattr_core_v2",
                         "n_tokens_core_v2", False, (), ()),
    "principal: TTR por segmento": ("ttr", "n_tokens_core_clean", "ttr", "n_tokens_core_v2",
                                    True, (), ()),
    "D35 (a) MTLD sin «de»": ("mtld_without_de", "n_tokens_without_de", "mtld_without_de_v2",
                              "n_tokens_without_de_v2", False, (), ()),
    "D35 (b) MTLD solo palabras de contenido": ("mtld_content_words", "n_tokens_content",
                                                "mtld_content_words_v2", "n_tokens_content_v2",
                                                False, (), ()),
    "D35 (c) MTLD con «de» como covariable": ("mtld_core_clean", "n_tokens_core_clean",
                                              "mtld_core_v2", "n_tokens_core_v2", False,
                                              ("de_per_1000",), ("de_per_1000_v2",)),
}  # fmt: skip


def load_tables(cfg: Config, minutes: Any, segments: Any) -> tuple[Any, Any, Any]:
    """Minute table with v1 (incl. D35) and v2 columns; v1 and v2 segment tables."""
    import pandas as pd

    from banrep_minutas.core_version import with_core_version

    folder = cfg.path("processed")
    # `minutes` and `segments` are the v1 tables; so is the D35 table read here (D39)
    table = fw.load_table(with_core_version(cfg, "v1"), minutes).merge(
        pd.read_csv(folder / TABLE), on="minute_id", how="left", validate="one_to_one"
    )
    labels = ["minute_id", "meeting_date", "regime", "format_regime", "transition",
              "in_base_sample", "n_tokens_core_clean", "n_tokens_core_v2"]  # fmt: skip
    seg_v1 = segments  # already labelled, with n_tokens_core_clean (load_analysis_data)
    seg_v2 = pd.read_csv(folder / SEGMENTS).merge(table[labels], on="minute_id", how="left")
    return table, seg_v1, seg_v2


def _fit_rows(cfg: Config, label: str, version: str, df: Any, col: str, log_n: str,
              cluster: str | None, controls: tuple[str, ...]) -> list[dict[str, Any]]:  # fmt: skip
    entry, exit_ = analysis._focal_dates(cfg)
    base = next(s for s in analysis.SPECS if s.role == "principal")
    spec = replace(base, controls=controls)
    fit = analysis.segmented_regression(
        df[df["in_base_sample"]], col, spec, entry, exit_, log_n,
        int(cfg.raw["analysis"]["hac_maxlags"]), cluster=cluster,
    )  # fmt: skip
    return [
        {"comparison": label, "core": version, "quantity": q["quantity"],
         "estimate": q["estimate"], "ci_low": q["ci_low"], "ci_high": q["ci_high"],
         "n_minutes_soto": fit.n_by_regime["focal"], "n_minutes_post": fit.n_by_regime["post"]}
        for q in fit.quantities
        if q["quantity"].startswith(fw.QUANTITIES)
    ]  # fmt: skip


def _placebo_rows(
    cfg: Config, label: str, version: str, ordered: Any, units: Any, col: str, log_n: str,
    clustered: bool, controls: tuple[str, ...],
) -> list[dict]:  # fmt: skip
    s = batch2.Settings.from_config(cfg)
    panel = inference.Panel(ordered, units, col, log_n, clustered, controls)
    focal = batch2.focal_cuts(panel, cfg)
    first, last = ordered["meeting_date"].iloc[0], ordered["meeting_date"].iloc[-1]
    rd = batch2.random_cut_dates(first, last, s, mult=40)
    post_lo = focal["salida"] + 1
    pdates = batch2.random_cut_dates(panel.dates[post_lo], last, s, mult=40)
    nulls = {
        "a": [b.estimate for b in inference.placebo_from_dates(
            panel, rd, s.window, s.hac_maxlags,
            eligible=lambda c, fc=focal: batch2._clean(c, fc, s.window), target=s.n_random)],
        "b'": [b.estimate for b, note, _ in batch2.board_placebos(panel, cfg, focal, s, True)
               if "contiene" not in note],
        "c": [b.estimate for b, note in batch2.format_placebos(panel, cfg, focal, s)
              if "contiene" not in note],
        "d": [b.estimate for b in inference.placebo_from_dates(
            panel, pdates, s.window, s.hac_maxlags,
            eligible=lambda c, lo_=post_lo: c > lo_, target=s.n_random, lo=post_lo)],
    }  # fmt: skip
    out = []
    for brk, cut in focal.items():
        ob = inference.local_break(panel, cut, s.window, s.hac_maxlags)
        row = {"comparison": label, "core": version, "break": brk,
               "observed": ob.estimate if ob else nan}  # fmt: skip
        for k, vals in nulls.items():
            row[f"percentile_{k}"] = inference.position_in_null(row["observed"], vals).percentile
            row[f"n_null_{k}"] = len(vals)
        if brk == "salida":
            threshold = float(cfg.raw["analysis"]["support_percentile"])
            row["support_d28"] = batch2.support_label(row["percentile_a"], row["percentile_d"],
                                                      threshold)  # fmt: skip
        out.append(row)
    return out


def compare(cfg: Config, minutes: Any, segments: Any) -> tuple[list[dict], list[dict]]:
    table, seg_v1, seg_v2 = load_tables(cfg, minutes, segments)
    ordered = table.sort_values("meeting_date").reset_index(drop=True)
    reg, plc = [], []
    for label, (c1, n1, c2, n2, by_seg, k1, k2) in COMPARISONS.items():
        for version, col, log_n, controls, seg in (("v1", c1, n1, k1, seg_v1),
                                                   ("v2", c2, n2, k2, seg_v2)):  # fmt: skip
            df = seg if by_seg else ordered
            reg += _fit_rows(cfg, label, version, df, col, log_n,
                             "minute_id" if by_seg else None, controls)  # fmt: skip
            units = seg if by_seg else ordered
            plc += _placebo_rows(cfg, label, version, ordered, units, col, log_n, by_seg,
                                 controls)  # fmt: skip
    return reg, plc


def write_comparison(cfg: Config, minutes: Any, segments: Any, tables_dir: Path) -> list[Path]:
    import pandas as pd

    from banrep_minutas.metrics import load_inputs

    reg, plc = compare(cfg, minutes, segments)
    paths = [tables_dir / "core_v2_regression.csv", tables_dir / "core_v2_placebo.csv",
             tables_dir / "core_v2_vote_audit.csv"]  # fmt: skip
    pd.DataFrame(reg).to_csv(paths[0], index=False, float_format="%.6g", lineterminator="\n")
    pd.DataFrame(plc).to_csv(paths[1], index=False, float_format="%.6g", lineterminator="\n")
    from banrep_minutas.core_version import with_core_version

    _, by_minute = load_inputs(with_core_version(cfg, "v1"))  # audit of the parsed core
    sentences = pd.DataFrame([s for ss in by_minute.values() for s in ss])
    audit = vote_audit(sentences, votes.load_patterns(votes.lexicon_path(cfg)))
    labels = minutes[["minute_id", "meeting_date", "regime", "format_regime", "transition"]]
    audit = labels.merge(audit, on="minute_id", how="left")
    audit.to_csv(paths[2], index=False, lineterminator="\n")
    return paths
