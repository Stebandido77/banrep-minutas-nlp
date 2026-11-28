import pandas as pd
import pytest

from banrep_minutas import nlp_tables
from banrep_minutas.viz import language as fl


def tables():
    umap = pd.DataFrame(
        {"minute_id": ["a", "a", "b", "c"], "paragraph_idx": [0, 1, 0, 0],
         "x": [0.0, 1, 2, 3], "y": [0.0, 1, 2, 3], "topic": [0, 1, 0, 0],
         "meeting_date": pd.to_datetime(["2017-01-01", "2017-01-01", "2019-01-01", "2023-01-01"]),
         "regime": ["pre", "pre", "focal", "post"], "transition": [False] * 4}
    )  # fmt: skip
    topics = pd.DataFrame({"topic": [0, 1], "n_paragraphs": [3, 1],
                           "top_words": ["tasa inflación precios", "crédito cartera"]})  # fmt: skip
    pos = pd.DataFrame(
        {"minute_id": ["a", "b", "c", "d"], "share_noun": [20.0, 30, 40, 99],
         "share_verb": [10.0, 10, 10, 99], "regime": ["pre", "focal", "post", "post"],
         "transition": [False, False, False, True]}
    )  # fmt: skip
    return fl.NlpTables(umap, topics, pos)


def test_topic_year_shares_sum_to_100_by_year():
    s = fl.topic_year_shares(tables())
    assert s.sum(axis=0).tolist() == pytest.approx([100.0, 100.0, 100.0])
    assert s.loc[1, 2017] == 50


def test_pos_means_skip_transitions():
    m = fl.pos_means(tables())
    assert m.loc["noun"].tolist() == [20.0, 30.0, 40.0]
    assert list(m.columns) == ["pre", "focal", "post"]


def test_core_paragraphs_keep_order_and_drop_short_ones():
    s = pd.DataFrame(
        {"minute_id": ["m"] * 3, "paragraph_idx": [0, 0, 1], "sentence_idx": [1, 0, 2],
         "in_core": [True] * 3, "boilerplate": [False] * 3,
         "text": ["B.", "A.", "C."], "tokens": ["b b", "a a", "c"], "n_tokens": [10, 10, 2]}
    )  # fmt: skip
    p = nlp_tables.core_paragraphs(s)
    assert len(p) == 1 and p.loc[0, "sentences"] == ["A.", "B."] and p.loc[0, "n_tokens"] == 20
