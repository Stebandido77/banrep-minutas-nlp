import math

import pandas as pd

from banrep_minutas.textstats import (
    Expression,
    core_sentences,
    count_phrase,
    fixed_n_table,
    growth_curve,
    hapax_share,
    mtld_word_removal,
    ngrams,
    pooled_streams,
    position_counts,
    top_share,
)


def test_core_sentences_keep_order_and_drop_boilerplate():
    s = pd.DataFrame(
        {
            "minute_id": ["m", "m", "m", "m"],
            "paragraph_idx": [1, 0, 0, 2],
            "sentence_idx": [0, 1, 0, 0],
            "in_core": [True, True, True, False],
            "boilerplate": [False, False, True, False],
            "tokens": ["c d", "b", "fija", "fuera"],
        }
    )
    assert core_sentences(s) == {"m": [["b"], ["c", "d"]]}


def test_top_share_and_hapax():
    toks = ["de", "de", "de", "la", "la", "tasa"]
    assert top_share(toks, 1) == 0.5
    assert top_share(toks, 10) == 1.0
    assert hapax_share(toks) == 1 / 3
    assert math.isnan(top_share([], 5))


def test_growth_curve_counts_types_at_checkpoints():
    out = growth_curve(["a", "b", "a", "c"], [1, 3, 4, 9])
    assert out[:3] == [1.0, 2.0, 3.0]
    assert math.isnan(out[3])


def test_pooled_streams_are_seeded_and_keep_every_token():
    minutes = [["a", "b"], ["c"], ["d", "e", "f"]]
    one = pooled_streams(minutes, 5, seed=1)
    two = pooled_streams(minutes, 5, seed=1)
    assert one == two
    assert all(sorted(s) == list("abcdef") for s in one)


def test_fixed_n_cuts_every_period_at_the_same_size():
    periods = {"x": [["a", "b", "c", "d"]], "y": [["a", "a", "a", "a", "b"]]}
    t = fixed_n_table(periods, 4, n_perm=3, seed=0).set_index(["period", "metric"])
    assert t.loc[("x", "types"), "mean"] == 4
    assert t.loc[("y", "types"), "mean"] == 1


def test_removal_of_a_word_repeated_only_in_b_closes_the_gap():
    varied = [f"w{i % 90}" for i in range(250)]
    repetitive = [t for i in range(125) for t in (f"v{i % 40}", "de")]
    res = mtld_word_removal([varied], [repetitive], ["de"], min_tokens=50, threshold=0.72)
    row = res.set_index("term").loc["de"]
    assert row["mtld_a"] > row["mtld_b"]
    assert row["contribution"] > 0
    assert res["term"].tolist() == ["de", "*"]


def test_ngrams_stay_inside_sentences():
    counts = ngrams([["tasa", "de", "interés"], ["de", "política"]], 2)
    assert counts == {"tasa de": 1, "de interés": 1, "de política": 1}
    assert ngrams([["a", "b"]], 3) == {}


def test_phrase_counts_match_whole_tokens_and_fold_accents():
    assert count_phrase("un miembro votó y un miembros", "un miembro") == 1
    lex = [
        Expression("unánime", "unanimidad", "no", ""),
        Expression("un miembro", "uno", "no", ""),
    ]
    out = position_counts({"m": [["decisión", "unanime"], ["un", "miembro", "un"]]}, lex)
    got = {(r.expression, r.category): r.count for r in out.itertuples()}
    assert got == {("unánime", "unanimidad"): 1, ("un miembro", "uno"): 1}
