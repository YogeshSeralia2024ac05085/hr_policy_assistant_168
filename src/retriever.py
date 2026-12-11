import json
import re
from typing import List, Dict, Any
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


class PolicyRetriever:
    """Hybrid TF-IDF + keyword/section retriever over the structured Employee Handbook."""

    def __init__(self, handbook_path: str = "data/employee_handbook.json"):
        with open(handbook_path, "r", encoding="utf-8") as f:
            self.handbook = json.load(f)
        self.sections: List[Dict[str, Any]] = self.handbook["sections"]
        self.corpus = [
            f"{s['section_id']} {s['category']} {s['title']} {s['content']}"
            for s in self.sections
        ]
        self.vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        self.tfidf_matrix = self.vectorizer.fit_transform(self.corpus)

    def retrieve(self, query: str, category_filter: str = None, top_k: int = 2) -> List[Dict[str, Any]]:
        # Direct section ID lookup (e.g., "Section 2.1")
        sec_match = re.search(r"section\s*(\d+\.\d+)", query.lower())
        if sec_match:
            target_id = f"Section {sec_match.group(1)}"
            for sec in self.sections:
                if sec["section_id"].lower() == target_id.lower():
                    return [{**sec, "score": 1.0}]

        q_vec = self.vectorizer.transform([query])
        scores = cosine_similarity(q_vec, self.tfidf_matrix).flatten()

        ranked = []
        for idx, score in enumerate(scores):
            sec = self.sections[idx]
            if category_filter and sec["category"].lower() != category_filter.lower():
                continue
            # Boost exact keyword overlap in title
            title_tokens = set(sec["title"].lower().split())
            query_tokens = set(re.findall(r"\w+", query.lower()))
            overlap_boost = 0.15 * len(title_tokens.intersection(query_tokens))
            total_score = float(score) + overlap_boost
            ranked.append({**sec, "score": round(total_score, 4)})

        ranked.sort(key=lambda x: x["score"], reverse=True)
        return ranked[:top_k]
