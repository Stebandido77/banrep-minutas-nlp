"""Phase 5, batch 2: event study, break scan, placebos, few-minute inference and
robustness (docs/decisiones.md D26). Writes tables under `analysis.tables_dir`.

Metrics: MTLD and MATTR per minute and TTR per segment, on the comparable core
without boilerplate. Lexicon densities stay out until the lexicons are frozen (D24).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from datetime import date
from math import isnan, nan
from pathlib import Path
from typing import Any

from banrep_minutas import analysis, events, inference
from banrep_minutas import features as f
from banrep_minutas.config import Config
from banrep_minutas.inference import Panel

LOG_N = "n_tokens_core_clean"
METRICS = {
    "mtld (minuta)": ("mtld_core_clean", False),
    "mattr (minuta)": ("mattr_core_clean", False),
    "ttr (segmento)": ("ttr", True),
}


@dataclass(frozen=True)
class Settings:
    window: int
    hac_maxlags: int
    n_random: int
    seed: int
    bootstrap_reps: int
    novelty_block: int

    @classmethod
    def from_config(cls, cfg: Config) -> Settings:
        a = cfg.raw["analysis"]
        return cls(
            window=int(a["event_window_meetings"]),
            hac_maxlags=int(a["hac_maxlags"]),
            n_random=int(a["placebo_random_dates"]),
            seed=cfg.random_seed,
            bootstrap_reps=int(a["bootstrap_reps"]),
            novelty_block=int(a.get("format_novelty_block", 3)),
        )


def panels(minutes: Any, segments: Any) -> dict[str, Panel]:
    """One Panel per metric over all meetings (transitions included), date-sorted."""
    ordered = minutes.sort_values("meeting_date").reset_index(drop=True)
    out = {}
    for label, (col, by_segment) in METRICS.items():
        units = segments if by_segment else ordered
        out[label] = Panel(ordered, units, col, LOG_N, clustered=by_segment)
    return out


def focal_cuts(panel: Panel, cfg: Config) -> dict[str, int]:
    entry, exit_ = analysis._focal_dates(cfg)
    return {"entrada": panel.position(entry), "salida": panel.position(exit_)}


# --------------------------------------------------------------------------
# 1. Event study
# --------------------------------------------------------------------------

EVENT_CONTRASTS = {
    "inmediato (k=0..2) − previo (k=-3..-1)": ((-3, -2, -1), (0, 1, 2)),
    "tardío (k=5..7) − previo (k=-3..-1)": ((-3, -2, -1), (5, 6, 7)),
    "tardío (k=5..7) − inmediato (k=0..2)": ((0, 1, 2), (5, 6, 7)),
    "previo lejano (k=-7..-4) − previo (k=-3..-1)": ((-3, -2, -1), (-7, -6, -5, -4)),
}


def run_event_studies(ps: dict[str, Panel], cfg: Config, s: Settings) -> tuple[list, list]:
    entry, exit_ = analysis._focal_dates(cfg)
    coefs, contrasts = [], []
    for label, panel in ps.items():
        for name, d in (("entrada", entry), ("salida", exit_)):
            cs, fit = events.event_study(panel, d, s.window, s.hac_maxlags)
            for c in cs:
                coefs.append({"metric": label, "break": name, **asdict(c)})
            for cname, (a, b) in EVENT_CONTRASTS.items():
                contrasts.append(
                    {"metric": label, "break": name, "contrast": cname,
                     **events.window_contrast(fit, a, b)}
                )  # fmt: skip
    return coefs, contrasts


# --------------------------------------------------------------------------
# 2. Break scan
# --------------------------------------------------------------------------


def known_events(cfg: Config) -> list[tuple[date, str]]:
    entry, exit_ = analysis._focal_dates(cfg)
    out = [(entry, "Soto: entrada"), (exit_, "Soto: salida")]
    for r in cfg.raw["format_regimes"][1:]:
        out.append((r["start"], f"formato: {r['name']}"))
    for e in cfg.board_events:
        if e.member != cfg.focal_member and e.date.year >= 2012:
            out.append((e.date, f"Junta: {e.member} ({e.kind}, {e.role})"))
    return out


def run_scans(ps: dict[str, Panel], cfg: Config, s: Settings) -> tuple[list, list]:
    evs = known_events(cfg)
    scan_rows, top_rows = [], []
    for label, panel in ps.items():
        for fmt_ctrl in (False, True):
            spec = "con efectos fijos de formato" if fmt_ctrl else "sin efectos fijos de formato"
            boundaries = [panel.position(r["start"]) for r in cfg.raw["format_regimes"][1:]]
            pts = events.break_scan(
                panel, s.hac_maxlags, fmt_ctrl, exclude_near=boundaries if fmt_ctrl else ()
            )
            for p in pts:
                scan_rows.append({"metric": label, "spec": spec, **asdict(p)})
            for rank, p in enumerate(events.top_breaks(pts, 3), start=1):
                ev, days = events.nearest_event(p.meeting_date, evs)
                top_rows.append(
                    {"metric": label, "spec": spec, "rank": rank,
                     "meeting_date": p.meeting_date, "wald": p.wald, "estimate": p.estimate,
                     "above_andrews_5pct": p.wald > events.ANDREWS_5PCT_Q1_TRIM15,
                     "nearest_event": ev, "days_from_event": days,
                     "days_from_soto_entry": (p.meeting_date - evs[0][0]).days,
                     "days_from_soto_exit": (p.meeting_date - evs[1][0]).days}
                )  # fmt: skip
    return scan_rows, top_rows


# --------------------------------------------------------------------------
# 3. Placebos
# --------------------------------------------------------------------------


def _clean(cut: int, focal: dict[str, int], window: int) -> bool:
    """The cut's window does not contain the focal member's entry or exit."""
    return all(abs(cut - c) > window for c in focal.values())


def run_placebos(ps: dict[str, Panel], cfg: Config, s: Settings) -> tuple[list, list]:
    """Null draws (one row per draw) and the position of each focal break."""
    first, last = (lambda d: (d[0], d[-1]))(next(iter(ps.values())).dates)
    draws, summary = [], []
    for label, panel in ps.items():
        focal = focal_cuts(panel, cfg)
        observed = {
            name: inference.local_break(panel, cut, s.window, s.hac_maxlags)
            for name, cut in focal.items()
        }
        post_lo = focal["salida"] + 1
        # (break, note, dates_verified); dates_verified is only filled for board changes
        nulls: dict[str, list[tuple[inference.Break, str, str]]] = {}
        # a. random dates, clean windows
        rd = random_cut_dates(first, last, s, mult=40)
        a = inference.placebo_from_dates(
            panel, rd, s.window, s.hac_maxlags,
            eligible=lambda c, fc=focal: _clean(c, fc, s.window), target=s.n_random,
        )  # fmt: skip
        nulls["a. fechas aleatorias"] = [(b, "", "") for b in a]
        ex = inference.placebo_exhaustive(
            panel, s.window, s.hac_maxlags, eligible=lambda c, fc=focal: _clean(c, fc, s.window)
        )
        nulls["a'. todos los cortes (exhaustivo)"] = [(b, "", "") for b in ex]
        # b. other board changes; b'. the same with verified dates only (D31)
        nulls["b. otros cambios de la Junta"] = board_placebos(panel, cfg, focal, s)
        nulls["b'. otros cambios de la Junta (solo fechas verificadas)"] = board_placebos(
            panel, cfg, focal, s, verified_only=True
        )
        # c. format changes as treatment
        fmt = format_placebos(panel, cfg, focal, s)
        nulls["c. cambios de formato"] = [(b, n, "") for b, n in fmt]
        # d. random cuts inside the post period only
        post_dates = random_cut_dates(panel.dates[post_lo], last, s, mult=40)
        d_ = inference.placebo_from_dates(
            panel, post_dates, s.window, s.hac_maxlags,
            eligible=lambda c, lo_=post_lo: c > lo_, target=s.n_random, lo=post_lo,
        )  # fmt: skip
        nulls["d. cortes dentro del periodo posterior"] = [(b, "", "") for b in d_]
        for null_name, items in nulls.items():
            for b, note, verified in items:
                draws.append(
                    {"metric": label, "null": null_name, "cut_date": panel.dates[b.cut],
                     "estimate": b.estimate, "n_before": b.n_before, "n_after": b.n_after,
                     "formats": b.formats, "note": note, "dates_verified": verified}
                )  # fmt: skip
            clean_vals = [b.estimate for b, note, _ in items if "contiene" not in note]
            for name, ob in observed.items():
                pos = inference.position_in_null(ob.estimate if ob else nan, clean_vals)
                summary.append(
                    {"metric": label, "break": name, "null": null_name,
                     "observed": ob.estimate if ob else nan,
                     "observed_n_before": ob.n_before if ob else 0,
                     "observed_n_after": ob.n_after if ob else 0,
                     "n_null": pos.n_null, "n_distinct_cuts": len({b.cut for b, *_ in items}),
                     "percentile": pos.percentile, "p_two_sided": pos.p_two_sided,
                     "p_one_sided": pos.p_one_sided}
                )  # fmt: skip
    return draws, summary


def random_cut_dates(first: date, last: date, s: Settings, mult: int) -> list[date]:
    """Enough seeded random dates to fill `n_random` eligible cuts."""
    return inference.random_cut_dates(first, last, s.n_random * mult, s.seed)


def verification_status(flags: Sequence[bool]) -> str:
    """'sí' if every board change at a cut has a verified date, 'no' if none, else 'parcial'."""
    return "sí" if all(flags) else "no" if not any(flags) else "parcial"


def board_placebos(
    panel: Panel, cfg: Config, focal: dict[str, int], s: Settings, verified_only: bool = False
) -> list[tuple[inference.Break, str, str]]:
    """Local break at each distinct cut implied by another member's board change.

    Each row says whether the dates behind the cut are verified (`verified` in
    `board_events`, D30). With `verified_only`, events with unverified dates are
    left out, so a cut survives only if a verified change falls on it (D31).
    """
    cuts: dict[int, list[str]] = {}
    flags: dict[int, list[bool]] = {}
    for e in cfg.board_events:
        if e.member == cfg.focal_member or (verified_only and not e.verified):
            continue
        cut = panel.position(e.date)
        if 0 < cut < len(panel.dates):
            mark = "" if e.verified else " [fecha sin verificar]"
            cuts.setdefault(cut, []).append(f"{e.member} ({e.kind}, {e.role}){mark}")
            flags.setdefault(cut, []).append(e.verified)
    out = []
    for cut in sorted(cuts):
        if cut in focal.values():
            continue  # same cut as the focal member: not a placebo
        b = inference.local_break(panel, cut, s.window, s.hac_maxlags)
        if b is None:
            continue
        note = "; ".join(cuts[cut])
        if not _clean(cut, focal, s.window):
            note += " [ventana contiene una fecha de Soto]"
        out.append((b, note, verification_status(flags[cut])))
    return out


def format_placebos(
    panel: Panel, cfg: Config, focal: dict[str, int], s: Settings
) -> list[tuple[inference.Break, str]]:
    """Local break at each format change (the format dummy is collinear and dropped)."""
    out = []
    for r in cfg.raw["format_regimes"][1:]:
        cut = panel.position(r["start"])
        b = inference.local_break(panel, cut, s.window, s.hac_maxlags)
        if b is None:
            continue
        note = r["name"]
        if not _clean(cut, focal, s.window):
            note += " [ventana contiene una fecha de Soto]"
        out.append((b, note))
    return out


# --------------------------------------------------------------------------
# 4. Few-minute comparisons: randomization first, bootstrap as a complement
# --------------------------------------------------------------------------


def run_few_minutes(ps: dict[str, Panel], minutes: Any, s: Settings) -> list[dict[str, Any]]:
    base = minutes[minutes["in_base_sample"]].sort_values("meeting_date")
    groups = {
        "entrada dentro de standard_2014 (Soto − pre)": (
            "standard_2014", "focal", "pre", "end",
        ),
        "salida dentro de elements_2021 (Soto − post)": (
            "elements_2021", "focal", "post", "start",
        ),
    }  # fmt: skip
    out = []
    for label, panel in ps.items():
        for name, (fmt, treated_regime, control_regime, where) in groups.items():
            fm = base[base["format_regime"] == fmt]
            treated = list(fm.loc[fm["regime"] == treated_regime, "minute_id"])
            control = list(fm.loc[fm["regime"] == control_regime, "minute_id"])
            units = panel.units[panel.units["minute_id"].isin(set(treated) | set(control))]
            obs = inference.level_shift(
                units, panel.metric, set(treated), LOG_N, s.hac_maxlags, panel.clustered
            )
            null = inference.block_randomization(
                panel.units, panel.metric, control, len(treated), where, LOG_N,
                s.hac_maxlags, panel.clustered,
            )  # fmt: skip
            pos = inference.position_in_null(obs, [r["estimate"] for r in null])
            lo, hi, n_ok = inference.stratified_bootstrap(
                units, panel.metric, treated, control, LOG_N, s.hac_maxlags,
                panel.clustered, s.bootstrap_reps, s.seed,
            )  # fmt: skip
            loo = []
            for drop in treated:
                rest = [m for m in treated if m != drop]
                sub = units[units["minute_id"] != drop]
                est = inference.level_shift(
                    sub, panel.metric, set(rest), LOG_N, s.hac_maxlags, panel.clustered
                )
                loo.append((est, drop))
            loo = [(e, m) for e, m in loo if not isnan(e)]
            weakest = min(loo, key=lambda x: abs(x[0])) if loo else (nan, "")
            n_treated = units.loc[
                units["minute_id"].isin(treated) & units[panel.metric].notna(), "minute_id"
            ].nunique()
            out.append(
                {"metric": label, "comparison": name, "estimate": obs,
                 "n_minutes_treated": n_treated, "n_minutes_control": len(control),
                 "randomization_n": pos.n_null, "randomization_percentile": pos.percentile,
                 "randomization_p_one_sided": pos.p_one_sided,
                 "randomization_p_two_sided": pos.p_two_sided,
                 "bootstrap_ci_low": lo, "bootstrap_ci_high": hi, "bootstrap_reps": n_ok,
                 "leave_one_out_min": min((e for e, _ in loo), default=nan),
                 "leave_one_out_max": max((e for e, _ in loo), default=nan),
                 "leave_one_out_weakest_without": weakest[1],
                 "leave_one_out_detail": "; ".join(f"sin {m}: {e:.4g}" for e, m in loo)}
            )  # fmt: skip
    return out


def run_format_novelty(ps: dict[str, Panel], minutes: Any, s: Settings) -> list[dict[str, Any]]:
    """First `novelty_block` minutes of each format vs the rest of the same format.

    The exit comparison inside elements_2021 is exactly this contrast (the focal
    member's last 3 minutes are the format's first 3). If other formats show a
    similar opening shift, a "new format" explanation fits as well as the exit.
    """
    ordered = minutes.sort_values("meeting_date")
    ordered = ordered[~ordered["transition"]]
    out = []
    for label, panel in ps.items():
        for fmt in sorted(set(ordered["format_regime"])):
            ids = list(ordered.loc[ordered["format_regime"] == fmt, "minute_id"])
            k = s.novelty_block
            if len(ids) < k + 4:
                continue
            units = panel.units[panel.units["minute_id"].isin(ids)]
            est = inference.level_shift(
                units, panel.metric, set(ids[:k]), LOG_N, s.hac_maxlags, panel.clustered
            )
            out.append(
                {"metric": label, "format_regime": fmt, "first_minutes": k,
                 "n_rest": len(ids) - k, "estimate_first_minus_rest": est,
                 "note": "corpus empieza en 2012: no son las primeras del formato"
                 if fmt == "long_2012" else ""}
            )  # fmt: skip
    return out


# --------------------------------------------------------------------------
# 5. Robustness
# --------------------------------------------------------------------------

ROBUST_SPECS = ("base", "standard_2014_nivel", "elements_2021_nivel")


def mattr_windows(cfg: Config, windows: Sequence[int]) -> Any:
    """MATTR of the core without boilerplate for several windows (NaN if shorter)."""
    import pandas as pd

    from banrep_minutas.metrics import VARIANTS, Settings, load_inputs, select_sentences

    settings = Settings.from_config(cfg)
    variant = next(v for v in VARIANTS if v.name == "core_clean")
    meta, by_minute = load_inputs(cfg)
    rows = []
    for mid in meta["minute_id"]:
        chosen = select_sentences(by_minute.get(mid, []), variant, settings.excluded_blocks)
        tokens = [t for s_ in chosen for t in s_["tokens"].split()]
        rows.append({"minute_id": mid, **{f"mattr_w{w}": f.mattr(tokens, w) for w in windows}})
    return pd.DataFrame(rows)


def run_robustness(
    minutes: Any, segments: Any, cfg: Config, s: Settings, windows: Sequence[int]
) -> list[dict[str, Any]]:
    entry, exit_ = analysis._focal_dates(cfg)
    minutes = minutes.merge(mattr_windows(cfg, windows), on="minute_id", how="left")
    with_transition = minutes["regime"].isin(analysis.BASE_REGIMES)
    base = minutes["in_base_sample"]
    no_risk = base & ~minutes["provenance_risk"].astype(bool)
    variants: list[tuple[str, str, Any, str, str | None, Any]] = [
        ("base", "mtld_core_clean", base, LOG_N, None, minutes),
        ("con minuta de transición", "mtld_core_clean", with_transition, LOG_N, None, minutes),
        ("sin copias con provenance_risk", "mtld_core_clean", no_risk, LOG_N, None, minutes),
        ("minuta completa", "mtld_full_clean", base, "n_tokens_full_clean", None, minutes),
        ("núcleo con boilerplate", "mtld_core_all", base, "n_tokens_core_all", None, minutes),
    ]
    for name, col, mask, logn, _, data in list(variants):
        variants.append((name, col.replace("mtld", "mattr"), mask, logn, None, data))
    for w in windows:
        variants.append((f"MATTR ventana {w}", f"mattr_w{w}", base, LOG_N, None, minutes))
    seg_base = segments["in_base_sample"]
    variants.append(("segmento: TTR, agrupado por minuta", "ttr", seg_base, LOG_N, "minute_id",
                     segments))  # fmt: skip
    variants.append(("segmento: MATTR(50), agrupado por minuta", "mattr", seg_base, LOG_N,
                     "minute_id", segments))  # fmt: skip
    specs = {sp.name: sp for sp in analysis.SPECS}
    wanted = {
        "base": ["cambio de nivel en la entrada", "durante − después"],
        "standard_2014_nivel": ["cambio de nivel en la entrada"],
        "elements_2021_nivel": ["durante − después"],
    }
    out = []
    for name, col, mask, logn, cluster, data in variants:
        df = data[mask]
        for spec_name in ROBUST_SPECS:
            role = robustness_role(name, col, spec_name)
            fit = analysis.segmented_regression(
                df, col, specs[spec_name], entry, exit_, logn, s.hac_maxlags, cluster=cluster
            )
            for q in fit.quantities:
                if any(q["quantity"].startswith(w) for w in wanted[spec_name]):
                    out.append(
                        {"variant": name, "metric": col, "spec": spec_name, "role": role,
                         "quantity": q["quantity"], "estimate": q["estimate"],
                         "ci_low": q["ci_low"], "ci_high": q["ci_high"],
                         "n_minutes_pre": fit.n_by_regime["pre"],
                         "n_minutes_soto": fit.n_by_regime["focal"],
                         "n_minutes_post": fit.n_by_regime["post"], "cov_type": fit.cov_type}
                    )  # fmt: skip
    return out


EXPLORATORY_VARIANTS = (
    "minuta completa",
    "MATTR ventana 50",
    "MATTR ventana 75",
    "MATTR ventana 150",
    "segmento: MATTR(50), agrupado por minuta",
)


def robustness_role(variant: str, metric: str, spec: str) -> str:
    """Role of a robustness row under the frozen specification (D28)."""
    if variant in EXPLORATORY_VARIANTS:
        return "exploratorio"
    principal_metrics = {"mtld_core_clean", "mattr_core_clean", "ttr"}
    if (
        spec == "base"
        and metric in principal_metrics
        and variant in ("base", "segmento: TTR, agrupado por minuta")
    ):
        return "principal"
    return "robustez"


# --------------------------------------------------------------------------
# Frozen main specification (D28)
# --------------------------------------------------------------------------


def support_label(pct_random: float, pct_post: float, threshold: float) -> str:
    """Rule fixed in D28: does the placebo evidence support the exit drop?

    "respalda" if the local exit break is at or below `threshold` percent in both the
    random-date null and the post-period null; "en parte" if in one of them; "no" if
    in neither. The exit break is a drop, so low percentiles are extreme.
    """
    hits = sum(not isnan(p) and p <= threshold for p in (pct_random, pct_post))
    return {2: "respalda", 1: "en parte", 0: "no"}[hits]


def principal_rows(
    minutes: Any, segments: Any, cfg: Config, s: Settings, placebo: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Main-spec estimates (entry and exit) with the placebo support of the exit."""
    entry, exit_ = analysis._focal_dates(cfg)
    spec = next(sp for sp in analysis.SPECS if sp.role == "principal")
    threshold = float(cfg.raw["analysis"].get("support_percentile", 5.0))
    data = {
        "mtld (minuta)": (minutes[minutes["in_base_sample"]], "mtld_core_clean", None),
        "mattr (minuta)": (minutes[minutes["in_base_sample"]], "mattr_core_clean", None),
        "ttr (segmento)": (segments[segments["in_base_sample"]], "ttr", "minute_id"),
    }
    pct = {(r["metric"], r["break"], r["null"][:2]): r["percentile"] for r in placebo}
    out = []
    for metric, (df, col, cluster) in data.items():
        fit = analysis.segmented_regression(
            df, col, spec, entry, exit_, LOG_N, s.hac_maxlags, cluster=cluster
        )
        for q in fit.quantities:
            if not q["quantity"].startswith(("cambio de nivel en la entrada", "durante − después")):
                continue
            brk = "entrada" if "entrada" in q["quantity"] else "salida"
            pa, pd_ = pct.get((metric, brk, "a."), nan), pct.get((metric, brk, "d."), nan)
            out.append(
                {"metric": metric, "quantity": q["quantity"], "estimate": q["estimate"],
                 "ci_low": q["ci_low"], "ci_high": q["ci_high"],
                 "n_minutes_pre": fit.n_by_regime["pre"],
                 "n_minutes_soto": fit.n_by_regime["focal"],
                 "n_minutes_post": fit.n_by_regime["post"],
                 "placebo_percentile_random_dates": pa, "placebo_percentile_post_period": pd_,
                 "placebo_support": support_label(pa, pd_, threshold) if brk == "salida" else "",
                 "role": "principal"}
            )  # fmt: skip
    return out


# --------------------------------------------------------------------------
# Pipeline
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Batch2Result:
    tables: dict[str, Path]
    summary: Path


def run_batch2(cfg: Config, progress: Callable[[str], None] | None = None) -> Batch2Result:
    import pandas as pd

    say = progress or (lambda _: None)
    s = Settings.from_config(cfg)
    minutes, segments = analysis.load_analysis_data(cfg)
    ps = panels(minutes, segments)
    tables_dir = cfg.root / cfg.raw["analysis"].get("tables_dir", "outputs/tables")
    tables_dir.mkdir(parents=True, exist_ok=True)
    out: dict[str, list[dict[str, Any]]] = {}
    say("event study")
    out["event_study"], out["event_study_contrasts"] = run_event_studies(ps, cfg, s)
    say("break scan")
    out["break_scan"], out["break_scan_top"] = run_scans(ps, cfg, s)
    say("placebos")
    out["placebo_draws"], out["placebo_summary"] = run_placebos(ps, cfg, s)
    say("few-minute inference")
    out["few_minutes"] = run_few_minutes(ps, minutes, s)
    out["format_novelty"] = run_format_novelty(ps, minutes, s)
    say("robustness")
    windows = [int(w) for w in cfg.raw["analysis"].get("mattr_windows", [50, 75, 100, 150])]
    out["robustness"] = run_robustness(minutes, segments, cfg, s, windows)
    out["principal"] = principal_rows(minutes, segments, cfg, s, out["placebo_summary"])
    for name, role in ROLES_BY_TABLE.items():
        for row in out[name]:
            row["role"] = role
    paths = {}
    for name, rows in out.items():
        path = tables_dir / f"{name}.csv"
        pd.DataFrame(rows).to_csv(path, index=False, float_format="%.6g", lineterminator="\n")
        paths[name] = path
    say("controls")
    from banrep_minutas.controls import write_controls

    paths.update(write_controls(cfg, minutes, segments, tables_dir))
    from banrep_minutas.chronology import write_chronology

    paths["chronology_exit"] = write_chronology(cfg, minutes, segments, tables_dir)
    from banrep_minutas import function_words

    if (cfg.path("processed") / function_words.TABLE).is_file():
        paths.update(function_words.write_results(cfg, minutes, tables_dir))
    summary = tables_dir / "phase5_batch2.md"
    summary.write_text(render(out, s), encoding="utf-8")
    return Batch2Result(paths, summary)


ROLES_BY_TABLE = {
    "event_study": "robustez",
    "event_study_contrasts": "robustez",
    "break_scan": "robustez",
    "break_scan_top": "robustez",
    "placebo_draws": "robustez",
    "placebo_summary": "robustez",
    "few_minutes": "robustez",
    "format_novelty": "exploratorio",
}


# --------------------------------------------------------------------------
# Markdown
# --------------------------------------------------------------------------


def _c(x: Any, d: int = 3) -> str:
    if isinstance(x, bool):
        return "sí" if x else "no"
    if isinstance(x, float):
        return "" if isnan(x) else f"{x:.{d}f}"
    return str(x)


def _table(rows: Sequence[dict[str, Any]], cols: Sequence[str], d: int = 3) -> list[str]:
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(_c(r.get(c), d) for c in cols) + " |" for r in rows]
    return lines


def render(out: dict[str, list[dict[str, Any]]], s: Settings) -> str:
    lines = [
        "# Fase 5, tanda 2: tablas de resultados",
        "",
        "Generado por `banrep-minutas analyze`. Especificación: `docs/metodologia.md` §4.4-4.6; "
        "decisiones: D26. Núcleo comparable sin boilerplate salvo donde se indica. "
        f"Ventana de {s.window} reuniones; semilla {s.seed}.",
        "",
        "## 0. Especificación principal congelada (D28)",
        "",
        "Regresión segmentada `base` de D25 sobre el núcleo sin boilerplate. `placebo_support` "
        "aplica la regla de D28 al salto local de la salida: «respalda» si queda en el "
        "percentil 5 o menos frente a fechas al azar y frente a cortes del periodo posterior, "
        "«en parte» si en uno de los dos, «no» si en ninguno. Todo lo demás en este archivo es "
        "robustez o exploratorio (columna `role` en cada CSV).",
        "",
        *_table(out["principal"],
                ["metric", "quantity", "estimate", "ci_low", "ci_high", "n_minutes_soto",
                 "placebo_percentile_random_dates", "placebo_percentile_post_period",
                 "placebo_support"]),
        "",
        "## 1. Event study: contrastes entre ventanas (robustez)",
        "",
        *_table(out["event_study_contrasts"],
                ["metric", "break", "contrast", "estimate", "ci_low", "ci_high"]),
        "",
        "## 2. Quiebre de fecha desconocida, las 3 mayores separadas por 4 reuniones "
        "(robustez)",
        "",
        f"Valor crítico asintótico del 5 % (Andrews 1993, una restricción, recorte del 15 %): "
        f"{events.ANDREWS_5PCT_Q1_TRIM15}.",
        "",
        *_table(out["break_scan_top"],
                ["metric", "spec", "rank", "meeting_date", "wald", "above_andrews_5pct",
                 "nearest_event", "days_from_event", "days_from_soto_entry",
                 "days_from_soto_exit"], d=2),
        "",
        "## 3. Placebos: posición del salto local de Soto en cada distribución nula (robustez)",
        "",
        "`percentile`: porcentaje de la distribución nula por debajo o igual a la estimación "
        "observada. `p_two_sided`: (1 + #|nulo| ≥ |obs|) / (1 + n). Los nulos excluyen los "
        "cortes cuya ventana contiene una fecha de Soto. El nulo b' repite b solo con las "
        "fechas de `board_events` verificadas (D31); en `placebo_draws.csv`, `dates_verified` "
        "dice si las fechas de cada corte de b están verificadas (sí, no o parcial).",
        "",
        *_table(out["placebo_summary"],
                ["metric", "break", "null", "observed", "observed_n_before", "observed_n_after",
                 "n_null", "n_distinct_cuts", "percentile", "p_two_sided"]),
        "",
        "## 4. Comparaciones con pocas minutas: aleatorización por bloques como inferencia "
        "principal de estas comparaciones, bootstrap como complemento (robustez)",
        "",
        *_table(out["few_minutes"],
                ["metric", "comparison", "estimate", "n_minutes_treated", "n_minutes_control",
                 "randomization_n", "randomization_percentile", "randomization_p_one_sided",
                 "bootstrap_ci_low", "bootstrap_ci_high", "leave_one_out_min",
                 "leave_one_out_max", "leave_one_out_weakest_without"]),
        "",
        "### Novedad del formato: primeras minutas de cada formato contra el resto "
        "(exploratorio)",
        "",
        *_table(out["format_novelty"],
                ["metric", "format_regime", "first_minutes", "n_rest",
                 "estimate_first_minus_rest", "note"]),
        "",
        "## 5. Robustez y variantes exploratorias",
        "",
        *_table(out["robustness"],
                ["variant", "role", "metric", "spec", "quantity", "estimate", "ci_low", "ci_high",
                 "n_minutes_pre", "n_minutes_soto", "n_minutes_post"]),
        "",
    ]  # fmt: skip
    return "\n".join(lines)
