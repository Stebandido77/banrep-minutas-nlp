"""Phase 4: language metrics.

Pure functions over token lists and counts (no I/O). The pipeline that reads
data/interim/ and writes data/processed/ lives in `metrics.py`. Never use raw TTR
as the main metric: it depends on text length (see docs/decisiones.md, D2).
"""

from __future__ import annotations

import unicodedata
from collections import Counter
from collections.abc import Iterable, Sequence
from math import log, nan

# --------------------------------------------------------------------------
# Lexical diversity (implemented)
# --------------------------------------------------------------------------


def ttr(tokens: list[str]) -> float:
    """Type-token ratio. Length-dependent: reference only."""
    if not tokens:
        return nan
    return len(set(tokens)) / len(tokens)


def herdan_c(tokens: list[str]) -> float:
    """Herdan's C: log(V) / log(N). Undefined for N <= 1."""
    n = len(tokens)
    if n <= 1:
        return nan
    return log(len(set(tokens))) / log(n)


def yule_k(tokens: list[str]) -> float:
    """Yule's K: 1e4 * (sum(i^2 * V_i) - N) / N^2. Higher means more repetitive."""
    n = len(tokens)
    if n == 0:
        return nan
    freq_of_freq = Counter(Counter(tokens).values())
    s2 = sum(i * i * v for i, v in freq_of_freq.items())
    return 1e4 * (s2 - n) / (n * n)


def hapax_ratio(tokens: list[str]) -> float:
    """Share of types that occur exactly once."""
    if not tokens:
        return nan
    counts = Counter(tokens)
    hapax = sum(1 for c in counts.values() if c == 1)
    return hapax / len(counts)


def mattr(tokens: list[str], window: int = 100) -> float:
    """Moving-average TTR over windows of `window` tokens. NaN if text is shorter."""
    if window <= 0:
        raise ValueError("window must be positive")
    n = len(tokens)
    if n < window:
        return nan
    counts = Counter(tokens[:window])
    total = len(counts) / window
    for i in range(window, n):
        incoming, outgoing = tokens[i], tokens[i - window]
        counts[incoming] += 1
        counts[outgoing] -= 1
        if counts[outgoing] == 0:
            del counts[outgoing]
        total += len(counts) / window
    return total / (n - window + 1)


def _mtld_one_way(tokens: list[str], threshold: float) -> float:
    factors = 0.0
    types: set[str] = set()
    count = 0
    for tok in tokens:
        count += 1
        types.add(tok)
        if len(types) / count <= threshold:
            factors += 1
            types = set()
            count = 0
    if count > 0:
        partial_ttr = len(types) / count
        factors += (1 - partial_ttr) / (1 - threshold)
    return len(tokens) / factors if factors > 0 else nan


def mtld(tokens: list[str], threshold: float = 0.72) -> float:
    """Measure of Textual Lexical Diversity (bidirectional mean)."""
    if not tokens:
        return nan
    forward = _mtld_one_way(tokens, threshold)
    backward = _mtld_one_way(tokens[::-1], threshold)
    values = [v for v in (forward, backward) if v == v]  # drop NaN
    return sum(values) / len(values) if values else nan


# --------------------------------------------------------------------------
# Syntax, readability and density
# --------------------------------------------------------------------------


def fernandez_huerta(n_syllables: int, n_words: int, n_sentences: int) -> float:
    """Fernández-Huerta readability for Spanish. Higher means easier to read."""
    if n_words == 0 or n_sentences == 0:
        return nan
    return 206.84 - 60 * (n_syllables / n_words) - 1.02 * (n_words / n_sentences)


def mean_sentence_length(sentence_lengths: Sequence[int]) -> float:
    """Mean words per sentence. Sentences without words are ignored."""
    lengths = [n for n in sentence_lengths if n > 0]
    if not lengths:
        return nan
    return sum(lengths) / len(lengths)


def per_100_tokens(count: int, n_tokens: int) -> float:
    """`count` per 100 word tokens (numeric density, technical terms)."""
    if n_tokens <= 0:
        return nan
    return 100 * count / n_tokens


# --------------------------------------------------------------------------
# Lexicons (multiword terms)
# --------------------------------------------------------------------------

Term = tuple[str, ...]


def fold(token: str) -> str:
    """Lowercase without accents ("Inflación" -> "inflacion"); ñ becomes n."""
    t = unicodedata.normalize("NFKD", token.lower())
    return "".join(ch for ch in t if not unicodedata.combining(ch))


def compile_lexicon(terms: Iterable[str]) -> frozenset[Term]:
    """Terms as folded token tuples: "Tasa de interés" -> ("tasa", "de", "interes")."""
    out = {tuple(fold(w) for w in term.split()) for term in terms}
    out.discard(())
    return frozenset(out)


def lexicon_matches(tokens: Sequence[str], lexicon: frozenset[Term]) -> list[Term]:
    """Non-overlapping lexicon terms found in `tokens`, longest match first.

    Scans left to right; at each position the longest term that starts there wins and
    its tokens are consumed, so "tasa de interés de política" counts once, not also as
    "tasa de interés".
    """
    if not lexicon:
        return []
    lengths = sorted({len(t) for t in lexicon}, reverse=True)
    folded = [fold(t) for t in tokens]
    found: list[Term] = []
    i = 0
    while i < len(folded):
        for n in lengths:
            candidate = tuple(folded[i : i + n])
            if len(candidate) == n and candidate in lexicon:
                found.append(candidate)
                i += n
                break
        else:
            i += 1
    return found


def remove_lexicon_terms(tokens: Sequence[str], lexicon: frozenset[Term]) -> list[str]:
    """`tokens` without the lexicon terms, matched as in `lexicon_matches` (D32)."""
    if not lexicon:
        return list(tokens)
    lengths = sorted({len(t) for t in lexicon}, reverse=True)
    folded = [fold(t) for t in tokens]
    kept: list[str] = []
    i = 0
    while i < len(folded):
        for n in lengths:
            if len(folded[i : i + n]) == n and tuple(folded[i : i + n]) in lexicon:
                i += n
                break
        else:
            kept.append(tokens[i])
            i += 1
    return kept


# --------------------------------------------------------------------------
# Segments, subordination and novelty (D24)
# --------------------------------------------------------------------------


def segments(tokens: Sequence[str], size: int) -> list[list[str]]:
    """Consecutive, non-overlapping blocks of `size` tokens; the incomplete rest is dropped."""
    if size <= 0:
        raise ValueError("size must be positive")
    return [list(tokens[i : i + size]) for i in range(0, len(tokens) - size + 1, size)]


def per_sentence(count: int, n_sentences: int) -> float:
    """`count` per sentence (subordinate clauses)."""
    if n_sentences <= 0:
        return nan
    return count / n_sentences


Bigram = tuple[str, str]


def sentence_bigrams(sentences: Iterable[Sequence[str]]) -> set[Bigram]:
    """Bigram types inside each sentence (never across a sentence boundary)."""
    out: set[Bigram] = set()
    for tokens in sentences:
        out.update(zip(tokens, tokens[1:], strict=False))
    return out


def bigram_novelty(current: set[Bigram], previous: Sequence[set[Bigram]]) -> float:
    """Share of the bigram types of `current` that none of the `previous` minutes used."""
    if not current:
        return nan
    seen: set[Bigram] = set().union(*previous) if previous else set()
    return len(current - seen) / len(current)


def tfidf_similarity_with_previous(documents: Sequence[str]) -> list[float]:
    """Cosine similarity (TF-IDF of word unigrams) of each document with the one before.

    IDF is fitted on all `documents` together. The first document gets NaN, and so
    does any pair where one of the two documents has no words.
    """
    from sklearn.feature_extraction.text import TfidfVectorizer

    if not documents:
        return []
    nonempty = [d for d in documents if d.strip()]
    if not nonempty:
        return [nan] * len(documents)
    vec = TfidfVectorizer(token_pattern=r"\S+", lowercase=False, sublinear_tf=True)
    vec.fit(nonempty)
    matrix = vec.transform(documents)  # rows are L2-normalized
    out = [nan]
    for i in range(1, len(documents)):
        if not documents[i].strip() or not documents[i - 1].strip():
            out.append(nan)
        else:
            out.append(float(matrix[i].multiply(matrix[i - 1]).sum()))
    return out


# --------------------------------------------------------------------------
# Stubs
# --------------------------------------------------------------------------


def embedding_dispersion(paragraphs: list[str]) -> float:
    """Mean pairwise cosine distance between paragraph embeddings."""
    raise NotImplementedError("Phase 4")


def topic_entropy(topic_assignments: list[int]) -> float:
    """Shannon entropy of the topic distribution of a minute."""
    raise NotImplementedError("Phase 4")
