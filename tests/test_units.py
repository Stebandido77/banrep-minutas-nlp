import math
from dataclasses import replace

import pandas as pd
import pytest
from test_metrics import SETTINGS, make_cfg, sentence, write_inputs

from banrep_minutas import features as f
from banrep_minutas import metrics, units


def test_segment_rows_drop_the_incomplete_rest():
    settings = replace(SETTINGS, segment_size=4, segment_mattr_window=2)
    sents = [
        sentence("a b c d e f g h i j", n_sub=0),  # 10 tokens -> 2 segments of 4
        sentence("x y z", boilerplate=True),  # only in core_all: 13 tokens -> 3 segments
    ]
    rows = units.segment_rows({"minute_id": "m", "regime": "pre"}, sents, settings)
    by_variant = {}
    for r in rows:
        by_variant.setdefault(r["variant"], []).append(r)
    assert [r["segment_idx"] for r in by_variant["core_clean"]] == [0, 1]
    assert [r["segment_idx"] for r in by_variant["core_all"]] == [0, 1, 2]
    assert all(r["n_tokens"] == 4 and r["ttr"] == 1.0 for r in rows)
    assert by_variant["core_clean"][0]["mattr"] == pytest.approx(1.0)


def test_paragraph_rows_have_no_lexical_diversity():
    sents = [
        {**sentence("carlos garcia", block="attendance", in_core=False), "paragraph_idx": 0},
        {**sentence("el pib sube", n_numbers=1), "paragraph_idx": 1},
        {**sentence("la junta decidio mantener", boilerplate=True), "paragraph_idx": 1},
    ]
    rows = units.paragraph_rows({"minute_id": "m"}, sents, f.compile_lexicon(["pib"]), SETTINGS)
    assert len(rows) == 1  # attendance excluded
    r = rows[0]
    assert r["paragraph_idx"] == 1 and r["n_boilerplate_sentences"] == 1
    assert r["n_tokens_all"] == 7 and r["n_tokens_clean"] == 3
    assert r["mean_sentence_length_all"] == 3.5 and r["mean_sentence_length_clean"] == 3
    assert r["technical_density_clean"] == pytest.approx(100 / 3)
    assert r["numeric_density_all"] == pytest.approx(100 / 7)
    assert not any(k.startswith(("mattr", "mtld", "ttr")) for k in r)


def test_cluster_contrast_resamples_minutes():
    units_ = (
        [{"minute_id": "p1", "regime": "pre", "v": x} for x in (1.0, 1.0)]
        + [{"minute_id": "p2", "regime": "pre", "v": 3.0}]
        + [{"minute_id": "f1", "regime": "focal", "v": x} for x in (4.0, 6.0)]
        + [{"minute_id": "f2", "regime": "focal", "v": float("nan")}]
    )
    c = units.cluster_contrast(units_, "v", "pre", "focal", reps=200, seed=1)
    assert c["diff"] == pytest.approx(5.0 - 5 / 3)
    assert c["n_a"] == 2 and c["n_b"] == 1  # f2 has no valid value
    assert c["units_a"] == 3 and c["units_b"] == 2
    assert c["ci_low"] <= c["diff"] <= c["ci_high"]
    again = units.cluster_contrast(units_, "v", "pre", "focal", reps=200, seed=1)
    assert again == c
    empty = units.cluster_contrast(units_, "v", "pre", "post", reps=10, seed=1)
    assert math.isnan(empty["diff"])


def test_build_unit_tables_end_to_end(tmp_path):
    cfg = make_cfg(tmp_path)
    write_inputs(cfg, [250, 230, 320, 410, 100], ["pre", "pre", "focal", "focal", "focal"])
    result = metrics.build_metrics_table(cfg)
    u = units.build_unit_tables(cfg, result.rows)

    seg = pd.read_csv(u.segments)
    clean = seg[seg["variant"] == "core_clean"]
    # 251, 231, 321 and 411 tokens -> 2, 2, 3 and 4 full segments; m4 is a duplicate
    assert clean.groupby("minute_id").size().to_dict() == {"m0": 2, "m1": 2, "m2": 3, "m3": 4}
    assert (seg["n_tokens"] == 100).all()
    par = pd.read_csv(u.paragraphs)
    assert len(par) == 4
    con = pd.read_csv(u.contrasts)
    overall = con[(con["format_regime"] == "all") & (con["contrast"] == "focal - pre")]
    measures = {"minute mtld", "minute mattr", "segment ttr", "segment mattr"}
    assert set(overall["measure"]) == measures
