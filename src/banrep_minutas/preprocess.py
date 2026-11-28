"""Phase 3: tokens, sentences, syllables and boilerplate (docs/decisiones.md D22).

The text helpers are pure. `preprocess_all` reads data/interim/minutes.parquet and
writes data/interim/sentences.parquet (one row per sentence).

Sentences come from spaCy (`nlp.spacy_model`), then `merge_false_splits` joins the
splits spaCy makes after abbreviations such as "p.b.", "pbs." or "vs.". Without spaCy,
`split_sentences` falls back to a regex that only splits before an uppercase letter.

Boilerplate is flagged, not deleted: a sentence is boilerplate when its normalized
form (no accents, digits as 0, month names as <m>) appears in at least
`preprocess.boilerplate_min_minutes` minutes.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterable, Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any

from banrep_minutas.config import Config

# Words only (Spanish letters, optional internal hyphen). Numbers are excluded
# on purpose: numeric density is measured separately.
_TOKEN_RE = re.compile(r"[a-záéíóúüñ]+(?:-[a-záéíóúüñ]+)*", re.IGNORECASE)
_NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*")
_SENT_SPLIT_RE = re.compile(r"(?:(?<=[.!?])|(?<=[.!?]\)))\s+(?=[A-ZÁÉÍÓÚÑ¿¡])")

# Abbreviations seen in the corpus (pbs., p.b., pb., pp.) plus common Spanish ones.
ABBREVIATIONS = frozenset(
    {
        "p.b.", "pb.", "pbs.", "p.bs.", "p.p.", "pp.", "vs.", "aprox.", "etc.", "art.",
        "núm.", "no.", "dr.", "dra.", "sr.", "sra.", "ej.", "e.g.", "i.e.", "ee.uu.",
        "a.m.", "p.m.", "d.c.", "cía.", "ltda.", "s.a.", "mill.", "bill.", "pág.",
    }
)  # fmt: skip
_LAST_WORD_RE = re.compile(r"(\S+)$")
# A piece that is only a list marker: "(iii)", "iv)", "ii.", "2.", "b)", "c.".
_LIST_MARKER_RE = re.compile(r"^(?:\(?[ivxlc]+[.)]|\(?[a-z][.)]|\d{1,2}[.)])$", re.IGNORECASE)
MONTHS_RE = re.compile(
    r"\b(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre"
    r"|octubre|noviembre|diciembre)\b"
)


def tokenize(text: str, lowercase: bool = True) -> list[str]:
    """Split text into word tokens, keeping accents and ñ. Numbers are dropped."""
    if lowercase:
        text = text.lower()
    return _TOKEN_RE.findall(text)


def count_numbers(text: str) -> int:
    """Count numeric expressions such as '5,2' or '1.500'."""
    return len(_NUMBER_RE.findall(text))


# --------------------------------------------------------------------------
# Sentences
# --------------------------------------------------------------------------


def _ends_with_abbreviation(sentence: str) -> bool:
    m = _LAST_WORD_RE.search(sentence.rstrip())
    if m is None:
        return False
    word = m.group(1).lower().lstrip("([¿¡\"'")
    return word in ABBREVIATIONS


def merge_false_splits(sentences: Sequence[str]) -> list[str]:
    """Join a sentence with the next one when the split was not a sentence end.

    The split is false when the next piece starts with a lowercase letter or
    punctuation, or when the previous one ends with a known abbreviation and the next
    one does not start with an uppercase letter (for example a digit: "(vs. 2,5%
    esperado)"). A closing bracket at the start of a piece goes back to the previous
    sentence, and the rest is judged on its own: "(pb.) En su discusión" is two
    sentences, "(p.b.) la tasa" is one.
    """
    out: list[str] = []
    marker = ""  # a list marker such as "(iii)" or "2." waits for the next piece
    for s in (s.strip() for s in sentences):
        if _LIST_MARKER_RE.match(s):
            marker = f"{marker} {s}".strip()
            continue
        if marker and s:
            # "razones: (i) es muy probable": a lowercase item continues the sentence.
            item, marker = f"{marker} {s}", ""
            if out and s[0].islower():
                out[-1] = f"{out[-1]} {item}"
            else:
                out.append(item)
            continue
        if out and s[:1] in (")", "]"):
            closing = re.match(r"[)\]]+", s)
            assert closing is not None
            out[-1] = out[-1] + closing.group(0)
            s = s[closing.end() :].strip()
        if not s:
            continue
        if out:
            first = s[0]
            starts_lower = first.islower() or first in ".,;:%"
            after_abbr = _ends_with_abbreviation(out[-1]) and not first.isupper()
            if starts_lower or after_abbr:
                out[-1] = f"{out[-1]} {s}"
                continue
        out.append(s)
    if marker:
        out.append(marker)
    return out


def split_sentences(text: str, nlp: Any | None = None) -> list[str]:
    """Sentences of `text`: spaCy when `nlp` is given, else the regex fallback."""
    if nlp is None:
        pieces = _SENT_SPLIT_RE.split(text)
    else:
        pieces = [s.text for s in nlp(text).sents]
    return merge_false_splits(pieces)


@lru_cache(maxsize=2)
def load_spacy(model: str) -> Any:
    """spaCy pipeline with only what sentence splitting needs (parser)."""
    import spacy  # optional dependency: pip install -e ".[nlp]"

    return spacy.load(model, disable=["ner", "lemmatizer", "attribute_ruler"])


# --------------------------------------------------------------------------
# Syllables (Fernández-Huerta)
# --------------------------------------------------------------------------

_STRONG = set("aeoáéó")
_ACCENTED_WEAK = set("íú")
_WEAK = set("iuü")
_VOWELS = _STRONG | _ACCENTED_WEAK | _WEAK


def count_syllables_es(word: str) -> int:
    """Count syllables in a Spanish word by vowel nuclei.

    Consecutive vowels form one nucleus (diphthong or triphthong) unless two strong
    vowels meet (a, e, o) or one of them is an accented í/ú: then it is a hiatus.
    The u of que/qui/gue/gui is silent; ü is not. Final y is a vowel ("hoy", "muy").
    h is treated as a consonant. A word with letters but no vowel counts as 1.
    """
    w = word.lower()
    w = re.sub(r"(?<=[qg])u(?=[eiéí])", "", w)
    w = re.sub(r"y$", "i", w)
    if w == "i":  # the conjunction "y"
        return 1
    count = 0
    prev: str | None = None
    for ch in w:
        if ch not in _VOWELS:
            prev = None
            continue
        if prev is None:
            count += 1
        else:
            both_strong = prev in _STRONG and ch in _STRONG
            # í/ú next to a strong vowel is a hiatus (país, río); next to a weak one
            # it is still a diphthong (veintiún, construí).
            accented_hiatus = (ch in _ACCENTED_WEAK and prev in _STRONG) or (
                prev in _ACCENTED_WEAK and ch in _STRONG
            )
            if both_strong or accented_hiatus:
                count += 1
        prev = ch
    return max(count, 1 if any(c.isalpha() for c in w) else 0)


def count_syllables_text(tokens: Iterable[str]) -> int:
    return sum(count_syllables_es(t) for t in tokens)


# --------------------------------------------------------------------------
# Boilerplate
# --------------------------------------------------------------------------


def boilerplate_key(text: str) -> str:
    """Lowercase, no accents, digits as 0, month names as <m>, letters only."""
    t = unicodedata.normalize("NFKD", text.lower())
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    t = MONTHS_RE.sub("<m>", t)
    t = re.sub(r"\d+", "0", t)
    return " ".join(re.findall(r"[a-z0]+|<m>", t))


def boilerplate_keys(
    units_by_minute: dict[str, Sequence[str]], min_minutes: int, min_words: int = 4
) -> set[str]:
    """Keys of text units (sentences or paragraphs) repeated in >= `min_minutes` minutes.

    A unit repeated inside one minute counts once. Units shorter than `min_words`
    words are ignored: they are too short to tell a fixed phrase from chance.
    """
    seen: dict[str, set[str]] = defaultdict(set)
    for minute, units in units_by_minute.items():
        for unit in units:
            key = boilerplate_key(unit)
            if len(key.split()) >= min_words:
                seen[key].add(minute)
    return {k for k, minutes in seen.items() if len(minutes) >= min_minutes}


def remove_boilerplate(
    paragraphs_by_minute: dict[str, list[str]], min_minutes: int = 5, min_words: int = 4
) -> dict[str, list[str]]:
    """Drop units repeated (after normalization) across many minutes."""
    keys = boilerplate_keys(paragraphs_by_minute, min_minutes, min_words)
    return {
        m: [u for u in units if boilerplate_key(u) not in keys]
        for m, units in paragraphs_by_minute.items()
    }


# --------------------------------------------------------------------------
# Subordination (D24)
# --------------------------------------------------------------------------

# Universal Dependencies clausal dependents. xcomp is left out: in Spanish it is
# mostly an infinitive after a modal or control verb ("podría bajar"), and the spaCy
# model also uses it for some completive clauses, so it is not a clean signal.
SUBORDINATE_DEPS = frozenset({"advcl", "acl", "acl:relcl", "ccomp", "csubj"})


def count_subordinate(deps: Iterable[str]) -> int:
    """Number of subordinate clauses: tokens whose dependency label is clausal."""
    return sum(1 for d in deps if d in SUBORDINATE_DEPS)


def lemmatize(tokens: list[str]) -> list[str]:
    """Lemmatize with spaCy. Optional dependency: `pip install -e '.[nlp]'`."""
    raise NotImplementedError("Phase 3 (optional)")


# --------------------------------------------------------------------------
# Pipeline
# --------------------------------------------------------------------------

SENTENCE_COLUMNS = [
    "minute_id",
    "meeting_date",
    "paragraph_idx",
    "sentence_idx",
    "block",
    "in_core",
    "boilerplate",
    "text",
    "tokens",
    "n_tokens",
    "n_syllables",
    "n_numbers",
    "n_subordinate",
]


def sentence_rows(paragraphs: Iterable[dict[str, Any]], nlp: Any | None) -> list[dict[str, Any]]:
    """One row per sentence; `sentence_idx` runs within each minute.

    With spaCy, each final sentence (after `merge_false_splits`) is parsed again to
    count subordinate clauses; without it, `n_subordinate` is None.
    """
    rows: list[dict[str, Any]] = []
    counter: dict[str, int] = defaultdict(int)
    for p in paragraphs:
        for text in split_sentences(p["text"], nlp):
            tokens = tokenize(text)
            rows.append(
                {
                    "minute_id": p["minute_id"],
                    "meeting_date": p["meeting_date"],
                    "paragraph_idx": p["paragraph_idx"],
                    "sentence_idx": counter[p["minute_id"]],
                    "block": p["block"],
                    "in_core": bool(p["in_core"]),
                    "boilerplate": False,
                    "text": text,
                    "tokens": " ".join(tokens),
                    "n_tokens": len(tokens),
                    "n_syllables": count_syllables_text(tokens),
                    "n_numbers": count_numbers(text),
                    "n_subordinate": None,
                }
            )
            counter[p["minute_id"]] += 1
    if nlp is not None:
        docs = nlp.pipe((r["text"] for r in rows), batch_size=64)
        for r, doc in zip(rows, docs, strict=True):
            r["n_subordinate"] = count_subordinate(t.dep_ for t in doc)
    return rows


def flag_boilerplate(rows: list[dict[str, Any]], min_minutes: int, min_words: int) -> int:
    """Set `boilerplate` in place; return how many sentences were flagged."""
    by_minute: dict[str, list[str]] = defaultdict(list)
    for r in rows:
        by_minute[r["minute_id"]].append(r["text"])
    keys = boilerplate_keys(by_minute, min_minutes, min_words)
    n = 0
    for r in rows:
        r["boilerplate"] = boilerplate_key(r["text"]) in keys
        n += r["boilerplate"]
    return n


def preprocess_all(cfg: Config, use_spacy: bool = True) -> Path:
    """minutes.parquet -> sentences.parquet with tokens, syllables and boilerplate flags."""
    import pandas as pd

    settings = cfg.raw.get("preprocess", {})
    interim = cfg.path("interim")
    paragraphs = pd.read_parquet(interim / "minutes.parquet").sort_values(
        ["minute_id", "paragraph_idx"]
    )
    nlp = load_spacy(cfg.raw["nlp"]["spacy_model"]) if use_spacy else None
    rows = sentence_rows(paragraphs.to_dict("records"), nlp)
    flag_boilerplate(
        rows,
        int(settings.get("boilerplate_min_minutes", 5)),
        int(settings.get("boilerplate_min_words", 4)),
    )
    out = interim / "sentences.parquet"
    pd.DataFrame(rows, columns=SENTENCE_COLUMNS).to_parquet(out, index=False)
    return out
