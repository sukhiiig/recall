import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def rank_memories(query, memories, k=3, method="tfidf"):
    """Return the top k positive-scoring memories with original provenance."""
    if not query.strip() or not memories or k < 1:
        return []
    if method == "keyword":
        words = set(re.findall(r"\w+", query.lower()))
        scores = [len(words & set(re.findall(r"\w+", m["content"].lower())))
                  for m in memories]
    elif method == "tfidf":
        vectorizer = TfidfVectorizer(stop_words="english", token_pattern=r"(?u)\b\w+\b")
        try:
            vectors = vectorizer.fit_transform([m["content"] for m in memories])
        except ValueError as exc:
            if "empty vocabulary" in str(exc):
                return []
            raise
        query_vector = vectorizer.transform([query])
        scores = cosine_similarity(query_vector, vectors)[0]
    else:
        raise ValueError("Unknown retrieval method.")
    ranked = sorted(zip(memories, scores), key=lambda pair: (-pair[1], pair[0]["id"]))
    return [dict(memory, score=round(float(score), 6))
            for memory, score in ranked if score > 0][:k]
