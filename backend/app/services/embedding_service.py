from __future__ import annotations

import logging
import numpy as np
from sklearn.feature_extraction.text import HashingVectorizer, TfidfVectorizer
from app.core.config import Settings

logger = logging.getLogger(__name__)


class EmbeddingService:
    """Lightweight local text similarity service using TF-IDF / hashing by default.

    An optional sentence-transformers backend exists behind EMBEDDING_PROVIDER=sentence-transformers,
    but is off by default to stay low-memory on free hosting.
    """

    def __init__(self, settings: Settings):
        self.settings = settings
        self.provider = settings.embedding_provider
        self.model_name = settings.embedding_model
        self._model = None
        self._fallback = HashingVectorizer(
            n_features=1024,
            alternate_sign=False,
            norm="l2",
            ngram_range=(1, 2),
            stop_words="english",
        )
        if self.provider == "sentence-transformers":
            try:
                from sentence_transformers import SentenceTransformer  # type: ignore
                self._model = SentenceTransformer(self.model_name)
            except Exception as exc:
                logger.warning("SentenceTransformer unavailable; using lightweight local vectors: %s", exc)

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if self._model is not None:
            vectors = self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
            return vectors.astype(float).tolist()
        matrix = self._fallback.transform(texts)
        return matrix.toarray().astype(float).tolist()

    def embed_text(self, text: str) -> list[float]:
        return self.embed_texts([text])[0]

    def pairwise_tfidf_similarity(self, queries: list[str], corpus: list[str]) -> np.ndarray:
        """Compute exact TF-IDF cosine similarity matrix of shape (len(queries), len(corpus))."""
        if not queries or not corpus:
            return np.zeros((len(queries), len(corpus)), dtype=float)
        if self._model is not None:
            q_vecs = np.array(self.embed_texts(queries), dtype=float)
            c_vecs = np.array(self.embed_texts(corpus), dtype=float)
            return np.clip(q_vecs @ c_vecs.T, 0.0, 1.0)
        combined = [t if t and t.strip() else " " for t in (queries + corpus)]
        try:
            vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True, min_df=1)
            mat = vec.fit_transform(combined)
        except ValueError:
            # Fallback if all tokens are stopwords
            vec = TfidfVectorizer(ngram_range=(1, 1), min_df=1)
            try:
                mat = vec.fit_transform(combined)
            except ValueError:
                return np.zeros((len(queries), len(corpus)), dtype=float)
        q_mat = mat[: len(queries)]
        c_mat = mat[len(queries) :]
        return np.clip((q_mat @ c_mat.T).toarray(), 0.0, 1.0)


def cosine_similarity(a: list[float], b: list[float]) -> float:
    va = np.array(a, dtype=float)
    vb = np.array(b, dtype=float)
    denominator = np.linalg.norm(va) * np.linalg.norm(vb)
    if denominator == 0:
        return 0.0
    return float(np.dot(va, vb) / denominator)


def tfidf_cosine(text_a: str, text_b: str) -> float:
    if not text_a.strip() or not text_b.strip():
        return 0.0
    try:
        vec = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True, min_df=1)
        mat = vec.fit_transform([text_a, text_b])
        return float(np.clip((mat[0] @ mat[1].T).toarray()[0, 0], 0.0, 1.0))
    except ValueError:
        return 0.0
