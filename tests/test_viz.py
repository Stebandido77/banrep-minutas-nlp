"""Publication figures on synthetic data: no files, no network."""

import numpy as np
import pandas as pd
import pytest
from matplotlib.figure import Figure

from banrep_minutas.config import load_config
from banrep_minutas.viz import descriptive as fd
from banrep_minutas.viz import style as st
from banrep_minutas.viz.data import lexical_series
from banrep_minutas.viz.export import FIGURES, figure_status

FORMATS = ["long_2012", "standard_2014", "short_2019", "mixed_2020", "elements_2021"]
WORDS = ["inflación", "tasa", "liquidez", "pandemia", "incremento", "reducción", "crecimiento"]


@pytest.fixture(scope="module")
def cfg():
    return load_config()


@pytest.fixture(scope="module")
def minutes():
    rng = np.random.default_rng(0)
    dates = pd.date_range("2012-05-28", "2026-09-30", periods=60)
    regime = np.where(dates < "2018-07-26", "pre", np.where(dates < "2021-08-27", "focal", "post"))
    fmt = np.select(
        [
            dates < "2014-05-30",
            dates < "2019-06-21",
            dates < "2020-08-31",
            dates < "2021-04-30",
        ],
        FORMATS[:4],
        FORMATS[4],
    )
    n = len(dates)
    df = pd.DataFrame(
        {
            "minute_id": [f"m{i:02d}" for i in range(n)],
            "meeting_date": dates,
            "regime": regime,
            "transition": False,
            "format_regime": fmt,
            "n_tokens_full_all": rng.integers(400, 4000, n),
            "n_tokens_core_clean": rng.integers(150, 1500, n),
            "mattr_core_clean": rng.uniform(0.6, 0.7, n),
            "mtld_core_clean": rng.uniform(40, 80, n),
            "mean_sentence_length_core_clean": rng.uniform(20, 40, n),
            "fernandez_huerta_core_clean": rng.uniform(30, 60, n),
        }
    )
    df.loc[3, ["mattr_core_clean", "mtld_core_clean"]] = np.nan  # a short core
    return df


@pytest.fixture(scope="module")
def segments(minutes):
    rows = [
        (m, d, s, 0.6 + 0.01 * s)
        for m, d in zip(minutes["minute_id"], minutes["meeting_date"], strict=True)
        for s in range(3)
    ]
    return pd.DataFrame(rows, columns=["minute_id", "meeting_date", "segment_idx", "ttr"])


@pytest.fixture(scope="module")
def terms(minutes):
    rng = np.random.default_rng(1)
    rows = []
    for r in minutes.itertuples():
        for w in [*WORDS, "de", "la", "iv"]:
            rows.append((r.minute_id, r.meeting_date, r.regime, False, w, int(rng.integers(1, 30))))
    df = pd.DataFrame(
        rows, columns=["minute_id", "meeting_date", "regime", "transition", "term", "count"]
    )
    df["is_stopword"] = df["term"].isin({"de", "la"})
    return df


@pytest.mark.parametrize("layout_name", ["wide", "portrait"])
def test_every_ready_figure_draws_in_both_formats(cfg, minutes, segments, terms, layout_name):
    lay = st.layout(cfg, layout_name)
    lex = lexical_series(minutes, segments)
    figs = [
        fd.plot_length_history(minutes, cfg, lay),
        fd.plot_lexical_diversity(lex, cfg, lay),
        fd.plot_readability(minutes, cfg, lay),
        fd.plot_distinctive_words(terms, cfg, lay),
        fd.plot_term_heatmap(terms, cfg, lay),
    ]
    for fig in figs:
        assert isinstance(fig, Figure)
        w, h = fig.get_size_inches()
        assert (h > w) == lay.portrait
        texts = " ".join(t.get_text() for t in fig.texts)
        assert "Fuente: Banco de la República" in texts
        assert "no representa a mi empleador" in texts
        assert "sin boilerplate" in texts


def test_export_formats_are_16x9_and_4x5(cfg):
    lays = st.layouts(cfg)
    wide, portrait = lays["wide"], lays["portrait"]
    assert wide.width / wide.height == pytest.approx(16 / 9)
    assert portrait.width / portrait.height == pytest.approx(4 / 5)
    assert min(wide.width * wide.dpi, portrait.width * portrait.dpi) >= 1920


def test_alt_texts_describe_the_data(cfg, minutes, segments, terms):
    lex = lexical_series(minutes, segments)
    alts = [
        fd.alt_length_history(minutes, cfg),
        fd.alt_lexical_diversity(lex, minutes, cfg),
        fd.alt_readability(minutes, cfg),
        fd.alt_distinctive_words(terms, cfg),
        fd.alt_term_heatmap(terms, cfg),
    ]
    for alt in alts:
        assert len(alt) > 150
        assert "efecto" not in alt.lower()
    assert "60 minutas" in alts[0]


def test_display_filter_hides_stopwords_and_roman_numerals(cfg, terms):
    res = fd.distinctive_words(terms, cfg, "pre", "focal")
    assert {"de", "la", "iv"} <= set(res["term"])  # the model keeps every word
    up, down = fd._top_words(res, cfg, 10)
    shown = set(up["term"]) | set(down["term"])
    assert not shown & {"de", "la", "iv"}


def test_heatmap_rates_are_relative_to_all_tokens(cfg, terms):
    rates = fd.term_year_rates(terms, cfg, 5)
    assert len(rates) == 5
    assert not set(rates.index) & {"de", "la", "iv"}
    assert (rates.to_numpy() >= 0).all() and (rates.to_numpy() < 1000).all()


def test_lexicon_figure_waits_for_frozen_lexicons(cfg, minutes):
    with pytest.raises(NotImplementedError):
        fd.plot_lexicon_densities(minutes, cfg, st.layout(cfg))


def test_catalogue_order_and_status():
    # The expected figures come from the registry, not from a fixed count.
    numbers = [s.number for s in FIGURES]
    assert numbers == list(range(1, len(FIGURES) + 1))  # consecutive, no gaps or repeats
    assert len({s.stem for s in FIGURES}) == len(FIGURES)
    for s in FIGURES:
        assert s.ready or s.status.startswith("pending: "), s.stem
        assert (s.plot is not None and s.alt is not None) == s.ready, s.stem
    status = figure_status()
    assert status["figura"].tolist() == numbers
    ready = set(status.loc[status["estado"] == "ready", "figura"])
    assert ready == {s.number for s in FIGURES if s.ready}
    assert {1, 2, 3, 5, 6} <= ready  # the first published batch stays ready


def test_titles_are_descriptive(cfg, minutes):
    fig = fd.plot_length_history(minutes, cfg, st.layout(cfg))
    texts = " ".join(t.get_text() for t in fig.texts).lower()
    for word in ("efecto", "causa", "provocó"):
        assert word not in texts


def test_spanish_number_format():
    assert st.fmt_number(1234.5, 1) == "1.234,5"
    assert st.fmt_number(0.65, 2) == "0,65"
