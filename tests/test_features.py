import math

import pytest

from banrep_minutas import features as f


def test_ttr_basic():
    assert f.ttr(["a", "b", "a", "b"]) == 0.5
    assert math.isnan(f.ttr([]))


def test_herdan_c():
    tokens = ["a", "b", "c", "d"]
    assert f.herdan_c(tokens) == pytest.approx(1.0)
    assert math.isnan(f.herdan_c(["a"]))


def test_yule_k_all_unique_is_zero():
    assert f.yule_k(["a", "b", "c", "d"]) == 0.0


def test_yule_k_more_repetition_is_higher():
    varied = ["a", "b", "c", "d", "e", "f"]
    repetitive = ["a", "a", "a", "b", "b", "b"]
    assert f.yule_k(repetitive) > f.yule_k(varied)


def test_hapax_ratio():
    assert f.hapax_ratio(["a", "b", "b", "c"]) == pytest.approx(2 / 3)


def test_mattr_short_text_is_nan():
    assert math.isnan(f.mattr(["a"] * 10, window=100))


def test_mattr_window_equals_length_matches_ttr():
    tokens = ["a", "b", "a", "c", "d", "a"]
    assert f.mattr(tokens, window=len(tokens)) == pytest.approx(f.ttr(tokens))


def test_mattr_matches_naive_implementation():
    tokens = (
        "el banco central decide mantener la tasa de interés porque la inflación "
        "sigue por encima de la meta y la economía crece por debajo de su potencial"
    ).split()
    w = 5
    windows = [tokens[i : i + w] for i in range(len(tokens) - w + 1)]
    naive = sum(len(set(win)) / w for win in windows) / len(windows)
    assert f.mattr(tokens, window=w) == pytest.approx(naive)


def test_mattr_invalid_window():
    with pytest.raises(ValueError):
        f.mattr(["a"], window=0)


def test_mtld_more_diverse_text_scores_higher():
    repetitive = ["la", "tasa", "la", "tasa"] * 60
    varied = [f"palabra{i % 100}" for i in range(300)]
    assert f.mtld(varied) > f.mtld(repetitive)


def test_mtld_all_unique_tokens_is_undefined():
    # TTR never drops to the threshold, so no factor completes.
    assert math.isnan(f.mtld([f"palabra{i}" for i in range(240)]))


def test_mtld_empty_is_nan():
    assert math.isnan(f.mtld([]))


def test_fernandez_huerta_formula():
    assert f.fernandez_huerta(150, 100, 5) == pytest.approx(206.84 - 60 * 1.5 - 1.02 * 20)
    assert math.isnan(f.fernandez_huerta(0, 0, 0))


def test_mean_sentence_length_ignores_empty_sentences():
    assert f.mean_sentence_length([10, 0, 20]) == 15
    assert math.isnan(f.mean_sentence_length([0, 0]))


def test_per_100_tokens():
    assert f.per_100_tokens(3, 150) == 2
    assert math.isnan(f.per_100_tokens(3, 0))


def test_fold_removes_accents_and_case():
    assert f.fold("Inflación") == "inflacion"
    assert f.fold("PIB") == "pib"


def test_lexicon_matches_longest_term_wins_and_tokens_are_consumed():
    lexicon = f.compile_lexicon(
        ["tasa de interés", "tasa de interés de política", "política", "PIB"]
    )
    tokens = "la tasa de interes de política y el pib y la política fiscal".split()
    assert f.lexicon_matches(tokens, lexicon) == [
        ("tasa", "de", "interes", "de", "politica"),
        ("pib",),
        ("politica",),
    ]


def test_lexicon_matches_empty_lexicon_or_text():
    assert f.lexicon_matches(["a", "b"], frozenset()) == []
    assert f.lexicon_matches([], f.compile_lexicon(["a"])) == []


def test_segments_are_disjoint_and_drop_the_rest():
    tokens = list("abcdefghij")
    assert f.segments(tokens, 4) == [list("abcd"), list("efgh")]
    assert f.segments(tokens, 11) == []
    with pytest.raises(ValueError):
        f.segments(tokens, 0)


def test_per_sentence():
    assert f.per_sentence(3, 2) == 1.5
    assert math.isnan(f.per_sentence(3, 0))


def test_sentence_bigrams_do_not_cross_sentences():
    assert f.sentence_bigrams([["a", "b"], ["c", "d", "e"]]) == {
        ("a", "b"),
        ("c", "d"),
        ("d", "e"),
    }


def test_bigram_novelty():
    current = {("a", "b"), ("b", "c"), ("c", "d"), ("d", "e")}
    previous = [{("a", "b")}, {("b", "c"), ("x", "y")}]
    assert f.bigram_novelty(current, previous) == 0.5
    assert f.bigram_novelty(current, []) == 1.0
    assert math.isnan(f.bigram_novelty(set(), previous))


def test_tfidf_similarity_with_previous():
    sims = f.tfidf_similarity_with_previous(["a b c", "a b c", "x y z", ""])
    assert math.isnan(sims[0])
    assert sims[1] == pytest.approx(1.0)
    assert sims[2] == pytest.approx(0.0)
    assert math.isnan(sims[3])
    assert f.tfidf_similarity_with_previous([]) == []
