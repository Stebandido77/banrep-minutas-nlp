from dataclasses import replace
from datetime import date

import pandas as pd
import pytest

from banrep_minutas import preprocess
from banrep_minutas.config import load_config
from banrep_minutas.preprocess import (
    boilerplate_key,
    boilerplate_keys,
    count_numbers,
    count_syllables_es,
    merge_false_splits,
    remove_boilerplate,
    split_sentences,
    tokenize,
)


def test_tokenize_keeps_accents_and_drops_numbers():
    assert tokenize("La inflación subió 5,2% en el año.") == [
        "la",
        "inflación",
        "subió",
        "en",
        "el",
        "año",
    ]


def test_tokenize_lowercase_flag():
    assert tokenize("Banco Central", lowercase=False) == ["Banco", "Central"]


def test_count_numbers():
    assert count_numbers("La tasa pasó de 4,25% a 5,00% con 1.500 puntos") == 3


# --------------------------------------------------------------------------
# Sentences
# --------------------------------------------------------------------------


def test_split_sentences_regex_fallback():
    text = "La Junta decidió mantener la tasa. Algunos miembros votaron por un recorte."
    assert split_sentences(text) == [
        "La Junta decidió mantener la tasa.",
        "Algunos miembros votaron por un recorte.",
    ]
    assert split_sentences("Un recorte de 25 puntos básicos (pb.) En su discusión hubo.") == [
        "Un recorte de 25 puntos básicos (pb.)",
        "En su discusión hubo.",
    ]


@pytest.mark.parametrize(
    ("pieces", "expected"),
    [
        # spaCy splits after abbreviations; these are not sentence ends.
        (
            ["Dos votaron por 25 pbs.", "y uno por mantenerla."],
            ["Dos votaron por 25 pbs. y uno por mantenerla."],
        ),
        (["Subió 0,5 p.p.", "frente al mes anterior."], ["Subió 0,5 p.p. frente al mes anterior."]),
        (["Creció 2,7% (vs.", "2,5% esperado)."], ["Creció 2,7% (vs. 2,5% esperado)."]),
        (["En 100 puntos (p.b.", ") la tasa subió."], ["En 100 puntos (p.b.) la tasa subió."]),
        # A closing bracket goes back; the rest starts with uppercase: two sentences.
        (
            ["Un recorte de 25 (pb.", ") En su discusión hubo."],
            ["Un recorte de 25 (pb.)", "En su discusión hubo."],
        ),
        # Real sentence ends stay.
        (
            ["Votaron 25 pbs.", "La decisión fue por mayoría."],
            ["Votaron 25 pbs.", "La decisión fue por mayoría."],
        ),
        # List markers are glued to their item.
        (
            ["Por estas razones:", "(i)", "es muy probable.", "(ii)", "La demanda cae."],
            ["Por estas razones: (i) es muy probable.", "(ii) La demanda cae."],
        ),
        (["Elementos:", "2.", "La inflación bajó."], ["Elementos:", "2. La inflación bajó."]),
        (["Elementos:", "ii.", "La tasa subió."], ["Elementos:", "ii. La tasa subió."]),
    ],
)
def test_merge_false_splits(pieces, expected):
    assert merge_false_splits(pieces) == expected


def test_split_sentences_with_spacy_handles_abbreviations():
    pytest.importorskip("spacy")
    try:
        nlp = preprocess.load_spacy("es_core_news_md")
    except OSError:
        pytest.skip("spaCy model es_core_news_md not installed")
    text = (
        "La Junta decidió incrementar en 100 puntos básicos (p.b.) la tasa de interés. "
        "Dos directores votaron por una reducción de 25 pbs. y uno por mantenerla. "
        "La inflación subió 0,5 p.p. frente al mes anterior, según el DANE."
    )
    assert split_sentences(text, nlp) == [
        "La Junta decidió incrementar en 100 puntos básicos (p.b.) la tasa de interés.",
        "Dos directores votaron por una reducción de 25 pbs. y uno por mantenerla.",
        "La inflación subió 0,5 p.p. frente al mes anterior, según el DANE.",
    ]


# --------------------------------------------------------------------------
# Syllables
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("word", "n"),
    [
        ("banco", 2),
        ("tasa", 2),
        ("junta", 2),
        ("inflación", 3),
        ("política", 4),
        ("monetaria", 4),
        ("república", 4),
        ("directiva", 4),
        ("expectativas", 5),
        ("crecimiento", 4),
        ("unanimidad", 5),
        ("aumentó", 3),
        ("decidió", 3),
        # diphthongs and hiatus
        ("ciudad", 2),
        ("cuidado", 3),
        ("deuda", 2),
        ("agua", 2),
        ("cambio", 2),
        ("país", 2),
        ("río", 2),
        ("maíz", 2),
        ("baúl", 2),
        ("reúne", 3),
        ("economía", 5),
        ("teoría", 4),
        ("aéreo", 4),
        ("creer", 2),
        ("peor", 2),
        ("línea", 3),
        ("veintiún", 2),
        ("construí", 2),
        ("aún", 2),
        ("aun", 1),
        # silent u, ü, y
        ("que", 1),
        ("guerra", 2),
        ("pingüino", 3),
        ("hoy", 1),
        ("muy", 1),
        ("ley", 1),
        ("buey", 1),
        ("mayo", 2),
        ("y", 1),
        ("averiguáis", 4),
        ("estudiáis", 3),
        ("búho", 2),
        ("ahora", 3),
        ("huevo", 2),
    ],
)
def test_count_syllables_es(word, n):
    assert count_syllables_es(word) == n


def test_count_syllables_without_vowels():
    assert count_syllables_es("pbs") == 1
    assert count_syllables_es("") == 0


# --------------------------------------------------------------------------
# Boilerplate
# --------------------------------------------------------------------------


def test_boilerplate_key_normalizes_dates_and_numbers():
    a = boilerplate_key("El 30 de Enero de 2015 se llevó a cabo en Bogotá.")
    b = boilerplate_key("El 29 de julio de 2016 se llevo a cabo en Bogota.")
    assert a == b == "el 0 de <m> de 0 se llevo a cabo en bogota"


def test_boilerplate_needs_enough_minutes_and_words():
    fixed = "A continuación se presenta una síntesis de la visión del equipo técnico."
    own = ["inflación", "crecimiento", "empleo", "crédito", "petróleo"]
    units = {
        f"m{i}": [fixed, f"Texto propio sobre {w} en esta minuta.", "Sin cambios."]
        for i, w in enumerate(own)
    }
    units["m0"].append(fixed)  # repeated inside one minute counts once
    assert boilerplate_keys(units, min_minutes=5) == {boilerplate_key(fixed)}
    assert boilerplate_keys(units, min_minutes=6) == set()
    # "Sin cambios." repeats in 5 minutes but has fewer than 4 words.
    cleaned = remove_boilerplate(units, min_minutes=5)
    assert cleaned["m1"] == ["Texto propio sobre crecimiento en esta minuta.", "Sin cambios."]


def test_preprocess_all_writes_sentences(tmp_path):
    base = load_config()
    cfg = replace(
        base, raw={**base.raw, "paths": {**base.raw["paths"], "interim": "i"}}, root=tmp_path
    )
    fixed = "A continuación se presenta una síntesis de la visión del equipo técnico."
    rows = []
    words = ["inflación", "crecimiento", "empleo", "crédito", "petróleo"]
    for i, w in enumerate(words):
        rows.append(
            {
                "minute_id": f"m{i}",
                "meeting_date": date(2020, 1 + i, 1),
                "paragraph_idx": 0,
                "section": None,
                "kind": "body",
                "block": "core",
                "in_core": True,
                "text": f"{fixed} Los directores hablaron de {w} y 25 pbs. de recorte.",
                "n_chars": 0,
            }
        )
    cfg.path("interim").mkdir(parents=True)
    pd.DataFrame(rows).to_parquet(cfg.path("interim") / "minutes.parquet", index=False)

    out = preprocess.preprocess_all(cfg, use_spacy=False)

    df = pd.read_parquet(out)
    assert list(df.columns) == preprocess.SENTENCE_COLUMNS
    assert len(df) == 10
    assert df.groupby("minute_id")["sentence_idx"].apply(list).tolist() == [[0, 1]] * 5
    assert df["boilerplate"].tolist() == [True, False] * 5
    second = df.iloc[1]
    assert second["text"] == "Los directores hablaron de inflación y 25 pbs. de recorte."
    assert second["n_tokens"] == 9 and second["n_numbers"] == 1
    assert second["n_syllables"] == sum(count_syllables_es(t) for t in second["tokens"].split())
    assert df["n_subordinate"].isna().all()  # no spaCy, no parse


def test_count_subordinate():
    deps = ["nsubj", "ROOT", "mark", "advcl", "acl", "ccomp", "xcomp", "csubj", "punct"]
    assert preprocess.count_subordinate(deps) == 4  # xcomp is left out on purpose


def test_sentence_rows_count_subordinate_clauses_with_spacy():
    pytest.importorskip("spacy")
    try:
        nlp = preprocess.load_spacy("es_core_news_md")
    except OSError:
        pytest.skip("es_core_news_md not installed")
    paragraph = {
        "minute_id": "m",
        "meeting_date": date(2020, 1, 1),
        "paragraph_idx": 0,
        "block": "core",
        "in_core": True,
        "text": "La Junta mantuvo la tasa. Aunque la inflación bajó, los riesgos persisten.",
    }
    rows = preprocess.sentence_rows([paragraph], nlp)
    assert [r["n_subordinate"] for r in rows] == [0, 1]
