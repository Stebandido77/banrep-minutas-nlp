import math

import pandas as pd

from banrep_minutas.terms import count_terms, log_odds_dirichlet, term_counts_table


def test_count_terms_splits_on_whitespace():
    assert count_terms(["la tasa sube", "la tasa"]) == {"la": 2, "tasa": 2, "sube": 1}


def test_term_counts_table_uses_core_without_boilerplate():
    sentences = pd.DataFrame(
        {
            "minute_id": ["m1", "m1", "m1", "m2"],
            "in_core": [True, True, False, True],
            "boilerplate": [False, True, False, False],
            "tokens": ["tasa sube", "frase fija", "contexto", "tasa baja tasa"],
        }
    )
    out = term_counts_table(sentences)
    got = {(r.minute_id, r.term): r.count for r in out.itertuples()}
    assert got == {("m1", "tasa"): 1, ("m1", "sube"): 1, ("m2", "tasa"): 2, ("m2", "baja"): 1}


def test_log_odds_sign_and_symmetry():
    a = {"inflación": 30, "tasa": 10, "de": 100}
    b = {"inflación": 10, "tasa": 30, "de": 100}  # same total as a
    bg = {k: a[k] + b[k] for k in a}
    ab = log_odds_dirichlet(a, b, bg).set_index("term")
    ba = log_odds_dirichlet(b, a, bg).set_index("term")
    assert ab.loc["inflación", "z"] > 0
    assert math.isclose(ab.loc["inflación", "z"], -ba.loc["inflación", "z"])
    # a word with the same share in both groups sits at zero
    assert abs(ab.loc["de", "z"]) < 1e-9


def test_prior_shrinks_rare_words():
    # same 3:1 ratio, but one word is rare: its z must be smaller
    a = {"rara": 3, "común": 300, "x": 1000}
    b = {"rara": 1, "común": 100, "x": 1000}
    bg = {k: a[k] + b[k] for k in a}
    res = log_odds_dirichlet(a, b, bg).set_index("term")
    assert 0 < res.loc["rara", "z"] < res.loc["común", "z"]


def test_words_outside_background_are_dropped():
    res = log_odds_dirichlet({"a": 1, "b": 2}, {"a": 2}, {"a": 3})
    assert res["term"].tolist() == ["a"]
