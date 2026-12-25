"""Collaborative Filtering engine: Item-Item Cosine (shrinkage) + TruncatedSVD latent factors."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize


class CollaborativeModel:
    """Memory-efficient Collaborative Filtering combining Item-Item neighborhoods and SVD factors."""

    def __init__(
        self,
        item_isbns: list[str],
        user_ids: list[int],
        global_mean: float,
        item_bias: np.ndarray,
        user_bias: np.ndarray,
        item_factors: np.ndarray,
        user_factors: np.ndarray,
        item_nbr_indices: np.ndarray,
        item_nbr_sims: np.ndarray,
        user_rated_indptr: np.ndarray,
        user_rated_indices: np.ndarray,
        user_rated_values: np.ndarray,
    ) -> None:
        self.item_isbns = item_isbns
        self.isbn_to_idx = {isbn: i for i, isbn in enumerate(item_isbns)}
        self.user_ids = user_ids
        self.user_to_idx = {int(uid): i for i, uid in enumerate(user_ids)}

        self.global_mean = float(global_mean)
        self.item_bias = item_bias.astype(np.float32)
        self.user_bias = user_bias.astype(np.float32)
        self.item_factors = item_factors.astype(np.float32)
        self.user_factors = user_factors.astype(np.float32)

        self.item_nbr_indices = item_nbr_indices.astype(np.int32)
        self.item_nbr_sims = item_nbr_sims.astype(np.float32)

        # Compact CSR arrays storing known explicit ratings per Kaggle user
        self.user_rated_indptr = user_rated_indptr.astype(np.int32)
        self.user_rated_indices = user_rated_indices.astype(np.int32)
        self.user_rated_values = user_rated_values.astype(np.float32)

    @classmethod
    def fit(
        cls,
        explicit_ratings_df: pd.DataFrame,
        min_book_ratings: int = 5,
        min_user_ratings: int = 3,
        n_factors: int = 64,
        top_k_neighbors: int = 40,
        shrinkage: float = 10.0,
        batch_size: int = 200,
    ) -> "CollaborativeModel":
        """Fit Bias + Item-Item Cosine + TruncatedSVD strictly on provided explicit training ratings."""
        df = explicit_ratings_df[explicit_ratings_df["rating"] > 0].copy()

        # Iterative core filtering to guarantee dense active collaborative subspace
        for _ in range(2):
            b_counts = df["isbn"].value_counts()
            valid_b = b_counts[b_counts >= min_book_ratings].index
            df = df[df["isbn"].isin(valid_b)]
            u_counts = df["user_id"].value_counts()
            valid_u = u_counts[u_counts >= min_user_ratings].index
            df = df[df["user_id"].isin(valid_u)]

        df = df.reset_index(drop=True)
        item_isbns = sorted(df["isbn"].unique().tolist())
        user_ids = sorted(df["user_id"].astype(int).unique().tolist())
        isbn_to_idx = {isbn: i for i, isbn in enumerate(item_isbns)}
        user_to_idx = {uid: i for i, uid in enumerate(user_ids)}

        u_idx = df["user_id"].astype(int).map(user_to_idx).to_numpy(dtype=np.int32)
        i_idx = df["isbn"].map(isbn_to_idx).to_numpy(dtype=np.int32)
        vals = df["rating"].to_numpy(dtype=np.float32)

        n_users = len(user_ids)
        n_items = len(item_isbns)
        global_mean = float(vals.mean()) if len(vals) > 0 else 7.5

        # Compute regularized item & user baseline biases (alternating ridge steps)
        item_bias = np.zeros(n_items, dtype=np.float64)
        user_bias = np.zeros(n_users, dtype=np.float64)
        item_counts = np.bincount(i_idx, minlength=n_items).astype(np.float64)
        user_counts = np.bincount(u_idx, minlength=n_users).astype(np.float64)

        for _ in range(4):
            item_res_sum = np.bincount(
                i_idx, weights=(vals - global_mean - user_bias[u_idx]), minlength=n_items
            )
            item_bias = item_res_sum / (item_counts + 10.0)
            user_res_sum = np.bincount(
                u_idx, weights=(vals - global_mean - item_bias[i_idx]), minlength=n_users
            )
            user_bias = user_res_sum / (user_counts + 5.0)

        residuals = (vals - global_mean - user_bias[u_idx] - item_bias[i_idx]).astype(np.float32)

        rating_csr = sparse.csr_matrix(
            (vals, (u_idx, i_idx)), shape=(n_users, n_items), dtype=np.float32
        )
        res_csr = sparse.csr_matrix(
            (residuals, (u_idx, i_idx)), shape=(n_users, n_items), dtype=np.float32
        )

        # Latent factors via TruncatedSVD on baseline-centered residuals
        k_eff = max(2, min(n_factors, min(n_users, n_items) - 1))
        svd = TruncatedSVD(n_components=k_eff, n_iter=7, random_state=42)
        u_raw = svd.fit_transform(res_csr)  # U * Sigma
        sigma = np.maximum(svd.singular_values_, 1e-6)
        sqrt_sigma = np.sqrt(sigma)
        user_factors = (u_raw / sqrt_sigma[None, :]).astype(np.float32)
        item_factors = (svd.components_.T * sqrt_sigma[None, :]).astype(np.float32)

        # Item-Item Cosine Similarity with co-rating shrinkage weighting
        # Use slight mean offset so items rated uniformly well also carry positive co-rating signal
        item_signal = (vals - global_mean - user_bias[u_idx] + 0.5 * item_bias[i_idx]).astype(np.float32)
        item_user_mat = sparse.csr_matrix(
            (item_signal, (i_idx, u_idx)), shape=(n_items, n_users), dtype=np.float32
        )
        item_norm = normalize(item_user_mat, norm="l2", axis=1).tocsr()
        item_bin = sparse.csr_matrix(
            (np.ones(len(vals), dtype=np.float32), (i_idx, u_idx)),
            shape=(n_items, n_users),
            dtype=np.float32,
        )

        k_nbr = min(top_k_neighbors, max(1, n_items - 1))
        item_nbr_indices = np.full((n_items, k_nbr), -1, dtype=np.int32)
        item_nbr_sims = np.zeros((n_items, k_nbr), dtype=np.float32)

        item_norm_T = item_norm.T.tocsc()
        item_bin_T = item_bin.T.tocsc()

        for start in range(0, n_items, batch_size):
            end = min(start + batch_size, n_items)
            cos_block = (item_norm[start:end] @ item_norm_T).toarray()
            co_block = (item_bin[start:end] @ item_bin_T).toarray()
            shrunk = cos_block * (co_block / (co_block + shrinkage))
            for r in range(end - start):
                item_pos = start + r
                row_s = shrunk[r]
                row_s[item_pos] = -1.0
                top_pos = np.argpartition(row_s, -k_nbr)[-k_nbr:]
                top_pos = top_pos[np.argsort(row_s[top_pos])[::-1]]
                valid = [int(x) for x in top_pos if x != item_pos and row_s[x] > 0.01][:k_nbr]
                if valid:
                    item_nbr_indices[item_pos, : len(valid)] = valid
                    item_nbr_sims[item_pos, : len(valid)] = row_s[valid]

        return cls(
            item_isbns=item_isbns,
            user_ids=user_ids,
            global_mean=global_mean,
            item_bias=item_bias.astype(np.float32),
            user_bias=user_bias.astype(np.float32),
            item_factors=item_factors,
            user_factors=user_factors,
            item_nbr_indices=item_nbr_indices,
            item_nbr_sims=item_nbr_sims,
            user_rated_indptr=rating_csr.indptr,
            user_rated_indices=rating_csr.indices,
            user_rated_values=rating_csr.data,
        )

    def save(self, models_dir: Path) -> None:
        models_dir.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(
            models_dir / "cf_artifacts.npz",
            global_mean=np.array([self.global_mean], dtype=np.float32),
            item_bias=self.item_bias,
            user_bias=self.user_bias,
            item_factors=self.item_factors,
            user_factors=self.user_factors,
            item_nbr_indices=self.item_nbr_indices,
            item_nbr_sims=self.item_nbr_sims,
            user_rated_indptr=self.user_rated_indptr,
            user_rated_indices=self.user_rated_indices,
            user_rated_values=self.user_rated_values,
        )
        (models_dir / "cf_index.json").write_text(
            json.dumps(
                {
                    "item_isbns": self.item_isbns,
                    "user_ids": self.user_ids,
                }
            ),
            encoding="utf-8",
        )

    @classmethod
    def load(cls, models_dir: Path) -> "CollaborativeModel":
        data = np.load(models_dir / "cf_artifacts.npz")
        meta = json.loads((models_dir / "cf_index.json").read_text(encoding="utf-8"))
        return cls(
            item_isbns=meta["item_isbns"],
            user_ids=meta["user_ids"],
            global_mean=float(data["global_mean"][0]),
            item_bias=data["item_bias"],
            user_bias=data["user_bias"],
            item_factors=data["item_factors"],
            user_factors=data["user_factors"],
            item_nbr_indices=data["item_nbr_indices"],
            item_nbr_sims=data["item_nbr_sims"],
            user_rated_indptr=data["user_rated_indptr"],
            user_rated_indices=data["user_rated_indices"],
            user_rated_values=data["user_rated_values"],
        )

    def get_kaggle_user_ratings(self, user_id: int) -> dict[str, float]:
        """Return known explicit training ratings {isbn: rating} for a Kaggle User-ID."""
        u_pos = self.user_to_idx.get(int(user_id))
        if u_pos is None:
            return {}
        start = self.user_rated_indptr[u_pos]
        end = self.user_rated_indptr[u_pos + 1]
        return {
            self.item_isbns[int(i)]: float(v)
            for i, v in zip(self.user_rated_indices[start:end], self.user_rated_values[start:end])
        }

    def _fold_in_user(self, user_ratings: dict[str, float], reg: float = 12.0) -> tuple[float, np.ndarray]:
        """Compute bias and ridge-folded SVD latent vector for arbitrary live/new user ratings."""
        rated_pairs = [
            (self.isbn_to_idx[isbn.strip().upper()], float(r))
            for isbn, r in user_ratings.items()
            if isbn.strip().upper() in self.isbn_to_idx and r > 0
        ]
        if not rated_pairs:
            return 0.0, np.zeros(self.item_factors.shape[1], dtype=np.float32)

        idxs = np.array([p[0] for p in rated_pairs], dtype=np.int32)
        ratings = np.array([p[1] for p in rated_pairs], dtype=np.float32)
        u_bias = float(np.sum(ratings - self.global_mean - self.item_bias[idxs]) / (len(idxs) + 5.0))
        residuals = ratings - self.global_mean - u_bias - self.item_bias[idxs]

        v_sub = self.item_factors[idxs]  # (m, k)
        k = v_sub.shape[1]
        a_mat = v_sub.T @ v_sub + reg * np.eye(k, dtype=np.float32)
        b_vec = v_sub.T @ residuals
        u_vec = np.linalg.solve(a_mat, b_vec).astype(np.float32)
        return u_bias, u_vec

    def predict_rating(self, user_ratings: dict[str, float], target_isbn: str, kaggle_user_id: int | None = None) -> float:
        """Predict explicit 1-10 rating combining SVD latent factor prediction and Item-Item neighbor signal."""
        isbn_u = target_isbn.strip().upper()
        if isbn_u not in self.isbn_to_idx:
            return self.global_mean

        t_idx = self.isbn_to_idx[isbn_u]
        if kaggle_user_id is not None and int(kaggle_user_id) in self.user_to_idx:
            u_pos = self.user_to_idx[int(kaggle_user_id)]
            u_bias = float(self.user_bias[u_pos])
            u_vec = self.user_factors[u_pos]
            if not user_ratings:
                user_ratings = self.get_kaggle_user_ratings(kaggle_user_id)
        else:
            u_bias, u_vec = self._fold_in_user(user_ratings)

        svd_pred = self.global_mean + u_bias + float(self.item_bias[t_idx]) + float(u_vec @ self.item_factors[t_idx])

        # Local Item-Item CF adjustment from user's rated items that appear in target's neighborhood
        nbr_idxs = self.item_nbr_indices[t_idx]
        nbr_sims = self.item_nbr_sims[t_idx]
        num = 0.0
        den = 0.0
        for n_idx, sim in zip(nbr_idxs, nbr_sims):
            if n_idx < 0 or sim <= 0:
                continue
            n_isbn = self.item_isbns[int(n_idx)]
            if n_isbn in user_ratings and user_ratings[n_isbn] > 0:
                r_ni = float(user_ratings[n_isbn])
                base_ni = self.global_mean + u_bias + float(self.item_bias[n_idx])
                num += float(sim) * (r_ni - base_ni)
                den += abs(float(sim))

        if den > 0:
            item_pred = self.global_mean + u_bias + float(self.item_bias[t_idx]) + (num / den)
            pred = 0.55 * item_pred + 0.45 * svd_pred
        else:
            pred = svd_pred

        return float(np.clip(pred, 1.0, 10.0))

    def recommend(
        self,
        user_ratings: dict[str, float] | None = None,
        kaggle_user_id: int | None = None,
        exclude_isbns: set[str] | None = None,
        top_n: int = 80,
    ) -> list[dict[str, object]]:
        """Generate personalized CF recommendations with predicted score, confidence, and anchor item."""
        ratings_map = {k.strip().upper(): float(v) for k, v in (user_ratings or {}).items() if v > 0}
        if kaggle_user_id is not None and int(kaggle_user_id) in self.user_to_idx and not ratings_map:
            ratings_map = self.get_kaggle_user_ratings(int(kaggle_user_id))

        if not ratings_map and (kaggle_user_id is None or int(kaggle_user_id) not in self.user_to_idx):
            return []

        exclude = {x.strip().upper() for x in (exclude_isbns or set())} | set(ratings_map.keys())

        if kaggle_user_id is not None and int(kaggle_user_id) in self.user_to_idx and len(ratings_map) == len(self.get_kaggle_user_ratings(int(kaggle_user_id))):
            u_pos = self.user_to_idx[int(kaggle_user_id)]
            u_bias = float(self.user_bias[u_pos])
            u_vec = self.user_factors[u_pos]
        else:
            u_bias, u_vec = self._fold_in_user(ratings_map)

        # SVD predicted ratings across all CF items
        svd_scores = self.global_mean + u_bias + self.item_bias + (self.item_factors @ u_vec)

        # Item-Item CF accumulation from user's rated books -> their Top-K neighbors
        n_items = len(self.item_isbns)
        item_num = np.zeros(n_items, dtype=np.float32)
        item_den = np.zeros(n_items, dtype=np.float32)
        best_anchor_idx = np.full(n_items, -1, dtype=np.int32)
        best_anchor_contrib = np.zeros(n_items, dtype=np.float32)

        for isbn_u, r_val in ratings_map.items():
            if isbn_u not in self.isbn_to_idx:
                continue
            src_idx = self.isbn_to_idx[isbn_u]
            user_pref = r_val - (self.global_mean + u_bias + float(self.item_bias[src_idx]))
            # Reward positively rated items for discovery; keep negative adjustments mild
            nbrs = self.item_nbr_indices[src_idx]
            sims = self.item_nbr_sims[src_idx]
            for cand_idx, sim in zip(nbrs, sims):
                if cand_idx < 0 or sim <= 0:
                    continue
                contrib = float(sim) * (r_val - 5.5)
                item_num[cand_idx] += float(sim) * user_pref
                item_den[cand_idx] += abs(float(sim))
                if contrib > best_anchor_contrib[cand_idx]:
                    best_anchor_contrib[cand_idx] = contrib
                    best_anchor_idx[cand_idx] = src_idx

        has_nbr = item_den > 0
        item_pred = svd_scores.copy()
        item_pred[has_nbr] = (
            self.global_mean + u_bias + self.item_bias[has_nbr] + (item_num[has_nbr] / item_den[has_nbr])
        )

        # Combined CF score: neighborhood support + SVD latent score + confidence bonus for multi-neighbor consensus
        support_bonus = 0.35 * np.tanh(item_den / 0.8)
        blended_score = np.where(has_nbr, 0.55 * item_pred + 0.45 * svd_scores, svd_scores) + support_bonus

        for ex in exclude:
            if ex in self.isbn_to_idx:
                blended_score[self.isbn_to_idx[ex]] = -1e6

        k = min(top_n, n_items)
        top_pos = np.argpartition(blended_score, -k)[-k:]
        top_pos = top_pos[np.argsort(blended_score[top_pos])[::-1]]

        results: list[dict[str, object]] = []
        for idx in top_pos:
            if blended_score[idx] <= -1e5:
                continue
            a_idx = int(best_anchor_idx[idx])
            anchor_isbn = self.item_isbns[a_idx] if a_idx >= 0 else None
            pred_r = float(np.clip(0.55 * item_pred[idx] + 0.45 * svd_scores[idx] if has_nbr[idx] else svd_scores[idx], 1.0, 10.0))
            results.append(
                {
                    "isbn": self.item_isbns[int(idx)],
                    "cf_score": float(blended_score[idx]),
                    "predicted_rating": round(pred_r, 3),
                    "neighbor_support": float(item_den[idx]),
                    "anchor_isbn": anchor_isbn,
                }
            )
        return results
