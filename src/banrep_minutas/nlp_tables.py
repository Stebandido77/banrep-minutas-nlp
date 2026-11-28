"""Tables for figures 26-28: paragraph embeddings, topics and parts of speech (D37).

Runs only in an environment with the `nlp` extra and the spaCy model of
`nlp.spacy_model` (for example %LOCALAPPDATA%\\banrep-nlp-env, D37). It reads
data/interim/ (sentences of the core without boilerplate) and writes to
data/processed/ tables with numbers and vocabulary only, never sentences (D33):

- `paragraph_umap_core.csv`: one row per core paragraph, 2-D UMAP coordinates of its
  embedding (the mean of its sentence embeddings, so long paragraphs are not cut
  at the model's token limit);
- `topics_core.csv` and `topic_shares_by_minute.csv`: BERTopic topics (top words)
  and the share of each minute's paragraphs in each topic;
- `pos_by_minute.csv`: share of each part of speech among the core tokens.

Seeds: `random_seed` for UMAP (figure and BERTopic) and for torch.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from banrep_minutas.config import Config

FILES = {
    "umap": "paragraph_umap_core.csv",
    "topics": "topics_core.csv",
    "topic_shares": "topic_shares_by_minute.csv",
    "pos": "pos_by_minute.csv",
}
POS_TAGS = ("NOUN", "VERB", "ADJ", "ADV", "ADP", "DET", "PRON", "AUX", "CCONJ", "SCONJ",
            "PROPN", "NUM")  # fmt: skip
MIN_PARAGRAPH_TOKENS = 15


@dataclass(frozen=True)
class NlpTablesResult:
    paths: list[Path]
    n_paragraphs: int
    n_topics: int
    model: str


def core_paragraphs(sentences: Any) -> Any:
    """Core paragraphs without boilerplate: one row per (minute, paragraph) with its
    sentences in order, kept if they have at least MIN_PARAGRAPH_TOKENS tokens."""
    core = sentences[sentences["in_core"] & ~sentences["boilerplate"]]
    core = core.sort_values(["minute_id", "paragraph_idx", "sentence_idx"])
    g = core.groupby(["minute_id", "paragraph_idx"], sort=False)
    out = g.agg(sentences=("text", list), tokens=("tokens", " ".join), n_tokens=("n_tokens", "sum"))
    return out[out["n_tokens"] >= MIN_PARAGRAPH_TOKENS].reset_index()


def paragraph_embeddings(paragraphs: Any, model_name: str, seed: int) -> Any:
    import numpy as np
    import torch
    from sentence_transformers import SentenceTransformer

    torch.manual_seed(seed)
    model = SentenceTransformer(model_name, device="cpu")
    flat = [s for ss in paragraphs["sentences"] for s in ss]
    emb = model.encode(flat, batch_size=32, normalize_embeddings=True, show_progress_bar=False)
    out, i = [], 0
    for ss in paragraphs["sentences"]:
        v = emb[i : i + len(ss)].mean(axis=0)
        out.append(v / np.linalg.norm(v))
        i += len(ss)
    return np.vstack(out)


def umap_2d(embeddings: Any, seed: int) -> Any:
    import umap

    reducer = umap.UMAP(n_neighbors=15, min_dist=0.1, metric="cosine", random_state=seed)
    return reducer.fit_transform(embeddings)


N_TOPICS = 10  # k-means clusters (D37: HDBSCAN put 652 of 785 paragraphs in one topic)


def topics(
    paragraphs: Any, embeddings: Any, stopwords: frozenset[str], seed: int, k: int = N_TOPICS
) -> Any:
    """BERTopic with k-means (fixed k, seeded) on a 5-D UMAP of the paragraph vectors.

    `language="multilingual"` keeps accented letters (the English default strips
    every non-ASCII character before counting words).
    """
    import numpy as np
    import umap
    from bertopic import BERTopic
    from bertopic.vectorizers import ClassTfidfTransformer
    from sklearn.cluster import KMeans
    from sklearn.feature_extraction.text import CountVectorizer

    model = BERTopic(
        language="multilingual",
        umap_model=umap.UMAP(n_neighbors=15, n_components=5, min_dist=0.0, metric="cosine",
                             random_state=seed),
        hdbscan_model=KMeans(n_clusters=k, random_state=seed, n_init=10),
        vectorizer_model=CountVectorizer(stop_words=sorted(stopwords), min_df=3,
                                         token_pattern=r"(?u)\b[^\W\d_]{3,}\b"),
        ctfidf_model=ClassTfidfTransformer(reduce_frequent_words=True),
        calculate_probabilities=False,
    )  # fmt: skip
    labels, _ = model.fit_transform(list(paragraphs["tokens"]), embeddings)
    return model, np.asarray(labels)


def pos_shares(texts_by_minute: dict[str, list[str]], spacy_model: str) -> list[dict[str, Any]]:
    import spacy

    nlp = spacy.load(spacy_model, disable=["ner", "lemmatizer"])
    rows = []
    for minute_id, texts in texts_by_minute.items():
        counts = dict.fromkeys(POS_TAGS, 0)
        n = 0
        for doc in nlp.pipe(texts, batch_size=64):
            for tok in doc:
                if tok.is_punct or tok.is_space:
                    continue
                n += 1
                if tok.pos_ in counts:
                    counts[tok.pos_] += 1
        rows.append({"minute_id": minute_id, "n_words": n,
                     **{f"share_{k.lower()}": (100 * v / n if n else float("nan"))
                        for k, v in counts.items()}})  # fmt: skip
    return rows


def build_nlp_tables(cfg: Config) -> NlpTablesResult:
    import pandas as pd

    from banrep_minutas.function_words import load_function_words

    seed = cfg.random_seed
    model_name = cfg.raw["nlp"]["embedding_model"]
    from banrep_minutas.core_version import read_sentences

    sentences = read_sentences(cfg)
    paragraphs = core_paragraphs(sentences)
    emb = paragraph_embeddings(paragraphs, model_name, seed)
    xy = umap_2d(emb, seed)
    folder = cfg.path("processed")
    paths = {k: folder / v for k, v in FILES.items()}
    base = paragraphs[["minute_id", "paragraph_idx", "n_tokens"]].copy()
    base["x"], base["y"] = xy[:, 0], xy[:, 1]

    bt, labels = topics(paragraphs, emb, load_function_words(cfg), seed)
    base["topic"] = labels
    base.to_csv(paths["umap"], index=False, float_format="%.5g", lineterminator="\n")
    info = bt.get_topic_info()
    rows = []
    for t in info["Topic"]:
        words = [w for w, _ in (bt.get_topic(t) or [])][:8]
        rows.append({"topic": int(t), "n_paragraphs": int((labels == t).sum()),
                     "top_words": " ".join(words)})  # fmt: skip
    pd.DataFrame(rows).to_csv(paths["topics"], index=False, lineterminator="\n")
    shares = (
        base.groupby(["minute_id", "topic"]).size().rename("n").reset_index()
        .assign(share=lambda d: 100 * d["n"] / d.groupby("minute_id")["n"].transform("sum"))
    )  # fmt: skip
    shares.to_csv(paths["topic_shares"], index=False, float_format="%.5g", lineterminator="\n")

    core = sentences[sentences["in_core"] & ~sentences["boilerplate"]]
    core = core.sort_values(["minute_id", "paragraph_idx", "sentence_idx"])
    texts = {str(k): list(g["text"]) for k, g in core.groupby("minute_id", sort=False)}
    pd.DataFrame(pos_shares(texts, cfg.raw["nlp"]["spacy_model"])).to_csv(
        paths["pos"], index=False, float_format="%.5g", lineterminator="\n"
    )
    n_topics = int((info["Topic"] >= 0).sum())
    return NlpTablesResult(list(paths.values()), len(paragraphs), n_topics, model_name)


SENSITIVITY_KS = (6, 10, 15)


def topic_sensitivity(cfg: Config, ks: tuple[int, ...] = SENSITIVITY_KS) -> tuple[Path, Path]:
    """BERTopic with several k on the same paragraph vectors (figure 27, D37).

    Writes outputs/tables/topics_k_sensitivity.csv (one row per k and topic: size,
    top words, share of each period's paragraphs, best match among the k=10 topics
    and the share of its paragraphs that fall there) and topics_k_agreement.csv
    (adjusted Rand index of each partition against k=10).
    """
    import pandas as pd
    from sklearn.metrics import adjusted_rand_score

    from banrep_minutas import analysis
    from banrep_minutas.function_words import load_function_words

    seed = cfg.random_seed
    from banrep_minutas.core_version import read_sentences

    sentences = read_sentences(cfg)
    paragraphs = core_paragraphs(sentences)
    emb = paragraph_embeddings(paragraphs, cfg.raw["nlp"]["embedding_model"], seed)
    minutes, _ = analysis.load_analysis_data(cfg)
    lab = paragraphs[["minute_id"]].merge(
        minutes[["minute_id", "regime", "transition"]], on="minute_id", how="left"
    )
    keep = ~lab["transition"].astype(bool)
    words = load_function_words(cfg)
    labels, names = {}, {}
    for k in ks:
        model, lab_k = topics(paragraphs, emb, words, seed, k)
        labels[k] = lab_k
        names[k] = {int(t): " ".join(w for w, _ in (model.get_topic(t) or [])[:5])
                    for t in set(lab_k)}  # fmt: skip
    ref = labels[10] if 10 in labels else labels[ks[0]]
    rows, agree = [], []
    for k in ks:
        agree.append({"k": k, "adjusted_rand_vs_k10": adjusted_rand_score(ref, labels[k])})
        for t in sorted(set(labels[k])):
            mask = labels[k] == t
            match = pd.Series(ref[mask]).value_counts()
            row = {"k": k, "topic": int(t), "n_paragraphs": int(mask.sum()),
                   "top_words": names[k][int(t)],
                   "best_match_k10": int(match.index[0]),
                   "share_in_best_match": float(match.iloc[0] / mask.sum())}  # fmt: skip
            for period in ("pre", "focal", "post"):
                in_p = keep & (lab["regime"] == period)
                row[f"share_{period}"] = float(100 * (mask & in_p).sum() / in_p.sum())
            rows.append(row)
    tables = cfg.root / cfg.raw["analysis"].get("tables_dir", "outputs/tables")
    paths = tables / "topics_k_sensitivity.csv", tables / "topics_k_agreement.csv"
    pd.DataFrame(rows).to_csv(paths[0], index=False, float_format="%.4g", lineterminator="\n")
    pd.DataFrame(agree).to_csv(paths[1], index=False, float_format="%.4g", lineterminator="\n")
    return paths
