import csv
import math
from dataclasses import replace
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from banrep_minutas import features as f
from banrep_minutas import metrics
from banrep_minutas.config import load_config

LEXICONS_DIR = Path(__file__).resolve().parents[1] / "lexicons"
SETTINGS = metrics.Settings(
    mattr_window=5,
    mtld_threshold=0.72,
    mtld_min_tokens=8,
    excluded_blocks=frozenset({"attendance"}),
    novelty_history=1,
)


def sentence(text, block="core", in_core=True, boilerplate=False, n_numbers=0, n_sub=0):
    tokens = text.split()
    return {
        "tokens": text,
        "n_tokens": len(tokens),
        "n_syllables": 2 * len(tokens),
        "n_numbers": n_numbers,
        "n_subordinate": n_sub,
        "block": block,
        "in_core": in_core,
        "boilerplate": boilerplate,
    }


SENTENCES = [
    sentence("carlos garcia ana perez", block="attendance", in_core=False),
    sentence("el pib crece y la inflacion baja", block="context", in_core=False, n_numbers=2),
    sentence("la junta decidio mantener la tasa", boilerplate=True),
    sentence("los directores discutieron la inflacion basica y el pib", n_numbers=1, n_sub=2),
]
LEXICONS = {
    "technical": f.compile_lexicon(["pib", "inflación básica"]),
    "technical_manual": f.compile_lexicon(["inflación básica"]),
    "technical_corpus": f.compile_lexicon(["pib"]),
    "hedging": f.compile_lexicon(["podría"]),
    "adversatives": f.compile_lexicon(["pero", "sin embargo"]),
}


def test_select_sentences_by_variant():
    by_name = {v.name: v for v in metrics.VARIANTS}
    pick = metrics.select_sentences
    assert pick(SENTENCES, by_name["core_all"], SETTINGS.excluded_blocks) == SENTENCES[2:]
    assert pick(SENTENCES, by_name["core_clean"], SETTINGS.excluded_blocks) == SENTENCES[3:]
    assert pick(SENTENCES, by_name["full_all"], SETTINGS.excluded_blocks) == SENTENCES[1:]
    assert pick(SENTENCES, by_name["full_clean"], SETTINGS.excluded_blocks) == [
        SENTENCES[1],
        SENTENCES[3],
    ]


def test_text_metrics_values_and_short_text_flags():
    m = metrics.text_metrics(SENTENCES[3:], LEXICONS, SETTINGS)
    assert m["n_tokens"] == 9 and m["n_sentences"] == 1
    assert not m["mattr_short"] and not math.isnan(m["mattr"])
    assert not m["mtld_short"]
    assert m["mean_sentence_length"] == 9
    assert m["fernandez_huerta"] == pytest.approx(206.84 - 60 * 2 - 1.02 * 9)
    assert m["numeric_density"] == pytest.approx(100 / 9)
    assert m["technical_density"] == pytest.approx(200 / 9)
    assert m["technical_manual_density"] == pytest.approx(100 / 9)
    assert m["technical_corpus_density"] == pytest.approx(100 / 9)
    assert m["hedging_density"] == 0 and m["adversative_density"] == 0
    assert m["technical_types"] == 2
    assert m["subordination"] == 2

    short = metrics.text_metrics(SENTENCES[2:3], LEXICONS, SETTINGS)  # 6 tokens
    assert not short["mattr_short"] and short["mtld_short"]
    assert math.isnan(short["mtld"])
    empty = metrics.text_metrics([], LEXICONS, SETTINGS)
    assert empty["mattr_short"] and math.isnan(empty["mattr"])
    assert math.isnan(empty["fernandez_huerta"]) and math.isnan(empty["numeric_density"])
    assert math.isnan(empty["subordination"])


def test_subordination_is_nan_without_spacy_counts():
    rows = [{**SENTENCES[3], "n_subordinate": None}]
    assert math.isnan(metrics.text_metrics(rows, LEXICONS, SETTINGS)["subordination"])


def test_minute_row_has_every_within_minute_metric():
    row = metrics.minute_row({"minute_id": "m"}, SENTENCES, LEXICONS, SETTINGS)
    cross = ("bigram_novelty", "tfidf_similarity_prev")
    expected = [c for c in metrics.metric_columns() if not c.startswith(cross)]
    assert set(expected) <= set(row)
    assert row["n_tokens_full_all"] == 22  # attendance names excluded
    assert row["n_tokens_core_clean"] == 9


def test_cross_minute_metrics_use_only_earlier_minutes():
    def minute(mid, d, text):
        return {"minute_id": mid, "meeting_date": d}, [sentence(text)]

    data = [
        minute("a", date(2020, 1, 1), "la tasa sube"),
        minute("b", date(2020, 2, 1), "la tasa sube"),
        minute("c", date(2020, 3, 15), "la tasa baja hoy"),
    ]
    rows = [{**m} for m, _ in data]
    by_minute = {m["minute_id"]: s for m, s in data}
    metrics.add_cross_minute_metrics(rows, by_minute, SETTINGS)
    assert [r["days_since_previous"] for r in rows] == [None, 31, 43]
    novelty = [r["bigram_novelty_core_clean"] for r in rows]
    assert math.isnan(novelty[0])  # history shorter than novelty_history
    assert novelty[1] == 0  # same bigrams as the previous minute
    assert novelty[2] == pytest.approx(2 / 3)  # "tasa baja", "baja hoy" are new
    sims = [r["tfidf_similarity_prev_core_clean"] for r in rows]
    assert math.isnan(sims[0]) and sims[1] == pytest.approx(1.0) and 0 < sims[2] < 1


def test_column_notes_cover_every_column():
    notes = metrics.column_notes(SETTINGS)
    names = [n["column"] for n in notes]
    assert names == metrics.META_COLUMNS + metrics.metric_columns()
    core = next(n for n in notes if n["column"] == "mattr_core_clean")
    assert core["scope"].startswith("comparable core") and core["boilerplate"] == "without"


def test_load_lexicon_rejects_missing_source_and_duplicates(tmp_path):
    path = tmp_path / "lex.csv"
    path.write_text("term,category,source\npib,actividad,\n", encoding="utf-8")
    with pytest.raises(ValueError, match="empty term or source"):
        metrics.load_lexicon(path)
    path.write_text("term,category,source\nPIB,a,x\npib,a,y\n", encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        metrics.load_lexicon(path)
    path.write_text("term,category,source\naun cuando,a,x\naún cuando,a,y\n", encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate"):
        metrics.load_lexicon(path)


def test_lexicon_hash_ignores_line_endings(tmp_path):
    lf, crlf = tmp_path / "lf.csv", tmp_path / "crlf.csv"
    lf.write_bytes(b"term,category,source\npib,a,x\n")
    crlf.write_bytes(b"term,category,source\r\npib,a,x\r\n")
    assert metrics.lexicon_sha256(lf) == metrics.lexicon_sha256(crlf)
    crlf.write_bytes(b"term,category,source\r\npib,a,y\r\n")
    assert metrics.lexicon_sha256(lf) != metrics.lexicon_sha256(crlf)


@pytest.mark.parametrize(
    "name,min_terms", [("technical", 50), ("hedging", 30), ("adversatives", 10)]
)
def test_versioned_lexicons_are_valid(name, min_terms):
    path = LEXICONS_DIR / f"{name}_terms.csv"
    rows = metrics.load_lexicon(path)
    assert len(rows) >= min_terms
    with open(path, encoding="utf-8", newline="") as fh:
        header = next(csv.reader(fh))
    assert {"term", "category", "source", "n_minutes_full", "reviewed"} <= set(header)
    assert all(int(r["n_minutes_full"]) > 0 for r in rows)


def test_technical_lexicon_sources_split_in_two():
    rows = metrics.load_lexicon(LEXICONS_DIR / "technical_terms.csv")
    sources = {r["source"] for r in rows}
    assert sources == set(metrics.TECHNICAL_SOURCES.values())


def test_period_summary_signs_and_order():
    rows = [
        {"regime": "pre", "x": 1.0},
        {"regime": "pre", "x": 3.0},
        {"regime": "focal", "x": 5.0},
        {"regime": "post", "x": 4.0},
        {"regime": "post", "x": float("nan")},
        {"regime": "between", "x": 100.0},
    ]
    s = metrics.period_summary(rows, "x")
    assert (s["mean_pre"], s["mean_focal"], s["mean_post"]) == (2.0, 5.0, 4.0)
    assert s["sign_focal_minus_pre"] == "+" and s["sign_post_minus_focal"] == "-"
    assert s["order"] == "focal > post > pre"


def test_technical_sensitivity_flags_a_changed_order():
    def row(regime, full, manual, corpus):
        r = {"regime": regime}
        for v in metrics.VARIANTS:
            r[f"technical_density_{v.name}"] = full
            r[f"technical_manual_density_{v.name}"] = manual
            r[f"technical_corpus_density_{v.name}"] = corpus
        return r

    rows = [row("pre", 3, 1, 2), row("focal", 2, 2, 1), row("post", 1, 0, 1.5)]
    out = {(r["lexicon"], r["variant"]): r for r in metrics.technical_sensitivity(rows)}
    assert out[("full_lexicon", "core_clean")]["order"] == "pre > focal > post"
    assert out[("manual_only", "core_clean")]["same_as_full_lexicon"] is False
    assert out[("corpus_only", "core_clean")]["same_as_full_lexicon"] is False
    assert out[("full_lexicon", "core_clean")]["same_as_full_lexicon"] is True


def _sentences(i, n_words):
    words = " ".join(f"w{(k * 7 + i) % 40}" for k in range(n_words))  # repeats, like text
    return [
        {
            "minute_id": f"m{i}",
            "meeting_date": date(2020, 1 + i, 1),
            "paragraph_idx": 0,
            "sentence_idx": 0,
            "block": "core",
            "in_core": True,
            "boilerplate": False,
            "text": words,
            "tokens": f"pib {words}",
            "n_tokens": n_words + 1,
            "n_syllables": 2 * (n_words + 1),
            "n_numbers": 1,
            "n_subordinate": 1,
        }
    ]


def make_cfg(tmp_path):
    base = load_config()
    lex = {}
    for name in ("technical", "hedging", "adversatives"):
        path = tmp_path / f"{name}.csv"
        path.write_text("term,category,source\npib,a,ngrama_frecuente_nucleo\n", encoding="utf-8")
        lex[f"{name}_lexicon"] = str(path)
    return replace(
        base,
        raw={
            **base.raw,
            "paths": {**base.raw["paths"], "interim": "i", "processed": "p"},
            "features": {
                **base.raw["features"],
                **lex,
                "short_texts_doc": "nucleos_cortos.md",
                "segment_size": 100,
                # the v2 core reads the vote patterns (D39); the repo file, by absolute path
                "vote_count_patterns": str(base.root / base.raw["features"]["vote_count_patterns"]),
            },
            "analysis": {**base.raw["analysis"], "bootstrap_reps": 50},
        },
        root=tmp_path,
    )


def write_inputs(cfg, sizes, regimes):
    cfg.path("interim").mkdir(parents=True)
    n = len(sizes)
    meta = pd.DataFrame(
        {
            "minute_id": [f"m{i}" for i in range(n)],
            "meeting_date": [date(2020, 1 + i, 1) for i in range(n)],
            "duplicate_of": [None] * (n - 1) + ["m2"],
            "parse_error": [None] * n,
            "format_regime": ["short_2019"] * 2 + ["elements_2021"] * (n - 2),
            "regime": regimes,
        }
    )
    meta.to_parquet(cfg.path("interim") / "minutes_meta.parquet", index=False)
    rows = [r for i, k in enumerate(sizes) for r in _sentences(i, k)]
    pd.DataFrame(rows).to_parquet(cfg.path("interim") / "sentences.parquet", index=False)


def test_build_metrics_table_end_to_end(tmp_path):
    cfg = make_cfg(tmp_path)
    # tokens per minute: below 100, below 200, ok, duplicate of m2
    write_inputs(cfg, [50, 150, 300, 400], ["focal", "focal", "post", "post"])

    reported = []
    result = metrics.build_metrics_table(cfg, on_short_texts=reported.extend)

    df = pd.read_csv(result.table)
    assert df["minute_id"].tolist() == ["m0", "m1", "m2"]  # duplicate excluded
    assert df["mattr_short_core_clean"].tolist() == [True, False, False]
    assert df["mtld_short_core_clean"].tolist() == [True, True, False]
    assert df["mattr_core_clean"].isna().tolist() == [True, False, False]
    assert df["mtld_core_clean"].isna().tolist() == [True, True, False]
    assert df["technical_lexicon_sha256"].nunique() == 1
    assert len(df["technical_lexicon_sha256"].iloc[0]) == 64
    short = {(r["format_regime"], r["variant"]): r for r in reported}
    assert short[("short_2019", "core_clean")]["below_100"] == 1
    assert short[("short_2019", "core_clean")]["below_200"] == 2
    assert short[("short_2019", "core_clean")]["minute_ids_below_mtld"] == "m0 m1"
    corr = pd.read_csv(result.correlations)
    assert set(corr["metric"]) == set(metrics.CORRELATED)
    assert len(pd.read_csv(result.columns)) == len(df.columns)
    assert set(pd.read_csv(result.sensitivity)["lexicon"]) == {
        "full_lexicon",
        "manual_only",
        "corpus_only",
    }
    text = result.report.read_text(encoding="utf-8")
    assert "Textos cortos" in text and "congelar" in text
    doc = (tmp_path / "nucleos_cortos.md").read_text(encoding="utf-8")
    assert "Por régimen de formato" in doc and "Por régimen de tratamiento" in doc
    assert "| 2020-01-01 | m0 | short_2019 | focal | 51 | 51 |" in doc
