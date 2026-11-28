"""Robustness controls on the frozen main specification (docs/decisiones.md D29).

The main specification (D28) is left as it is. These runs add, one at a time and
then together: a pandemic indicator, annual inflation of the previous month, the
policy rate in force before the meeting (if the file is there) and Minister of
Finance fixed effects. They are robustness checks, not the main specification.

The pandemic (D32) also enters as the share of pandemic terms in the core and with
two other ends of the calendar window. Those variants go one at a time and never
into the joint sets. `run_pandemic_lexical` re-estimates the main specification on
the metrics computed without the pandemic terms.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

from banrep_minutas import analysis, external
from banrep_minutas.config import Config

LOG_N = "n_tokens_core_clean"
PANDEMIC_CALENDAR = "pandemia (calendario, fin {end})"
PANDEMIC_SHARE = "pandemia (proporción de términos en el núcleo)"
PANDEMIC_BOTH = "pandemia (calendario hasta 2022-06-30 + proporción de términos)"


def read_pandemic_table(cfg: Config) -> Any:
    """data/processed/pandemic_by_minute.csv, or None if `banrep-minutas pandemic` has not run."""
    import pandas as pd

    path = cfg.path("processed") / "pandemic_by_minute.csv"
    return pd.read_csv(path) if path.is_file() else None


def control_columns(minutes: Any, cfg: Config) -> tuple[Any, dict[str, list[str]], list[str]]:
    """Add control columns to the minute table.

    Returns the table, the control sets {label: columns} that could be built and
    notes about the ones that could not (missing file, collinearity warnings).
    """
    out = minutes.copy()
    sets: dict[str, list[str]] = {}
    notes: list[str] = []
    ctrl = cfg.raw.get("controls", {})
    ext = cfg.raw.get("external", {})

    pan = ctrl.get("pandemic")
    pandemic_variants: dict[str, list[str]] = {}
    if pan:
        out["pandemic"] = [
            float(external.in_window(d, pan["start"], pan["end"])) for d in out["meeting_date"]
        ]
        sets[PANDEMIC_CALENDAR.format(end=pan["end"].isoformat())] = ["pandemic"]
        for alt in pan.get("end_alternatives", []):
            col = f"pandemic_to_{alt['end'].isoformat()}"
            out[col] = [
                float(external.in_window(d, pan["start"], alt["end"])) for d in out["meeting_date"]
            ]
            pandemic_variants[PANDEMIC_CALENDAR.format(end=alt["end"].isoformat())] = [col]
    share = read_pandemic_table(cfg)
    if share is not None:
        out = out.merge(share[["minute_id", "pandemic_share"]], on="minute_id", how="left")
        pandemic_variants[PANDEMIC_SHARE] = ["pandemic_share"]
        if pan:
            pandemic_variants[PANDEMIC_BOTH] = ["pandemic", "pandemic_share"]
    else:
        notes.append("pandemia (proporción de términos): falta correr `banrep-minutas pandemic`")

    annex_path = cfg.root / ext.get("dane_ipc_annex", "")
    if ext.get("dane_ipc_annex") and annex_path.is_file():
        annex = external.read_dane_annex(annex_path)
        mismatches = external.check_against_year_to_date(annex)
        if mismatches:
            notes.append("inflación reconstruida difiere del DANE: " + "; ".join(mismatches))
        annual = external.annual_inflation(annex.monthly)
        out["inflation_prev_month"] = [
            annual.get(external.previous_month(d)) for d in out["meeting_date"]
        ]
        if out["inflation_prev_month"].isna().any():
            notes.append("inflación: faltan meses para algunas reuniones")
        else:
            sets["inflación (mes previo)"] = ["inflation_prev_month"]
    else:
        missing = ext.get("dane_ipc_annex")
        notes.append(f"inflación: no está {missing} (ver data/external/README.md)")

    rate_path = cfg.root / ext.get("policy_rate_csv", "")
    if ext.get("policy_rate_csv") and rate_path.is_file():
        series = external.read_policy_rate(rate_path)
        out["policy_rate"] = [external.rate_before(series, d) for d in out["meeting_date"]]
        if out["policy_rate"].isna().any():
            notes.append("tasa de política: la serie no cubre todas las reuniones")
        else:
            sets["tasa de política (vigente antes de la reunión)"] = ["policy_rate"]
    else:
        notes.append(
            f"tasa de política: no está {ext.get('policy_rate_csv')} (ver data/external/README.md)"
        )

    ministers = [external.minister_at(d, cfg.board_events) for d in out["meeting_date"]]
    names = sorted({m for m in ministers if m})
    cols = []
    for name in names[1:]:  # first one (alphabetical) is the reference
        col = "minhacienda[" + name + "]"
        out[col] = [float(m == name) for m in ministers]
        cols.append(col)
    if cols:
        sets["ministro de Hacienda (efectos fijos)"] = cols

    macro = [c for label, cs in sets.items() if not label.startswith("ministro") for c in cs]
    sets.update(pandemic_variants)  # one at a time, never in the joint sets below
    if len(macro) > 1:
        # The minister's fixed effects are nearly collinear with the focal period
        # (D29), so the joint set is also reported without them.
        sets["pandemia + series macro (sin ministro)"] = macro
    joint = {k: v for k, v in sets.items() if k not in pandemic_variants}
    all_cols = [c for cs in joint.values() for c in cs]
    if len(joint) > 1:
        sets["todos los controles"] = list(dict.fromkeys(all_cols))
    return out, sets, notes


def run_controls(
    cfg: Config, minutes: Any, segments: Any
) -> tuple[list[dict[str, Any]], list[str]]:
    """Entry level change and exit contrast of the main spec with each control set."""
    entry, exit_ = analysis._focal_dates(cfg)
    maxlags = int(cfg.raw["analysis"]["hac_maxlags"])
    table, sets, notes = control_columns(minutes, cfg)
    extra = list(dict.fromkeys(c for cs in sets.values() for c in cs))  # unique, in order
    seg = segments.merge(table[["minute_id", *extra]], on="minute_id", how="left")
    base_spec = next(s for s in analysis.SPECS if s.role == "principal")
    data = {
        "mtld (minuta)": (table[table["in_base_sample"]], "mtld_core_clean", None),
        "mattr (minuta)": (table[table["in_base_sample"]], "mattr_core_clean", None),
        "ttr (segmento)": (seg[seg["in_base_sample"]], "ttr", "minute_id"),
    }
    out = []
    for label, cols in [("sin controles adicionales (principal)", []), *sets.items()]:
        spec = replace(base_spec, controls=tuple(cols), role="robustez" if cols else "principal")
        for metric, (df, col, cluster) in data.items():
            fit = analysis.segmented_regression(
                df, col, spec, entry, exit_, LOG_N, maxlags, cluster=cluster
            )
            for q in fit.quantities:
                if q["quantity"].startswith(("cambio de nivel en la entrada", "durante − después")):
                    # A rank-deficient design gives one arbitrary solution (pseudo-inverse):
                    # the numbers are not estimates, so they are not reported.
                    ok = not fit.rank_deficient
                    out.append(
                        {"controls": label, "role": spec.role, "metric": metric,
                         "quantity": q["quantity"],
                         "estimate": q["estimate"] if ok else float("nan"),
                         "ci_low": q["ci_low"] if ok else float("nan"),
                         "ci_high": q["ci_high"] if ok else float("nan"),
                         "identified": ok,
                         "n_minutes_pre": fit.n_by_regime["pre"],
                         "n_minutes_soto": fit.n_by_regime["focal"],
                         "n_minutes_post": fit.n_by_regime["post"],
                         "rank_deficient": fit.rank_deficient}
                    )  # fmt: skip
    return out, notes


LEXICAL_PAIRS = {
    "mtld (minuta)": ("mtld_core_clean", "mtld_no_pandemic", None),
    "mattr (minuta)": ("mattr_core_clean", "mattr_no_pandemic", None),
    "ttr (segmento)": ("ttr", "ttr", "minute_id"),
}


def run_pandemic_lexical(cfg: Config, minutes: Any, segments: Any) -> list[dict[str, Any]]:
    """Main spec on each metric with and without the pandemic terms (D32)."""
    import pandas as pd

    share = read_pandemic_table(cfg)
    seg_path = cfg.path("processed") / "segments_core_no_pandemic.csv"
    if share is None or not seg_path.is_file():
        return []
    entry, exit_ = analysis._focal_dates(cfg)
    maxlags = int(cfg.raw["analysis"]["hac_maxlags"])
    spec = next(s for s in analysis.SPECS if s.role == "principal")
    m = minutes.merge(
        share[["minute_id", "n_tokens_no_pandemic", "mtld_no_pandemic", "mattr_no_pandemic"]],
        on="minute_id", how="left", validate="one_to_one",
    )  # fmt: skip
    cols = ["minute_id", "meeting_date", "regime", "format_regime", "in_base_sample",
            LOG_N, "n_tokens_no_pandemic"]  # fmt: skip
    seg_no = pd.read_csv(seg_path).merge(m[cols], on="minute_id", how="left")
    seg_with = segments.merge(m[["minute_id", "n_tokens_no_pandemic"]], on="minute_id")
    out = []
    for metric, (col_with, col_without, cluster) in LEXICAL_PAIRS.items():
        if cluster:
            data = {
                "con términos de pandemia": (seg_with, col_with, LOG_N),
                "sin términos de pandemia": (seg_no, col_without, "n_tokens_no_pandemic"),
            }
        else:
            data = {
                "con términos de pandemia": (m, col_with, LOG_N),
                "sin términos de pandemia": (m, col_without, "n_tokens_no_pandemic"),
            }
        for text, (df, col, log_n) in data.items():
            fit = analysis.segmented_regression(
                df[df["in_base_sample"]], col, spec, entry, exit_, log_n, maxlags, cluster=cluster
            )
            for q in fit.quantities:
                if q["quantity"].startswith(("cambio de nivel en la entrada", "durante − después")):
                    out.append(
                        {"text": text, "role": "robustez", "metric": metric,
                         "quantity": q["quantity"], "estimate": q["estimate"],
                         "ci_low": q["ci_low"], "ci_high": q["ci_high"],
                         "n_minutes_pre": fit.n_by_regime["pre"],
                         "n_minutes_soto": fit.n_by_regime["focal"],
                         "n_minutes_post": fit.n_by_regime["post"]}
                    )  # fmt: skip
    return out


def minister_overlap(cfg: Config, minutes: Any) -> list[dict[str, Any]]:
    """Minutes per Minister of Finance and treatment regime (collinearity check)."""
    rows: dict[tuple[str, str], int] = {}
    base = minutes[minutes["in_base_sample"]]
    for d, regime in zip(base["meeting_date"], base["regime"], strict=True):
        key = (external.minister_at(d, cfg.board_events) or "?", regime)
        rows[key] = rows.get(key, 0) + 1
    return [{"minister": m, "regime": r, "n_minutes": n} for (m, r), n in sorted(rows.items())]


def write_controls(cfg: Config, minutes: Any, segments: Any, tables_dir: Path) -> dict[str, Path]:
    import pandas as pd

    rows, notes = run_controls(cfg, minutes, segments)
    paths = {
        "controls": tables_dir / "controls.csv",
        "minister_overlap": tables_dir / "minister_overlap.csv",
        "controls_notes": tables_dir / "controls_notes.txt",
        "pandemic_lexical": tables_dir / "pandemic_lexical.csv",
    }
    pd.DataFrame(rows).to_csv(paths["controls"], index=False, float_format="%.6g",
                              lineterminator="\n")  # fmt: skip
    pd.DataFrame(minister_overlap(cfg, minutes)).to_csv(
        paths["minister_overlap"], index=False, lineterminator="\n"
    )
    paths["controls_notes"].write_text("\n".join(notes) + "\n", encoding="utf-8")
    pd.DataFrame(run_pandemic_lexical(cfg, minutes, segments)).to_csv(
        paths["pandemic_lexical"], index=False, float_format="%.6g", lineterminator="\n"
    )
    return paths
