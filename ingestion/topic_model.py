#!/usr/bin/env python3
"""Fit BERTopic on Q&A subjects and write topic assignments to chunks_with_topics.jsonl."""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path

from bertopic import BERTopic
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import Normalizer

DATA_DIR    = Path(__file__).parent.parent / "data"
CHUNKS_IN   = DATA_DIR / "chunks" / "chunks.jsonl"
CHUNKS_OUT  = DATA_DIR / "chunks" / "chunks_with_topics.jsonl"
MODEL_DIR   = Path(__file__).parent.parent / "models" / "bertopic"
VIZ_DIR     = Path(__file__).parent.parent / "outputs"
VIZ_PATH    = VIZ_DIR / "topic_map.html"


def load_chunks(path: Path) -> list[dict]:
    """Read chunks.jsonl and return all records as a list."""
    chunks = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                chunks.append(json.loads(line))
    return chunks


def build_topic_label(topic_id: int, topic_words: list[tuple[str, float]]) -> str:
    """Build a slug label from the top topic words, e.g. 'solar_renewable_capacity'."""
    if topic_id == -1:
        return "uncategorised"
    words = [w for w, _ in topic_words[:5]]
    return "_".join(words)


def print_summary(
    topics: list[int],
    topic_info: object,
    chunks: list[dict],
    top_n: int = 20,
) -> None:
    """Print topic summary and Lok Sabha distribution to stdout."""
    total = len(topics)
    n_outliers = sum(1 for t in topics if t == -1)
    # topic_info is a DataFrame; number of non-outlier topics
    n_topics = len([r for _, r in topic_info.iterrows() if r["Topic"] != -1])

    print(f"\nTotal documents: {total:,}")
    print(f"Topics found:    {n_topics}")
    print(f"Outliers (topic -1): {n_outliers:,} ({n_outliers / total:.1%})")

    # Count docs per topic
    topic_counts: dict[int, int] = collections.Counter(topics)

    # Sort non-outlier topics by size descending
    sorted_topics = sorted(
        [(tid, cnt) for tid, cnt in topic_counts.items() if tid != -1],
        key=lambda x: x[1],
        reverse=True,
    )

    # Build word labels from topic_info
    topic_labels: dict[int, str] = {}
    for _, row in topic_info.iterrows():
        tid = row["Topic"]
        if tid != -1:
            topic_labels[tid] = " ".join(row["Name"].split("_")[1:])  # strip leading number

    print(f"\nTop {top_n} topics by size:")
    for tid, cnt in sorted_topics[:top_n]:
        label = topic_labels.get(tid, "")
        print(f"  Topic {tid:3d} | {cnt:6,} docs | {label}")

    # Lok Sabha distribution for top 10 topics
    print(f"\nLok Sabha distribution for top 10 topics:")
    for tid, _ in sorted_topics[:10]:
        label = topic_labels.get(tid, "")
        ls_counts: dict[str, int] = collections.Counter(
            chunk["metadata"]["lok_sabha_number"]
            for chunk, t in zip(chunks, topics)
            if t == tid
        )
        ls_str = "  ".join(
            f"LS{ls}: {cnt:,}"
            for ls, cnt in sorted(ls_counts.items())
        )
        print(f"  Topic {tid:3d} ({label}):")
        print(f"    {ls_str}")


def main() -> None:
    """Fit BERTopic on chunk subjects; save enriched JSONL, model, and visualisation."""
    model_saved = MODEL_DIR.exists() and any(MODEL_DIR.iterdir())
    if CHUNKS_OUT.exists() and model_saved:
        print(f"Already complete: {CHUNKS_OUT} and model both exist.")
        print("Delete both to rerun.")
        sys.exit(0)

    if CHUNKS_OUT.exists() and not model_saved:
        print("chunks_with_topics.jsonl exists but model was not saved (prior crash).")
        print("Refitting to save model + viz — will overwrite JSONL with identical content.\n")

    if not CHUNKS_IN.exists():
        print(f"ERROR: {CHUNKS_IN} not found — run load_tcpd.py first.")
        sys.exit(1)

    print("Reading chunks.jsonl...")
    chunks = load_chunks(CHUNKS_IN)
    print(f"Loaded {len(chunks):,} chunks")

    # Subjects are short (median ~35 chars) — ideal for fast TF-IDF topic modelling.
    # Using subject rather than full text keeps fitting time to minutes, not hours.
    subjects: list[str] = [c["metadata"]["title"] for c in chunks]

    print("\nFitting TF-IDF vectorizer...")
    vectorizer_model = TfidfVectorizer(
        max_features=10_000,
        ngram_range=(1, 2),
        stop_words="english",
        min_df=5,
    )
    # Step 1: TF-IDF → sparse (298K × 10K)
    tfidf_matrix = vectorizer_model.fit_transform(subjects)
    print(f"TF-IDF matrix: {tfidf_matrix.shape[0]:,} × {tfidf_matrix.shape[1]:,} (sparse)")

    # Step 2: TruncatedSVD (LSA) → dense (298K × 100)
    # This collapses the sparse high-dimensional TF-IDF space into the 100 principal
    # semantic directions before UMAP.  Fixes a BERTopic bug where nr_topics="auto"
    # calls sklearn.normalize() on UMAP output and crashes with dim=3 when the
    # original input was a raw sparse matrix.  Also improves topic coherence.
    print("Reducing to 100D with TruncatedSVD (LSA)...")
    svd = TruncatedSVD(n_components=100, random_state=42)
    embeddings = Normalizer().fit_transform(svd.fit_transform(tfidf_matrix))
    print(f"Embedding matrix: {embeddings.shape[0]:,} × {embeddings.shape[1]:,} (dense, L2-normalised)")

    print("\nFitting BERTopic...")
    topic_model = BERTopic(
        vectorizer_model=vectorizer_model,
        min_topic_size=50,
        nr_topics="auto",
        calculate_probabilities=False,  # saves memory on 298K docs
        verbose=True,
    )
    topics, _ = topic_model.fit_transform(subjects, embeddings=embeddings)

    # ── Build topic labels ────────────────────────────────────────────────────
    topic_words: dict[int, list[tuple[str, float]]] = {
        tid: words
        for tid, words in topic_model.get_topics().items()
        if words  # some outlier buckets return empty word lists
    }
    topic_label_map: dict[int, str] = {
        tid: build_topic_label(tid, words)
        for tid, words in topic_words.items()
    }
    topic_label_map[-1] = "uncategorised"

    # ── Write enriched JSONL ──────────────────────────────────────────────────
    print(f"\nWriting enriched JSONL to {CHUNKS_OUT}...")
    CHUNKS_OUT.parent.mkdir(parents=True, exist_ok=True)
    with CHUNKS_OUT.open("w", encoding="utf-8") as f:
        for chunk, topic_id in zip(chunks, topics):
            chunk["metadata"]["topic_id"]    = int(topic_id)
            chunk["metadata"]["topic_label"] = topic_label_map.get(topic_id, "uncategorised")
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")
    print(f"Wrote {len(chunks):,} records")

    # ── Save model ────────────────────────────────────────────────────────────
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    topic_model.save(str(MODEL_DIR), serialization="safetensors", save_ctfidf=False)
    print(f"Model saved to {MODEL_DIR}/")

    # ── Save visualisation ────────────────────────────────────────────────────
    VIZ_DIR.mkdir(parents=True, exist_ok=True)
    fig = topic_model.visualize_topics()
    fig.write_html(str(VIZ_PATH))
    print(f"Topic map saved to {VIZ_PATH}")

    # ── Print summary ─────────────────────────────────────────────────────────
    topic_info = topic_model.get_topic_info()
    print_summary(topics, topic_info, chunks)


if __name__ == "__main__":
    main()
