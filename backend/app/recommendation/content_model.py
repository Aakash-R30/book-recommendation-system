"""Content-based filtering using TF-IDF vectorization over cleaned book metadata."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize


class ContentBasedModel:
    """TF-IDF + Cosine Similarity content recommender over the full book catalog."""

    def __init__(
        self,
        vectorizer: TfidfVectorizer,
        tfidf_matrix: sparse.csr_matrix,
        isbns: list[str],
        isbn_to_idx: dict[str, int],
        precomputed_isbns: list[str],
        precomputed_indices: np.ndarray,
        precomputed_scores: np.ndarray,
    ) -> None:
        self.vectorizer = vectorizer
        self.tfidf_matrix = tfidf_matrix
        self.isbns = isbns
        self.isbn_to_idx = isbn_to_idx
        self.precomputed_isbns = precomputed_isbns
        self.precomputed_map = {isbn: i for i, isbn in enumerate(precomputed_isbns)}
        self.precomputed_indices = precomputed_indices
        self.precomputed_scores = precomputed_scores

    @classmethod
    def fit(
        cls,
        isbns: list[str],
        book_soups: list[str],
        precompute_mask: np.ndarray,
        precompute_top_k: int = 30,
        max_features: int = 45000,
        batch_size: int = 100,
    ) -> "ContentBasedModel":
        """Fit TF-IDF across all books and precompute Top-K neighbors for popular/active subset."""
        vectorizer = TfidfVectorizer(
            max_features=max_features,
            ngram_range=(1, 2),
            min_df=2,
            stop_words="english",
            sublinear_tf=True,
            dtype=np.float32,
        )
        raw_mat = vectorizer.fit_transform(book_soups)
        tfidf_matrix = normalize(raw_mat, norm="l2", axis=1).astype(np.float32).tocsr()

        isbn_to_idx = {isbn: idx for idx, isbn in enumerate(isbns)}

        pre_indices_list = np.flatnonzero(precompute_mask)
        precomputed_isbns = [isbns[i] for i in pre_indices_list]
        n_pre = len(pre_indices_list)
        k_eff = min(precompute_top_k + 1, len(isbns))

        pre_nbr_idx = np.full((n_pre, precompute_top_k), -1, dtype=np.int32)
        pre_nbr_scores = np.zeros((n_pre, precompute_top_k), dtype=np.float32)

        tfidf_T = tfidf_matrix.T.tocsc()
        for start in range(0, n_pre, batch_size):
            end = min(start + batch_size, n_pre)
            batch_rows = pre_indices_list[start:end]
            sim_dense = (tfidf_matrix[batch_rows] @ tfidf_T).toarray()
            for row_offset, orig_idx in enumerate(batch_rows):
                row_sims = sim_dense[row_offset]
                row_sims[orig_idx] = -1.0  # exclude self
                top_pos = np.argpartition(row_sims, -k_eff)[-k_eff:]
                top_pos = top_pos[np.argsort(row_sims[top_pos])[::-1]]
                filtered = [int(idx) for idx in top_pos if idx != orig_idx and row_sims[idx] > 0][:precompute_top_k]
                if filtered:
                    pre_nbr_idx[start + row_offset, : len(filtered)] = filtered
                    pre_nbr_scores[start + row_offset, : len(filtered)] = row_sims[filtered]

        return cls(
            vectorizer=vectorizer,
            tfidf_matrix=tfidf_matrix,
            isbns=isbns,
            isbn_to_idx=isbn_to_idx,
            precomputed_isbns=precomputed_isbns,
            precomputed_indices=pre_nbr_idx,
            precomputed_scores=pre_nbr_scores,
        )

    def save(self, models_dir: Path) -> None:
        models_dir.mkdir(parents=True, exist_ok=True)
        sparse.save_npz(models_dir / "content_tfidf.npz", self.tfidf_matrix)
        joblib.dump(self.vectorizer, models_dir / "content_vectorizer.joblib", compress=3)
        np.savez_compressed(
            models_dir / "content_neighbors.npz",
            precomputed_indices=self.precomputed_indices,
            precomputed_scores=self.precomputed_scores,
        )
        (models_dir / "content_index.json").write_text(
            json.dumps(
                {
                    "isbns": self.isbns,
                    "precomputed_isbns": self.precomputed_isbns,
                }
            ),
            encoding="utf-8",
        )

    @classmethod
    def load(cls, models_dir: Path) -> "ContentBasedModel":
        tfidf_matrix = sparse.load_npz(models_dir / "content_tfidf.npz").tocsr()
        vectorizer = joblib.load(models_dir / "content_vectorizer.joblib")
        nbr = np.load(models_dir / "content_neighbors.npz")
        meta = json.loads((models_dir / "content_index.json").read_text(encoding="utf-8"))
        isbns = meta["isbns"]
        isbn_to_idx = {isbn: i for i, isbn in enumerate(isbns)}
        return cls(
            vectorizer=vectorizer,
            tfidf_matrix=tfidf_matrix,
            isbns=isbns,
            isbn_to_idx=isbn_to_idx,
            precomputed_isbns=meta["precomputed_isbns"],
            precomputed_indices=nbr["precomputed_indices"],
            precomputed_scores=nbr["precomputed_scores"],
        )

    def similar_to_isbn(self, isbn: str, top_n: int = 40) -> list[tuple[str, float]]:
        """Return (isbn, cosine_similarity) pairs for books most similar to the given ISBN."""
        isbn_u = isbn.strip().upper()
        if isbn_u not in self.isbn_to_idx:
            return []

        if isbn_u in self.precomputed_map and top_n <= self.precomputed_indices.shape[1]:
            p_idx = self.precomputed_map[isbn_u]
            idxs = self.precomputed_indices[p_idx]
            scores = self.precomputed_scores[p_idx]
            valid = idxs >= 0
            return [
                (self.isbns[int(i)], float(s))
                for i, s in zip(idxs[valid][:top_n], scores[valid][:top_n])
            ]

        q_idx = self.isbn_to_idx[isbn_u]
        q_vec = self.tfidf_matrix[q_idx]
        sims = (self.tfidf_matrix @ q_vec.T).toarray().ravel()
        sims[q_idx] = -1.0
        k = min(top_n, len(sims) - 1)
        if k <= 0:
            return []
        top_pos = np.argpartition(sims, -k)[-k:]
        top_pos = top_pos[np.argsort(sims[top_pos])[::-1]]
        return [(self.isbns[int(i)], float(sims[i])) for i in top_pos if sims[i] > 0]

    def score_for_profile(
        self,
        seed_weights: dict[str, float],
        exclude_isbns: set[str] | None = None,
        top_n: int = 80,
    ) -> list[tuple[str, float, str | None]]:
        """Build a weighted TF-IDF user profile vector and retrieve top matching books plus best anchor."""
        exclude = {x.strip().upper() for x in (exclude_isbns or set())}
        valid_seeds = [
            (isbn.strip().upper(), float(w))
            for isbn, w in seed_weights.items()
            if isbn.strip().upper() in self.isbn_to_idx and w > 0
        ]
        if not valid_seeds:
            return []

        idxs = [self.isbn_to_idx[s] for s, _ in valid_seeds]
        weights = np.array([w for _, w in valid_seeds], dtype=np.float32)
        seed_mat = self.tfidf_matrix[idxs]
        profile = sparse.csr_matrix((weights[:, None]).T @ seed_mat.toarray(), dtype=np.float32)
        profile = normalize(profile, norm="l2", axis=1)

        sims = (self.tfidf_matrix @ profile.T).toarray().ravel()
        for ex in exclude:
            if ex in self.isbn_to_idx:
                sims[self.isbn_to_idx[ex]] = -1.0
        for s_idx in idxs:
            sims[s_idx] = -1.0

        k = min(top_n + len(exclude) + len(idxs), len(sims))
        cand_pos = np.argpartition(sims, -k)[-k:]
        cand_pos = cand_pos[np.argsort(sims[cand_pos])[::-1]]

        # Determine which seed book contributed most to each top candidate for explainability
        cand_valid = [int(i) for i in cand_pos if sims[i] > 0][:top_n]
        if not cand_valid:
            return []

        cand_seed_sims = (self.tfidf_matrix[cand_valid] @ seed_mat.T).toarray()
        best_seed_cols = np.argmax(cand_seed_sims * weights[None, :], axis=1)

        results: list[tuple[str, float, str | None]] = []
        for row_i, c_idx in enumerate(cand_valid):
            anchor_isbn = valid_seeds[int(best_seed_cols[row_i])][0]
            results.append((self.isbns[c_idx], float(sims[c_idx]), anchor_isbn))
        return results

    def score_for_text_query(self, query_text: str, top_n: int = 40) -> list[tuple[str, float]]:
        """Score books against an arbitrary onboarding interest or search phrase."""
        if not query_text.strip():
            return []
        q_vec = normalize(self.vectorizer.transform([query_text]), norm="l2", axis=1).astype(np.float32)
        if q_vec.nnz == 0:
            return []
        sims = (self.tfidf_matrix @ q_vec.T).toarray().ravel()
        k = min(top_n, len(sims))
        top_pos = np.argpartition(sims, -k)[-k:]
        top_pos = top_pos[np.argsort(sims[top_pos])[::-1]]
        return [(self.isbns[int(i)], float(sims[i])) for i in top_pos if sims[i] > 0]


def explain_content_match(source: dict[str, Any], target: dict[str, Any], similarity: float) -> str:
    """Create a factual, non-fabricated explanation comparing two book records."""
    reasons: list[str] = []
    if source.get("author") and source.get("author") == target.get("author"):
        reasons.append(f"Same author ({target['author']})")
    if (
        source.get("publisher")
        and target.get("publisher")
        and source["publisher"] == target["publisher"]
        and target["publisher"] != "Unknown Publisher"
    ):
        reasons.append(f"Same publisher ({target['publisher']})")

    src_year = source.get("year")
    tgt_year = target.get("year")
    if src_year and tgt_year and abs(int(src_year) - int(tgt_year)) <= 10:
        reasons.append(f"Similar publication era ({tgt_year})")

    src_words = {w.lower().strip(".,:;!?()[]{}\"'") for w in str(source.get("title", "")).split() if len(w) > 3}
    tgt_words = {w.lower().strip(".,:;!?()[]{}\"'") for w in str(target.get("title", "")).split() if len(w) > 3}
    overlap = sorted(src_words & tgt_words)
    if overlap:
        reasons.append(f"Shared title keywords ({', '.join(overlap[:3])})")

    if not reasons:
        reasons.append(f"High metadata TF-IDF similarity ({similarity:.2f})")
    return " • ".join(reasons)
