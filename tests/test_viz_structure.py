"""Figures 14-25 on synthetic data: no files, no network."""

from collections import Counter

import numpy as np
import pandas as pd
import pytest
from matplotlib.figure import Figure

from banrep_minutas import textstats as ts
from banrep_minutas.config import load_config
from banrep_minutas.viz import structure as fs
from banrep_minutas.viz import style as st
from banrep_minutas.viz.data import TextTables
from banrep_minutas.viz.export import FIGURES, figure_status

FORMATS = ["long_2012", "standard_2014", "short_2019", "mixed_2020", "elements_2021"]
VOCAB = (
    "de la que el en tasa inflación política monetaria liquidez pandemia crecimiento "
    "incertidumbre riesgos expectativas demanda choques petróleo fiscal empleo junta "
    "directores votaron decidió mantener reducir incrementar"
).split()


@pytest.fixture(scope="module")
def cfg():
    return load_config()


@pytest.fixture(scope="module")
def corpus():
    """Synthetic minutes with sentences, so every derived table can be built."""
    rng = np.random.default_rng(3)
    dates = pd.date_range("2012-05-28", "2026-09-30", periods=60)
    regime = np.where(dates < "2018-07-26", "pre", np.where(dates < "2021-08-27", "focal", "post"))
    fmt = np.select(
        [dates < "2014-05-30", dates < "2019-06-21", dates < "2020-08-31", dates < "2021-04-30"],
        FORMATS[:4],
        FORMATS[4],
    )
    ids = [f"m{i:02d}" for i in range(len(dates))]
    sentences = {}
    for m in ids:
        n = int(rng.integers(12, 30))
        sents = [list(rng.choice(VOCAB, size=int(rng.integers(8, 25)))) for _ in range(n)]
        sents.append(["por", "unanimidad", "decidió", "y", "un", "miembro", "votó"])
        sentences[m] = sents
    streams = {m: ts.flatten(s) for m, s in sentences.items()}
    minutes = pd.DataFrame(
        {
            "minute_id": ids,
            "meeting_date": dates,
            "regime": regime,
            "transition": False,
            "format_regime": fmt,
            "n_tokens_core_clean": [len(streams[m]) for m in ids],
            "bigram_novelty_core_clean": rng.uniform(0.3, 0.7, len(ids)),
            "tfidf_similarity_prev_core_clean": rng.uniform(0.2, 0.5, len(ids)),
        }
    )
    return minutes, sentences, streams


@pytest.fixture(scope="module")
def terms(corpus):
    minutes, _sentences, streams = corpus
    rows = []
    for r in minutes.itertuples():
        for w, c in Counter(streams[r.minute_id]).items():
            rows.append((r.minute_id, r.meeting_date, r.regime, False, r.format_regime, w, c))
    df = pd.DataFrame(
        rows,
        columns=["minute_id", "meeting_date", "regime", "transition", "format_regime", "term",
                 "count"],
    )  # fmt: skip
    df["is_stopword"] = df["term"].isin({"de", "la", "que", "el", "en", "y", "por", "un"})
    df["is_pandemic"] = df["term"] == "pandemia"
    return df


@pytest.fixture(scope="module")
def tables(cfg, corpus):
    minutes, sentences, streams = corpus
    meta = minutes[
        ["minute_id", "meeting_date", "regime", "transition", "format_regime",
         "n_tokens_core_clean"]
    ]  # fmt: skip
    by_minute = pd.DataFrame(
        [
            {
                "minute_id": m,
                "n_types": len(set(streams[m])),
                **{f"top{k}_share": ts.top_share(streams[m], k) for k in (10, 20, 50)},
                "hapax_share": ts.hapax_share(streams[m]),
            }
            for m in minutes["minute_id"]
        ]
    ).merge(meta, on="minute_id")
    periods = {
        p: [streams[m] for m in minutes.loc[minutes["regime"] == p, "minute_id"]]
        for p in ("pre", "focal", "post")
    }
    removal = ts.mtld_word_removal(periods["focal"], periods["post"], ["de", "la"], 100, 0.72)
    removal.insert(0, "period_b", "post")
    removal.insert(0, "period_a", "focal")
    sent = pd.DataFrame(
        [(m, i, len(s)) for m, ss in sentences.items() for i, s in enumerate(ss)],
        columns=["minute_id", "sentence_idx", "n_tokens"],
    ).merge(meta, on="minute_id")
    ng_rows = []
    for p, ms in minutes.groupby("regime"):
        for n in (2, 3):
            c = Counter()
            for m in ms["minute_id"]:
                c.update(ts.ngrams(sentences[m], n))
            ng_rows += [(p, n, g, k) for g, k in c.items()]
    lexicon = [
        ts.Expression("por unanimidad", "unanimidad", "no", ""),
        ts.Expression("un miembro", "uno", "no", ""),
        ts.Expression("votó", "voto", "no", ""),
    ]
    positions = ts.position_counts(sentences, lexicon).merge(meta, on="minute_id")
    return TextTables(
        by_minute=by_minute,
        growth=ts.growth_table(periods, 100, 5, 0),
        fixed_n=ts.fixed_n_table(periods, 500, 5, 0),
        removal=removal,
        sentences=sent,
        ngrams=pd.DataFrame(ng_rows, columns=["period", "n", "ngram", "count"]),
        positions=positions,
        pandemic_words=frozenset({"pandemia"}),
    )


def _figures(cfg, corpus, terms, tables, lay):
    minutes = corpus[0]
    stop = frozenset({"de", "la", "que", "el", "en", "y", "por", "un"})
    return [
        fs.plot_concentration(tables, cfg, lay),
        fs.plot_vocabulary_growth(tables, cfg, lay),
        fs.plot_rank_frequency(terms, cfg, lay),
        fs.plot_mtld_word_removal(tables, cfg, lay),
        fs.plot_similarity_matrix(terms, cfg, lay),
        fs.plot_sentence_lengths(tables, cfg, lay),
        fs.plot_novelty(minutes, cfg, lay),
        fs.plot_distinctive_phrases(tables, stop, cfg, lay),
        fs.plot_vocabulary_turnover(terms, cfg, lay),
        fs.plot_word_trajectories(terms, cfg, lay),
        fs.plot_positions(tables, cfg, lay),
        fs.plot_base_counts(minutes, cfg, lay),
    ]


@pytest.mark.parametrize("layout_name", ["wide", "portrait"])
def test_figures_14_to_25_draw_in_both_formats(cfg, corpus, terms, tables, layout_name):
    lay = st.layout(cfg, layout_name)
    for fig in _figures(cfg, corpus, terms, tables, lay):
        assert isinstance(fig, Figure)
        w, h = fig.get_size_inches()
        assert (h > w) == lay.portrait
        texts = " ".join(t.get_text() for t in fig.texts).lower()
        assert "fuente: banco de la república" in texts
        assert "no representa a mi empleador" in texts
        assert "sin boilerplate" in texts
        # D40: the period is named after Soto; the language stays descriptive
        for word in ("efecto", "causa", "provocó", "gracias a", "debido a soto"):
            assert word not in texts


def test_alt_texts_14_to_25(cfg, corpus, terms, tables):
    minutes = corpus[0]
    stop = frozenset({"de", "la"})
    alts = [
        fs.alt_concentration(tables, cfg),
        fs.alt_vocabulary_growth(tables, cfg),
        fs.alt_rank_frequency(terms, cfg),
        fs.alt_mtld_word_removal(tables, cfg),
        fs.alt_similarity_matrix(terms, cfg),
        fs.alt_sentence_lengths(tables, cfg),
        fs.alt_novelty(minutes, cfg),
        fs.alt_distinctive_phrases(tables, stop, cfg),
        fs.alt_vocabulary_turnover(terms, cfg),
        fs.alt_word_trajectories(terms, cfg),
        fs.alt_positions(tables, cfg),
        fs.alt_base_counts(minutes, cfg),
    ]
    for alt in alts:
        assert len(alt) > 150
        for word in ("efecto", "causa", "provocó", "gracias a"):
            assert word not in alt.lower()


def test_similarity_matrix_is_symmetric_with_unit_diagonal(terms):
    meta, sim = fs.similarity_matrix(terms)
    assert sim.shape == (len(meta), len(meta))
    assert np.allclose(sim, sim.T)
    assert np.allclose(np.diag(sim), 1.0)
    assert meta["meeting_date"].is_monotonic_increasing


def test_turnover_sides_are_disjoint(cfg, terms):
    lost, gained, n_w, n_a = fs.vocabulary_turnover(terms, cfg)
    assert not set(lost["term"]) & set(gained["term"])
    assert n_w >= 1 and n_a >= 1


def test_phrase_filter_hides_function_word_edges(tables, cfg):
    res = fs.distinctive_phrases(tables, frozenset({"de", "la"}), cfg, "pre", "focal")
    hidden = res.loc[res["is_stopword"], "term"]
    edge = {"de", "la"}
    assert all(
        t.split()[0] in edge or t.split()[-1] in edge or min(map(len, t.split())) < 2
        for t in hidden
    )
    assert res.loc[res["term"].str.contains("pandemia"), "is_pandemic"].all()


def test_catalogue_language_figures_need_their_tables():
    status = figure_status().set_index("figura")
    ready = set(status.index[status["estado"] == "ready"])
    assert set(range(14, 26)) <= ready
    for n in (26, 27, 28):  # ready since D37; they read the nlp-tables output
        assert n in ready and "nlp" in next(s for s in FIGURES if s.number == n).needs
    assert [s.number for s in FIGURES] == list(range(1, len(FIGURES) + 1))
