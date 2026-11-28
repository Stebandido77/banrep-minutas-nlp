import pandas as pd

from banrep_minutas import votes
from banrep_minutas.config import load_config
from banrep_minutas.viz import votes as fv

PATTERNS = votes.load_patterns(votes.lexicon_path(load_config()))


def ids(text):
    return votes.sentence_patterns(text, PATTERNS)


def test_counts_in_words_and_digits_are_detected():
    assert ids("Cinco directores votaron por mantener la tasa.") == ["conteo_miembros"]
    assert ids("Cuatro de los miembros de la Junta votaron por recortar la tasa.")
    assert ids("Los 3 restantes votaron por mantenerla inalterada.") == ["conteo_restantes"]
    assert ids("Con votación 4-3, decidió reducir la tasa.") == ["marcador"]
    assert ids("Un director votó por un incremento de 125 pb.")


def test_no_count_without_a_number_or_without_a_vote():
    assert ids("La Junta decidió por unanimidad mantener la tasa.") == []
    assert ids("La mayoría de los miembros votó por mantener la tasa.") == []
    assert ids("El miembro que votó por mantener la tasa resalta aspectos positivos.") == []
    assert ids("Dos directores señalaron riesgos para la inflación.") == []  # no vote


def test_minute_flags_and_rows():
    flags = votes.minute_flags(["Decidió de manera unánime reducir la tasa."], PATTERNS)
    assert not flags["reports_vote_count"] and flags["mentions_unanimity"]
    df = pd.DataFrame(
        {"reports_vote_count": [True, False, False], "mentions_unanimity": [True, True, False]}
    )
    assert fv.vote_rows(df).tolist() == ["count", "unanimous", "none"]
