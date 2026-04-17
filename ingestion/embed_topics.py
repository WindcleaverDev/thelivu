#!/usr/bin/env python3
"""Topic discovery: MiniLM embeddings + BERTopic on chunk subjects."""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from bertopic import BERTopic
from hdbscan import HDBSCAN
from sentence_transformers import SentenceTransformer
from umap import UMAP

DATA_DIR         = Path(__file__).parent.parent / "data"
CHUNKS_IN        = DATA_DIR / "chunks" / "chunks_structured.jsonl"
CHUNKS_OUT       = DATA_DIR / "chunks" / "chunks_with_topics.jsonl"
EMB_DIR          = DATA_DIR / "embeddings"
EMB_PATH         = EMB_DIR / "subject_embeddings.npy"
IDS_PATH         = EMB_DIR / "subject_ids.json"
TOPIC_DIR        = DATA_DIR / "topics"
ASSIGNMENTS_PATH = TOPIC_DIR / "topic_assignments.json"
MODEL_DIR        = Path(__file__).parent.parent / "models" / "bertopic"
VIZ_DIR          = Path(__file__).parent.parent / "outputs"
VIZ_PATH         = VIZ_DIR / "topic_map.html"

MINILM_MODEL = "all-MiniLM-L6-v2"
ENCODE_BATCH = 256


def load_chunks(path: Path) -> list[dict]:
    """Read chunks_structured.jsonl and return all records."""
    chunks = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                chunks.append(json.loads(line))
    return chunks


def make_label(top_words: list[str]) -> str:
    """Build clean topic label from top words, deduplicated."""
    seen: list[str] = []
    for w in top_words:
        if w not in seen:
            seen.append(w)
    return "_".join(seen[:5])


def encode_subjects(subjects: list[str], ids: list[str]) -> np.ndarray:
    """Encode subjects with MiniLM; load cached .npy if it exists."""
    if EMB_PATH.exists() and IDS_PATH.exists():
        cached_ids = json.loads(IDS_PATH.read_text())
        if cached_ids == ids:
            print(f"Loading cached embeddings from {EMB_PATH}...")
            return np.load(str(EMB_PATH))
        print("Cached IDs don't match — re-encoding...")

    print(f"Encoding {len(subjects):,} subjects with {MINILM_MODEL}...")
    model = SentenceTransformer(MINILM_MODEL)
    embeddings = model.encode(
        subjects,
        batch_size=ENCODE_BATCH,
        show_progress_bar=True,
        convert_to_numpy=True,
    )
    EMB_DIR.mkdir(parents=True, exist_ok=True)
    np.save(str(EMB_PATH), embeddings)
    IDS_PATH.write_text(json.dumps(ids))
    print(f"Saved embeddings → {EMB_PATH}  ({embeddings.shape})")
    return embeddings


def fit_bertopic(subjects: list[str], embeddings: np.ndarray) -> tuple[list[int], BERTopic]:
    """Fit BERTopic with UMAP + HDBSCAN; return (topics, model)."""
    umap_model = UMAP(
        n_components=5,
        n_neighbors=15,
        min_dist=0.0,
        metric="cosine",
        random_state=42,
    )
    hdbscan_model = HDBSCAN(
        min_cluster_size=50,
        metric="euclidean",
        cluster_selection_method="eom",
        prediction_data=True,
    )
    topic_model = BERTopic(
        umap_model=umap_model,
        hdbscan_model=hdbscan_model,
        min_topic_size=50,
        nr_topics="auto",
        calculate_probabilities=False,
        verbose=True,
    )
    print("\nFitting BERTopic...")
    topics, _ = topic_model.fit_transform(subjects, embeddings=embeddings)
    return topics, topic_model


def build_label_map(topic_model: BERTopic) -> dict[int, str]:
    """Build {topic_id: label_string} from top topic words."""
    label_map: dict[int, str] = {-1: "uncategorised"}
    for tid, words in topic_model.get_topics().items():
        if tid == -1 or not words:
            continue
        label_map[tid] = make_label([w for w, _ in words[:5]])
    return label_map


def print_summary(
    topics: list[int],
    topic_model: BERTopic,
    chunks: list[dict],
    label_map: dict[int, str],
    top_n: int = 20,
) -> None:
    """Print topic summary and Lok Sabha distribution to stdout."""
    total      = len(topics)
    n_outliers = sum(1 for t in topics if t == -1)
    n_topics   = len([t for t in set(topics) if t != -1])

    print(f"\nTotal documents: {total:,}")
    print(f"Topics found:    {n_topics}")
    print(f"Outliers (topic -1): {n_outliers:,} ({n_outliers / total:.1%})")

    counts = Counter(topics)
    sorted_topics = sorted(
        [(tid, cnt) for tid, cnt in counts.items() if tid != -1],
        key=lambda x: x[1],
        reverse=True,
    )

    print(f"\nTop {top_n} topics by size:")
    for tid, cnt in sorted_topics[:top_n]:
        print(f"  Topic {tid:3d} | {cnt:6,} docs | {label_map.get(tid, '')}")

    print(f"\nLok Sabha distribution for top 10 topics:")
    for tid, _ in sorted_topics[:10]:
        ls_counts: Counter[str] = Counter(
            chunk["metadata"]["lok_sabha_number"]
            for chunk, t in zip(chunks, topics)
            if t == tid
        )
        ls_str = "  ".join(
            f"LS{ls}: {cnt:,}" for ls, cnt in sorted(ls_counts.items())
        )
        print(f"  Topic {tid:3d} ({label_map.get(tid, '')}):")
        print(f"    {ls_str}")


def main() -> None:
    """Run full topic pipeline: embed → cluster → label → write outputs."""
    if CHUNKS_OUT.exists():
        print(f"Output already exists: {CHUNKS_OUT}")
        print("Delete it to rerun.")
        sys.exit(0)

    if not CHUNKS_IN.exists():
        print(f"ERROR: {CHUNKS_IN} not found — run chunk_structure.py first.")
        sys.exit(1)

    print(f"Reading {CHUNKS_IN}...")
    chunks = load_chunks(CHUNKS_IN)
    print(f"Loaded {len(chunks):,} chunks")

    ids      = [c["id"] for c in chunks]
    subjects = [c["metadata"]["title"] for c in chunks]

    # ── Step 1: embed (cached) ────────────────────────────────────────────────
    embeddings = encode_subjects(subjects, ids)

    # ── Step 2: cluster ───────────────────────────────────────────────────────
    topics, topic_model = fit_bertopic(subjects, embeddings)

    # ── Step 3: labels ────────────────────────────────────────────────────────
    label_map = build_label_map(topic_model)

    # ── Step 4: save topic assignments ───────────────────────────────────────
    TOPIC_DIR.mkdir(parents=True, exist_ok=True)
    assignments = {
        chunk_id: {
            "topic_id":    int(tid),
            "topic_label": label_map.get(tid, "uncategorised"),
        }
        for chunk_id, tid in zip(ids, topics)
    }
    ASSIGNMENTS_PATH.write_text(json.dumps(assignments, ensure_ascii=False))
    print(f"Topic assignments saved → {ASSIGNMENTS_PATH}")

    # ── Step 5: save model ────────────────────────────────────────────────────
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    topic_model.save(str(MODEL_DIR), serialization="safetensors", save_ctfidf=False)
    print(f"BERTopic model saved → {MODEL_DIR}/")

    # ── Step 6: visualisation ─────────────────────────────────────────────────
    VIZ_DIR.mkdir(parents=True, exist_ok=True)
    fig = topic_model.visualize_topics()
    fig.write_html(str(VIZ_PATH))
    print(f"Topic map saved → {VIZ_PATH}")

    # ── Step 7: write enriched JSONL ──────────────────────────────────────────
    print(f"\nWriting {CHUNKS_OUT}...")
    CHUNKS_OUT.parent.mkdir(parents=True, exist_ok=True)
    with CHUNKS_OUT.open("w", encoding="utf-8") as f:
        for chunk, tid in zip(chunks, topics):
            chunk["metadata"]["topic_id"]    = int(tid)
            chunk["metadata"]["topic_label"] = label_map.get(tid, "uncategorised")
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")
    print(f"Wrote {len(chunks):,} records → {CHUNKS_OUT}")

    # ── Step 8: summary ───────────────────────────────────────────────────────
    print_summary(topics, topic_model, chunks, label_map)


if __name__ == "__main__":
    main()
