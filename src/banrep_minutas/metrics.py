"""Phase 4 pipeline: metrics per minute (docs/decisiones.md D23, D24).

Reads data/interim/sentences.parquet and minutes_meta.parquet and writes, under
data/processed/:

- metrics_by_minute.csv: one row per meeting (duplicates and parse errors excluded).
- metrics_length_correlations.csv: correlation of every metric with `n_tokens`.
- metrics_columns.csv: what each column measures and over which text.
- technical_lexicon_sensitivity.csv: period means with each technical sub-lexicon.
- metrics_report.md: short texts, correlations, sensitivity checks and column notes.

Finer units (segments and paragraphs) are in `units.py`.

Every metric is computed in four versions (`VARIANTS`): the comparable core or the
full minute, each with and without the sentences flagged as boilerplate. MATTR and
MTLD are NaN below their minimum length, with a boolean flag; nothing is imputed.
The math is in `features.py` (pure functions).
"""

from __future__ import annotations

import csv
import hashlib
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from math import isnan, nan
from pathlib import Path
from typing import Any

from banrep_minutas import features as f
from banrep_minutas.config import Config


@dataclass(frozen=True)
class Variant:
    name: str
    scope: str  # "core" or "full"
    boilerplate: str  # "without" (flagged sentences dropped) or "with"
    description: str


VARIANTS: tuple[Variant, ...] = (
    Variant("core_clean", "core", "without", "comparable core, boilerplate removed"),
    Variant("core_all", "core", "with", "comparable core, boilerplate kept"),
    Variant("full_clean", "full", "without", "full minute, boilerplate removed"),
    Variant("full_all", "full", "with", "full minute, boilerplate kept"),
)

# Lexicon densities: column prefix -> (lexicon name, description).
LEXICON_DENSITIES: dict[str, tuple[str, str]] = {
    "technical_density": ("technical", "technical terms (whole lexicon) per 100 tokens"),
    "technical_manual_density": (
        "technical_manual",
        "technical terms with source candidato_manual per 100 tokens",
    ),
    "technical_corpus_density": (
        "technical_corpus",
        "technical terms with source ngrama_frecuente_nucleo per 100 tokens",
    ),
    "hedging_density": ("hedging", "hedging (cautela) markers per 100 tokens"),
    "adversative_density": ("adversatives", "adversative and concessive markers per 100 tokens"),
}

METRICS: dict[str, str] = {
    "n_tokens": "word tokens (numbers excluded)",
    "n_sentences": "sentences with at least one word",
    "mattr": "moving-average type-token ratio, window `lexical.mattr_window`",
    "mtld": "measure of textual lexical diversity, threshold `lexical.mtld_threshold`",
    "mean_sentence_length": "mean words per sentence",
    "fernandez_huerta": "Fernández-Huerta readability (higher = easier)",
    "numeric_density": "numeric expressions per 100 word tokens",
    **{k: desc for k, (_, desc) in LEXICON_DENSITIES.items()},
    "technical_types": "distinct technical-lexicon terms used",
    "subordination": "subordinate clauses (advcl, acl, ccomp, csubj) per sentence",
    "bigram_novelty": "share of bigram types not used in the previous `features.novelty_history` "
    "minutes (NaN with a shorter history)",
    "tfidf_similarity_prev": "TF-IDF cosine similarity with the previous minute",
}
# Metrics whose relation with length is reported (counts are excluded).
CORRELATED = [m for m in METRICS if m not in ("n_tokens", "n_sentences")]
PERIODS = ("pre", "focal", "post")

META_COLUMNS = [
    "minute_id",
    "meeting_date",
    "meeting_date_basis",
    "regime",
    "focal_present",
    "treatment_basis",
    "transition",
    "format_regime",
    "format_regime_agrees",
    "provenance_risk",
    "days_since_previous",
    "technical_lexicon_sha256",
    "hedging_lexicon_sha256",
    "adversatives_lexicon_sha256",
]


@dataclass(frozen=True)
class Settings:
    mattr_window: int
    mtld_threshold: float
    mtld_min_tokens: int
    excluded_blocks: frozenset[str]
    novelty_history: int = 8
    segment_size: int = 100
    segment_mattr_window: int = 50

    @classmethod
    def from_config(cls, cfg: Config) -> Settings:
        lex = cfg.raw["lexical"]
        feats = cfg.raw.get("features", {})
        return cls(
            mattr_window=int(lex["mattr_window"]),
            mtld_threshold=float(lex["mtld_threshold"]),
            mtld_min_tokens=int(lex["min_tokens"]),
            excluded_blocks=frozenset(feats.get("full_minute_excluded_blocks", ["attendance"])),
            novelty_history=int(feats.get("novelty_history", 8)),
            segment_size=int(feats.get("segment_size", 100)),
            segment_mattr_window=int(feats.get("segment_mattr_window", 50)),
        )


# --------------------------------------------------------------------------
# Lexicons
# --------------------------------------------------------------------------

LEXICON_COLUMNS = ("term", "category", "source")
LEXICON_FILES = {
    "technical": "technical_lexicon",
    "hedging": "hedging_lexicon",
    "adversatives": "adversatives_lexicon",
}
TECHNICAL_SOURCES = {
    "technical_manual": "candidato_manual",
    "technical_corpus": "ngrama_frecuente_nucleo",
}


def load_lexicon(path: Path) -> list[dict[str, str]]:
    """Rows of a lexicon CSV; requires `term`, `category` and a non-empty `source`."""
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        raise ValueError(f"Empty lexicon: {path}")
    missing = [c for c in LEXICON_COLUMNS if c not in rows[0]]
    if missing:
        raise ValueError(f"Lexicon {path} lacks columns {missing}")
    seen: set[f.Term] = set()
    for i, row in enumerate(rows, start=2):
        if not row["term"].strip() or not row["source"].strip():
            raise ValueError(f"Lexicon {path}, line {i}: empty term or source")
        (key,) = f.compile_lexicon([row["term"]])
        if key in seen:
            raise ValueError(f"Lexicon {path}, line {i}: duplicate term {row['term']!r}")
        seen.add(key)
    return rows


def lexicon_sha256(path: Path) -> str:
    """SHA-256 of a lexicon file with line endings normalized to LF.

    Git may check the file out with CRLF on Windows; normalizing keeps the hash equal
    on every platform, so it identifies the lexicon version, not the checkout.
    """
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def load_lexicons(cfg: Config) -> tuple[dict[str, frozenset[f.Term]], dict[str, str]]:
    """Compiled lexicons by name (technical sub-lexicons included) and their hashes."""
    feats = cfg.raw["features"]
    compiled: dict[str, frozenset[f.Term]] = {}
    hashes: dict[str, str] = {}
    for name, key in LEXICON_FILES.items():
        path = cfg.root / feats[key]
        rows = load_lexicon(path)
        compiled[name] = f.compile_lexicon(r["term"] for r in rows)
        hashes[name] = lexicon_sha256(path)
        if name == "technical":
            for sub, source in TECHNICAL_SOURCES.items():
                compiled[sub] = f.compile_lexicon(r["term"] for r in rows if r["source"] == source)
    return compiled, hashes


# --------------------------------------------------------------------------
# Per-minute metrics
# --------------------------------------------------------------------------


def select_sentences(
    sentences: Sequence[dict[str, Any]], variant: Variant, excluded_blocks: frozenset[str]
) -> list[dict[str, Any]]:
    """Sentences of one minute that belong to `variant`, in text order."""
    out = []
    for s in sentences:
        if variant.scope == "core" and not s["in_core"]:
            continue
        if variant.scope == "full" and s["block"] in excluded_blocks:
            continue
        if variant.boilerplate == "without" and s["boilerplate"]:
            continue
        out.append(s)
    return out


def _subordinate_total(sentences: Sequence[dict[str, Any]]) -> int | None:
    values = [s.get("n_subordinate") for s in sentences]
    if any(v is None or (isinstance(v, float) and isnan(v)) for v in values):
        return None  # parsed without spaCy
    return int(sum(values))  # type: ignore[arg-type]


def text_metrics(
    sentences: Sequence[dict[str, Any]],
    lexicons: dict[str, frozenset[f.Term]],
    settings: Settings,
) -> dict[str, Any]:
    """Within-minute metrics of a list of sentence rows.

    Rows need `tokens`, `n_tokens`, `n_syllables`, `n_numbers` and, for
    subordination, `n_subordinate`. `lexicons` maps the names in LEXICON_DENSITIES
    (missing ones count as empty).
    """
    tokens = [t for s in sentences for t in s["tokens"].split()]
    lengths = [int(s["n_tokens"]) for s in sentences]
    n = len(tokens)
    n_sent = sum(1 for x in lengths if x > 0)
    short_mattr = n < settings.mattr_window
    short_mtld = n < settings.mtld_min_tokens
    out: dict[str, Any] = {
        "n_tokens": n,
        "n_sentences": n_sent,
        "mattr": nan if short_mattr else f.mattr(tokens, settings.mattr_window),
        "mattr_short": short_mattr,
        "mtld": nan if short_mtld else f.mtld(tokens, settings.mtld_threshold),
        "mtld_short": short_mtld,
        "mean_sentence_length": f.mean_sentence_length(lengths),
        "fernandez_huerta": f.fernandez_huerta(
            sum(int(s["n_syllables"]) for s in sentences), n, n_sent
        ),
        "numeric_density": f.per_100_tokens(sum(int(s["n_numbers"]) for s in sentences), n),
    }
    for column, (name, _) in LEXICON_DENSITIES.items():
        matches = f.lexicon_matches(tokens, lexicons.get(name, frozenset()))
        out[column] = f.per_100_tokens(len(matches), n)
        if name == "technical":
            out["technical_types"] = len(set(matches))
    sub = _subordinate_total(sentences)
    out["subordination"] = nan if sub is None else f.per_sentence(sub, n_sent)
    return out


def minute_row(
    meta: dict[str, Any],
    sentences: Sequence[dict[str, Any]],
    lexicons: dict[str, frozenset[f.Term]],
    settings: Settings,
) -> dict[str, Any]:
    """Metadata plus every within-minute metric, as `<metric>_<variant>` columns."""
    row = {c: meta.get(c) for c in META_COLUMNS}
    for v in VARIANTS:
        chosen = select_sentences(sentences, v, settings.excluded_blocks)
        for key, value in text_metrics(chosen, lexicons, settings).items():
            row[f"{key}_{v.name}"] = value
    return row


def add_cross_minute_metrics(
    rows: list[dict[str, Any]],
    sentences_by_minute: dict[str, Sequence[dict[str, Any]]],
    settings: Settings,
) -> None:
    """Bigram novelty and TF-IDF similarity with earlier minutes, in place.

    `rows` must be sorted by meeting date. Also fills `days_since_previous`, so a
    gap in the corpus (a missing minute) is visible next to both metrics.
    """
    prev_date = None
    for r in rows:
        d = r["meeting_date"]
        r["days_since_previous"] = (d - prev_date).days if prev_date is not None else None
        prev_date = d
    k = settings.novelty_history
    for v in VARIANTS:
        bigrams, docs = [], []
        for r in rows:
            chosen = select_sentences(
                sentences_by_minute.get(r["minute_id"], []), v, settings.excluded_blocks
            )
            token_lists = [s["tokens"].split() for s in chosen]
            bigrams.append(f.sentence_bigrams(token_lists))
            docs.append(" ".join(t for toks in token_lists for t in toks))
        sims = f.tfidf_similarity_with_previous(docs)
        for i, r in enumerate(rows):
            r[f"bigram_novelty_{v.name}"] = (
                f.bigram_novelty(bigrams[i], bigrams[i - k : i]) if i >= k else nan
            )
            r[f"tfidf_similarity_prev_{v.name}"] = sims[i]


def metric_columns() -> list[str]:
    cols = []
    for v in VARIANTS:
        for m in METRICS:
            cols.append(f"{m}_{v.name}")
            if m in ("mattr", "mtld"):
                cols.append(f"{m}_short_{v.name}")
    return cols


def column_notes(settings: Settings) -> list[dict[str, str]]:
    """Data dictionary: one entry per column of metrics_by_minute.csv."""
    meta_desc = {
        "days_since_previous": "days since the previous meeting in the corpus "
        "(large values flag missing minutes)",
        "technical_lexicon_sha256": "SHA-256 of lexicons/technical_terms.csv (LF line endings)",
        "hedging_lexicon_sha256": "SHA-256 of lexicons/hedging_terms.csv (LF line endings)",
        "adversatives_lexicon_sha256": "SHA-256 of lexicons/adversatives_terms.csv "
        "(LF line endings)",
    }
    notes = [
        {
            "column": c,
            "scope": "meta",
            "boilerplate": "",
            "description": meta_desc.get(c, "from minutes_meta"),
        }
        for c in META_COLUMNS
    ]
    for v in VARIANTS:
        scope = (
            "comparable core (in_core)"
            if v.scope == "core"
            else "full minute without blocks: " + ", ".join(sorted(settings.excluded_blocks))
        )
        for m, desc in METRICS.items():
            notes.append(
                {
                    "column": f"{m}_{v.name}",
                    "scope": scope,
                    "boilerplate": v.boilerplate,
                    "description": desc,
                }
            )
            if m in ("mattr", "mtld"):
                limit = settings.mattr_window if m == "mattr" else settings.mtld_min_tokens
                notes.append(
                    {
                        "column": f"{m}_short_{v.name}",
                        "scope": scope,
                        "boilerplate": v.boilerplate,
                        "description": f"True if n_tokens < {limit}: {m} is NaN, not imputed",
                    }
                )
    return notes


# --------------------------------------------------------------------------
# Length diagnostics
# --------------------------------------------------------------------------


def short_text_counts(
    rows: Sequence[dict[str, Any]], settings: Settings, by: str
) -> list[dict[str, Any]]:
    """Per value of `by` and variant: minutes below the MATTR and MTLD minimums."""
    groups: dict[Any, list[dict[str, Any]]] = {}
    for r in rows:
        groups.setdefault(r[by], []).append(r)
    out = []
    for key in sorted(groups, key=str):
        g = groups[key]
        for v in VARIANTS:
            n_col = f"n_tokens_{v.name}"
            out.append(
                {
                    by: key,
                    "variant": v.name,
                    "n_minutes": len(g),
                    f"below_{settings.mattr_window}": sum(
                        r[n_col] < settings.mattr_window for r in g
                    ),
                    f"below_{settings.mtld_min_tokens}": sum(
                        r[n_col] < settings.mtld_min_tokens for r in g
                    ),
                    "minute_ids_below_mtld": " ".join(
                        r["minute_id"] for r in g if r[n_col] < settings.mtld_min_tokens
                    ),
                }
            )
    return out


def short_text_list(rows: Sequence[dict[str, Any]], settings: Settings) -> list[dict[str, Any]]:
    """One entry per minute whose core is below the MTLD minimum in some core variant."""
    out = []
    for r in rows:
        sizes = {v.name: r[f"n_tokens_{v.name}"] for v in VARIANTS if v.scope == "core"}
        if min(sizes.values()) < settings.mtld_min_tokens:
            out.append(
                {
                    "minute_id": r["minute_id"],
                    "meeting_date": r["meeting_date"],
                    "format_regime": r["format_regime"],
                    "regime": r["regime"],
                    **{f"n_tokens_{k}": n for k, n in sizes.items()},
                }
            )
    return out


def length_correlations(rows: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Pearson and Spearman correlation of each metric with n_tokens, per variant."""
    from scipy import stats

    out = []
    for v in VARIANTS:
        for m in CORRELATED:
            pairs = [
                (r[f"n_tokens_{v.name}"], r[f"{m}_{v.name}"])
                for r in rows
                if not _is_nan(r[f"{m}_{v.name}"])
            ]
            if len(pairs) < 3 or len({y for _, y in pairs}) < 2 or len({x for x, _ in pairs}) < 2:
                pearson = spearman = nan  # undefined for constant input
            else:
                xs, ys = zip(*pairs, strict=True)
                pearson = float(stats.pearsonr(xs, ys).statistic)
                spearman = float(stats.spearmanr(xs, ys).statistic)
            out.append(
                {
                    "metric": m,
                    "variant": v.name,
                    "n": len(pairs),
                    "pearson_n_tokens": pearson,
                    "spearman_n_tokens": spearman,
                }
            )
    return out


def _is_nan(x: Any) -> bool:
    return x is None or (isinstance(x, float) and isnan(x))


# --------------------------------------------------------------------------
# Period comparisons (descriptive; inference is Phase 5)
# --------------------------------------------------------------------------


def period_means(rows: Iterable[dict[str, Any]], column: str) -> dict[str, float]:
    """Mean of `column` per treatment regime in PERIODS (NaN values skipped)."""
    acc: dict[str, list[float]] = {p: [] for p in PERIODS}
    for r in rows:
        if r.get("regime") in acc and not _is_nan(r.get(column)):
            acc[r["regime"]].append(float(r[column]))
    return {p: (sum(v) / len(v) if v else nan) for p, v in acc.items()}


def _sign(x: float) -> str:
    if isnan(x):
        return "nan"
    return "+" if x > 0 else "-" if x < 0 else "0"


def period_order(means: dict[str, float]) -> str:
    """Periods from highest to lowest mean, e.g. "focal > post > pre"."""
    valid = [(v, p) for p, v in means.items() if not isnan(v)]
    return " > ".join(p for _, p in sorted(valid, reverse=True))


def period_summary(rows: Sequence[dict[str, Any]], column: str) -> dict[str, Any]:
    """Means, the two differences (focal - pre, post - focal), their signs and the order."""
    m = period_means(rows, column)
    d1, d2 = m["focal"] - m["pre"], m["post"] - m["focal"]
    return {
        "mean_pre": m["pre"],
        "mean_focal": m["focal"],
        "mean_post": m["post"],
        "focal_minus_pre": d1,
        "post_minus_focal": d2,
        "sign_focal_minus_pre": _sign(d1),
        "sign_post_minus_focal": _sign(d2),
        "order": period_order(m),
    }


def technical_sensitivity(rows: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """Period summary of technical density with each lexicon, in every text variant.

    `same_as_full_lexicon` says whether the signs and the order match the whole
    lexicon's in the same text variant.
    """
    lexicon_cols = {
        "full_lexicon": "technical_density",
        "manual_only": "technical_manual_density",
        "corpus_only": "technical_corpus_density",
    }
    out = []
    for v in VARIANTS:
        reference = period_summary(rows, f"technical_density_{v.name}")
        for lex, col in lexicon_cols.items():
            s = period_summary(rows, f"{col}_{v.name}")
            same = all(
                s[k] == reference[k]
                for k in ("sign_focal_minus_pre", "sign_post_minus_focal", "order")
            )
            out.append({"lexicon": lex, "variant": v.name, **s, "same_as_full_lexicon": same})
    return out


def boilerplate_sensitivity(rows: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    """For each metric and scope: do signs and order change when boilerplate is removed?"""
    out = []
    for scope in ("core", "full"):
        for m in CORRELATED:
            clean = period_summary(rows, f"{m}_{scope}_clean")
            kept = period_summary(rows, f"{m}_{scope}_all")
            out.append(
                {
                    "metric": m,
                    "scope": scope,
                    "order_clean": clean["order"],
                    "order_all": kept["order"],
                    "same_signs_and_order": all(
                        clean[k] == kept[k]
                        for k in ("sign_focal_minus_pre", "sign_post_minus_focal", "order")
                    ),
                }
            )
    return out


# --------------------------------------------------------------------------
# Pipeline
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class MetricsResult:
    table: Path
    correlations: Path
    columns: Path
    sensitivity: Path
    report: Path
    rows: list[dict[str, Any]]
    short_by_format: list[dict[str, Any]]
    short_by_regime: list[dict[str, Any]]
    lexicon_hashes: dict[str, str]


def unique_meetings(meta: Any) -> Any:
    """Rows of minutes_meta that are one meeting each: no duplicates, no parse errors."""
    return meta[meta["duplicate_of"].isna() & meta["parse_error"].isna()]


def load_inputs(cfg: Config) -> tuple[Any, dict[str, list[dict[str, Any]]]]:
    """Unique meetings (sorted by date) and their sentence rows in text order."""
    import pandas as pd

    interim = cfg.path("interim")
    meta = unique_meetings(pd.read_parquet(interim / "minutes_meta.parquet"))
    meta = meta.sort_values("meeting_date")
    from banrep_minutas.core_version import read_sentences

    sentences = read_sentences(cfg)  # core version of config (D39)
    by_minute = {
        k: g.sort_values("sentence_idx").to_dict("records")
        for k, g in sentences.groupby("minute_id")
    }
    return meta, by_minute


def build_metrics_table(
    cfg: Config, on_short_texts: Callable[[list[dict[str, Any]]], None] | None = None
) -> MetricsResult:
    """Compute the metrics and write the files listed in the module docstring.

    `on_short_texts` receives the short-text counts by format regime before the
    metrics are written, so the CLI can report them first.
    """
    import pandas as pd

    settings = Settings.from_config(cfg)
    processed = cfg.path("processed")
    meta, by_minute = load_inputs(cfg)
    lexicons, hashes = load_lexicons(cfg)

    rows = [
        minute_row(m, by_minute.get(m["minute_id"], []), lexicons, settings)
        for m in meta.to_dict("records")
    ]
    for r in rows:
        for name, h in hashes.items():
            r[f"{name}_lexicon_sha256"] = h
    add_cross_minute_metrics(rows, by_minute, settings)
    short_by_format = short_text_counts(rows, settings, "format_regime")
    short_by_regime = short_text_counts(rows, settings, "regime")
    if on_short_texts is not None:
        on_short_texts(short_by_format)

    processed.mkdir(parents=True, exist_ok=True)
    table = processed / "metrics_by_minute.csv"
    pd.DataFrame(rows, columns=META_COLUMNS + metric_columns()).to_csv(
        table, index=False, float_format="%.6g", lineterminator="\n"
    )
    corr = length_correlations(rows)
    correlations = processed / "metrics_length_correlations.csv"
    pd.DataFrame(corr).to_csv(correlations, index=False, float_format="%.4f", lineterminator="\n")
    columns = processed / "metrics_columns.csv"
    pd.DataFrame(column_notes(settings)).to_csv(columns, index=False, lineterminator="\n")
    tech = technical_sensitivity(rows)
    sensitivity = processed / "technical_lexicon_sensitivity.csv"
    pd.DataFrame(tech).to_csv(sensitivity, index=False, float_format="%.4f", lineterminator="\n")
    report = processed / "metrics_report.md"
    report.write_text(
        render_report(
            rows, corr, short_by_format, short_by_regime, tech, boilerplate_sensitivity(rows),
            hashes, settings,
        ),
        encoding="utf-8",
    )  # fmt: skip
    short_doc = cfg.raw["features"].get("short_texts_doc")
    if short_doc:
        (cfg.root / short_doc).write_text(
            render_short_texts_doc(short_by_format, short_by_regime, rows, settings),
            encoding="utf-8",
        )
    return MetricsResult(
        table, correlations, columns, sensitivity, report, rows, short_by_format,
        short_by_regime, hashes,
    )  # fmt: skip


# --------------------------------------------------------------------------
# Markdown
# --------------------------------------------------------------------------


def _cell(x: Any) -> str:
    if isinstance(x, bool):
        return "sí" if x else "no"
    if isinstance(x, float):
        return "" if isnan(x) else f"{x:.2f}"
    return "" if x is None else str(x)


def md_table(rows: Sequence[dict[str, Any]], cols: Sequence[str]) -> list[str]:
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(_cell(r[c]) for c in cols) + " |" for r in rows]
    return lines


def render_short_texts_doc(
    short_by_format: Sequence[dict[str, Any]],
    short_by_regime: Sequence[dict[str, Any]],
    rows: Sequence[dict[str, Any]],
    settings: Settings,
) -> str:
    """docs/nucleos_cortos.md: cores left as NaN for being short (generated)."""
    lo, hi = f"below_{settings.mattr_window}", f"below_{settings.mtld_min_tokens}"
    core_fmt = [r for r in short_by_format if r["variant"].startswith("core")]
    core_reg = [r for r in short_by_regime if r["variant"].startswith("core")]
    full_short = sum(r[hi] for r in short_by_format if r["variant"].startswith("full"))
    listed = short_text_list(rows, settings)
    return "\n".join(
        [
            "# Núcleos cortos: MATTR y MTLD en NaN",
            "",
            "Generado por `banrep-minutas features` (D23, D24). No se edita a mano.",
            "",
            f"- MATTR queda en NaN si el texto tiene menos de {settings.mattr_window} tokens; "
            f"MTLD, si tiene menos de {settings.mtld_min_tokens}. Se marca con "
            "`mattr_short_*` y `mtld_short_*` en `data/processed/metrics_by_minute.csv`. "
            "No se imputa.",
            "- `core_clean`: núcleo sin boilerplate (especificación base). `core_all`: núcleo "
            "con boilerplate.",
            f"- La minuta completa no tiene ningún caso bajo {settings.mtld_min_tokens} tokens."
            if full_short == 0
            else f"- La minuta completa tiene {full_short} casos bajo "
            f"{settings.mtld_min_tokens} tokens (sumando sus dos versiones).",
            "",
            "## Por régimen de formato",
            "",
            *md_table(core_fmt, ["format_regime", "variant", "n_minutes", lo, hi]),
            "",
            "## Por régimen de tratamiento",
            "",
            *md_table(core_reg, ["regime", "variant", "n_minutes", lo, hi]),
            "",
            "## Minutas afectadas",
            "",
            *md_table(
                listed,
                ["meeting_date", "minute_id", "format_regime", "regime"]
                + [f"n_tokens_{v.name}" for v in VARIANTS if v.scope == "core"],
            ),
            "",
        ]
    )


def render_report(
    rows: Sequence[dict[str, Any]],
    corr: Sequence[dict[str, Any]],
    short_by_format: Sequence[dict[str, Any]],
    short_by_regime: Sequence[dict[str, Any]],
    tech: Sequence[dict[str, Any]],
    boiler: Sequence[dict[str, Any]],
    hashes: dict[str, str],
    settings: Settings,
) -> str:
    """Markdown summary written next to the CSV (generated; do not edit by hand)."""
    lo, hi = f"below_{settings.mattr_window}", f"below_{settings.mtld_min_tokens}"
    core = [r for r in short_by_format if r["variant"].startswith("core")]
    lines = [
        "# Métricas por minuta (Fase 4)",
        "",
        "Archivo generado por `banrep-minutas features`. No se edita a mano. Decisiones: "
        "`docs/decisiones.md` D23 y D24. Definiciones: `docs/metodologia.md`.",
        "",
        f"- {len(rows)} minutas (una por reunión).",
        "- Cada métrica tiene cuatro columnas: `_core_clean` y `_core_all` son del **núcleo "
        "comparable** (discusión y decisión), sin y con boilerplate; `_full_clean` y "
        "`_full_all` son de la **minuta completa** sin la lista de asistentes, sin y con "
        "boilerplate. El detalle por columna está en `metrics_columns.csv`.",
        f"- MATTR es NaN con menos de {settings.mattr_window} tokens y MTLD con menos de "
        f"{settings.mtld_min_tokens}; la columna `*_short_*` lo marca. No se imputa. "
        "Detalle en `docs/nucleos_cortos.md`.",
        "",
        "## Versión de los léxicos",
        "",
        "Hay que congelar estos léxicos antes de la Fase 5. Si un hash cambia, las métricas "
        "de léxico de corridas anteriores dejan de ser comparables.",
        "",
        *[f"- `{name}`: `{h}`" for name, h in hashes.items()],
        "",
        "## Textos cortos en el núcleo, por régimen de formato",
        "",
        *md_table(core, ["format_regime", "variant", "n_minutes", lo, hi]),
        "",
        "## Densidad técnica según el léxico",
        "",
        "Promedios por periodo. `same_as_full_lexicon` dice si los signos de las dos "
        "diferencias y el orden de los periodos coinciden con los del léxico completo.",
        "",
        *md_table(
            tech,
            [
                "lexicon",
                "variant",
                "mean_pre",
                "mean_focal",
                "mean_post",
                "order",
                "same_as_full_lexicon",
            ],
        ),  # fmt: skip
        "",
        "## Con y sin boilerplate",
        "",
        "¿Cambian los signos de las diferencias entre periodos o su orden al quitar el "
        "boilerplate?",
        "",
        *md_table(boiler, ["metric", "scope", "order_clean", "order_all", "same_signs_and_order"]),
        "",
        "## Correlación con `n_tokens`",
        "",
        "Cada métrica contra el número de tokens de su misma versión del texto.",
        "",
        *md_table(corr, ["metric", "variant", "n", "pearson_n_tokens", "spearman_n_tokens"]),
        "",
    ]
    return "\n".join(lines)
