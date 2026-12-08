import json
from pathlib import Path
from retrieval import rank_memories

# Fixed, synthetic smoke-test queries; not an independent or representative benchmark.
QUERIES = [
    ("SQLite persistent storage", 1), ("network acknowledgments", 2),
    ("source provenance timestamp", 3), ("rank documents cosine", 4),
    ("REST endpoints", 5), ("battery sensor telemetry", 6),
    ("regression tests", 7), ("continuous integration", 8),
    ("concurrent PostgreSQL writes", 9), ("compression retrieval accuracy", 10),
    ("heart electrodes", 11), ("parameterized SQL", 12),
    ("information survives restarts", 1), ("find origin of evidence", 3),
    ("reduce storage size", 10), ("code failures after changes", 7),
]


def evaluate():
    memories = json.loads(Path(__file__).with_name("data").joinpath("sample_memories.json").read_text(encoding="utf-8"))
    for method in ("keyword", "tfidf"):
        hits = 0
        reciprocal_rank = 0.0
        for query, expected in QUERIES:
            ids = [m["id"] for m in rank_memories(query, memories, 3, method)]
            if expected in ids:
                hits += 1
                reciprocal_rank += 1 / (ids.index(expected) + 1)
        print(f"{method:8} Hit@3: {hits}/{len(QUERIES)} ({hits / len(QUERIES):.1%}) | MRR@3: {reciprocal_rank / len(QUERIES):.3f}")


if __name__ == "__main__":
    evaluate()
