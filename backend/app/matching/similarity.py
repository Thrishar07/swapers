"""Pure-Python lexical & TF-IDF similarity engine for Phase 2 matching (no heavy ML deps)."""

import math
import re
from collections import Counter

STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from", "has",
        "have", "i", "in", "into", "is", "it", "my", "no", "not", "of", "on", "or",
        "our", "so", "that", "the", "this", "to", "up", "use", "used", "very", "was",
        "want", "wanted", "with", "your", "any", "looking", "good", "like", "new",
    }
)

TOKEN_RE = re.compile(r"[a-z0-9]+")


def _light_stem(token: str) -> str:
    """Tiny suffix normalizer so 'headphones' ~ 'headphone', 'bicycles' ~ 'bicycle'."""
    if len(token) > 5 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 4 and token.endswith("es") and token[-3] in "sxzho":
        return token[:-2]
    if len(token) > 4 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    if len(token) > 6 and token.endswith("ing"):
        return token[:-3]
    return token


def tokenize(text: str) -> list[str]:
    if not text:
        return []
    raw = TOKEN_RE.findall(text.lower())
    return [_light_stem(tok) for tok in raw if len(tok) >= 2 and tok not in STOPWORDS]


class TfidfCorpus:
    """Lightweight in-memory TF-IDF vectorizer + cosine similarity helper."""

    def __init__(self, documents: list[str]) -> None:
        self.num_docs = max(1, len(documents))
        doc_freq: Counter[str] = Counter()
        for doc in documents:
            for term in set(tokenize(doc)):
                doc_freq[term] += 1
        # Smoothed IDF prevents zero division and keeps tiny catalogs sensible
        self.idf: dict[str, float] = {
            term: math.log((1.0 + self.num_docs) / (1.0 + df)) + 1.0
            for term, df in doc_freq.items()
        }

    def vectorize(self, text: str) -> dict[str, float]:
        tokens = tokenize(text)
        if not tokens:
            return {}
        counts = Counter(tokens)
        total = len(tokens)
        default_idf = math.log(1.0 + self.num_docs) + 1.0
        return {
            term: (freq / total) * self.idf.get(term, default_idf)
            for term, freq in counts.items()
        }

    @staticmethod
    def cosine(vec_a: dict[str, float], vec_b: dict[str, float]) -> float:
        if not vec_a or not vec_b:
            return 0.0
        if len(vec_a) > len(vec_b):
            vec_a, vec_b = vec_b, vec_a
        dot = sum(val * vec_b.get(term, 0.0) for term, val in vec_a.items())
        norm_a = math.sqrt(sum(v * v for v in vec_a.values()))
        norm_b = math.sqrt(sum(v * v for v in vec_b.values()))
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        return dot / (norm_a * norm_b)

    def similarity(self, listing_title: str, listing_body: str, want_title: str, want_body: str) -> float:
        """
        Blend corpus TF-IDF cosine similarity with direct lexical want-token coverage
        so concise wanted titles (e.g., 'Wireless Headphones') match full item descriptions.
        """
        doc_vec = self.vectorize(f"{listing_title} {listing_title} {listing_body}")
        want_vec = self.vectorize(f"{want_title} {want_title} {want_body}")
        tfidf_sim = self.cosine(doc_vec, want_vec)

        listing_tokens = set(tokenize(f"{listing_title} {listing_body}"))
        want_tokens = set(tokenize(want_title))
        if want_tokens:
            coverage = len(listing_tokens & want_tokens) / len(want_tokens)
        else:
            coverage = 0.0

        # Exact normalized phrase containment bonus (e.g., 'bicycle' inside title)
        l_norm = f"{listing_title} {listing_body}".lower()
        w_norm = want_title.strip().lower()
        phrase_bonus = 0.15 if (w_norm and len(w_norm) >= 3 and w_norm in l_norm) else 0.0

        blended = max(tfidf_sim, 0.55 * tfidf_sim + 0.45 * coverage) + phrase_bonus
        return round(min(1.0, max(0.0, blended)), 4)
