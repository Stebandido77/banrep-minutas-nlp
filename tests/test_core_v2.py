from banrep_minutas import core_v2, votes
from banrep_minutas.config import load_config

PATTERNS = votes.load_patterns(votes.lexicon_path(load_config()))


def s(text, block="core", in_core=True, boilerplate=False):
    return {"text": text, "block": block, "in_core": in_core, "boilerplate": boilerplate,
            "tokens": text.lower()}  # fmt: skip


def test_v2_adds_only_vote_sentences_from_context():
    sentences = [
        s("La inflación bajó.", "context", False),
        s("Cinco de sus miembros votaron por mantener la tasa.", "context", False),
        s("La Junta decidió por mayoría mantener la tasa.", "lead", False),
        s("Los directores destacaron la inflación."),
        s("La Junta decidió por unanimidad mantener la tasa.", "context", False, True),
    ]
    chosen, added = core_v2.select_v2(sentences, PATTERNS)
    assert added == 1
    assert [c["text"] for c in chosen] == [
        "Cinco de sus miembros votaron por mantener la tasa.",
        "Los directores destacaron la inflación.",
    ]


def test_reports_vote():
    assert core_v2.reports_vote("La decisión fue unánime.", PATTERNS)
    assert core_v2.reports_vote("Con votación 4-3 decidió reducir la tasa.", PATTERNS)
    assert not core_v2.reports_vote("La inflación anual bajó a 3%.", PATTERNS)
