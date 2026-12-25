"""Leak-free offline evaluation comparing Popularity, Content-Based, Collaborative, and Hybrid engines."""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.recommendation.cf_model import CollaborativeModel
from app.recommendation.cleaning import (
    clean_books_df,
    clean_ratings_df,
    compute_popularity_metrics,
)
from app.recommendation.content_model import ContentBasedModel

RAW_DIR = PROJECT_ROOT / "data" / "raw"
MODELS_DIR = PROJECT_ROOT / "models"
DOCS_DIR = PROJECT_ROOT / "docs"


def dcg_at_k(relevances: list[int], k: int) -> float:
    return sum(rel / math.log2(idx + 2) for idx, rel in enumerate(relevances[:k]) if rel > 0)


def ndcg_at_k(ranked_isbns: list[str], relevant_set: set[str], k: int) -> float:
    rels = [1 if isbn in relevant_set else 0 for isbn in ranked_isbns[:k]]
    dcg = dcg_at_k(rels, k)
    ideal_hits = min(len(relevant_set), k)
    idcg = dcg_at_k([1] * ideal_hits, k)
    return (dcg / idcg) if idcg > 0 else 0.0


def evaluate_all(max_eval_users: int = 800, seed: int = 42) -> dict:
    t0 = time.perf_counter()
    print("[1/5] Loading and cleaning books & explicit ratings...")
    books_raw = pd.read_csv(RAW_DIR / "Books.csv", low_memory=False)
    ratings_raw = pd.read_csv(RAW_DIR / "Ratings.csv", low_memory=False)

    books_clean, _ = clean_books_df(books_raw)
    valid_isbns = set(books_clean["isbn"].tolist())
    ratings_clean, _ = clean_ratings_df(ratings_raw, valid_isbns=valid_isbns)
    explicit_df = ratings_clean[ratings_clean["rating"] > 0].copy().reset_index(drop=True)

    print("[2/5] Performing leak-free per-user train/test split (users with >=10 explicit ratings)...")
    user_counts = explicit_df.groupby("user_id").size()
    eligible_users = user_counts[user_counts >= 10].index.to_numpy()
    rng = np.random.default_rng(seed)
    eval_users = rng.choice(eligible_users, size=min(max_eval_users, len(eligible_users)), replace=False)
    eval_user_set = set(int(u) for u in eval_users)

    test_indices: list[int] = []
    for uid, grp in explicit_df[explicit_df["user_id"].isin(eval_user_set)].groupby("user_id"):
        idxs = grp.index.to_numpy()
        n_test = max(2, int(round(0.25 * len(idxs))))
        chosen = rng.choice(idxs, size=n_test, replace=False)
        test_indices.extend(chosen.tolist())

    test_mask = np.zeros(len(explicit_df), dtype=bool)
    test_mask[test_indices] = True
    test_df = explicit_df[test_mask].reset_index(drop=True)
    train_df = explicit_df[~test_mask].reset_index(drop=True)

    print(f"      Train explicit ratings: {len(train_df):,} | Test explicit ratings: {len(test_df):,}")

    print("[3/5] Fitting Popularity, Content-Based, and CF models strictly on train split...")
    train_books, train_pop_meta = compute_popularity_metrics(books_clean, train_df)
    pop_weighted_map = dict(zip(train_books["isbn"], train_books["weighted_rating"]))
    global_c = float(train_pop_meta["global_mean_C"])

    train_cf = CollaborativeModel.fit(
        explicit_ratings_df=train_df,
        min_book_ratings=5,
        min_user_ratings=3,
        n_factors=64,
        top_k_neighbors=40,
        shrinkage=10.0,
    )
    cf_item_set = set(train_cf.item_isbns)

    # Fit Content TF-IDF on metadata only (no rating leakage)
    precompute_mask = train_books["isbn"].isin(cf_item_set).to_numpy()
    content_model = ContentBasedModel.fit(
        isbns=train_books["isbn"].tolist(),
        book_soups=train_books["book_soup"].tolist(),
        precompute_mask=precompute_mask,
        precompute_top_k=25,
        max_features=45000,
    )

    # Global popularity ranked list inside candidate CF item pool for fair Top-K comparison
    pop_candidates_df = (
        train_books[train_books["isbn"].isin(cf_item_set)]
        .sort_values(by=["weighted_rating", "explicit_count"], ascending=False)
    )
    pop_ranked_isbns = pop_candidates_df["isbn"].tolist()
    pop_score_norm_map = {}
    if len(pop_candidates_df) > 0:
        w_vals = pop_candidates_df["weighted_rating"].to_numpy(dtype=np.float32)
        w_min, w_max = float(w_vals.min()), float(w_vals.max())
        denom = max(w_max - w_min, 1e-6)
        pop_score_norm_map = {
            isbn: float((w - w_min) / denom)
            for isbn, w in zip(pop_candidates_df["isbn"], w_vals)
        }

    print("[4/5] Computing Rating Prediction RMSE/MAE & Top-K Ranking Metrics (K=5, 10)...")
    # A. Rating prediction metrics (RMSE / MAE)
    eval_test_cf = test_df[test_df["isbn"].isin(cf_item_set)].copy()
    train_user_ratings_map: dict[int, dict[str, float]] = {}
    for row in train_df[train_df["user_id"].isin(eval_user_set)].itertuples(index=False):
        train_user_ratings_map.setdefault(int(row.user_id), {})[row.isbn] = float(row.rating)

    y_true: list[float] = []
    pred_global: list[float] = []
    pred_pop: list[float] = []
    pred_cf: list[float] = []
    pred_hybrid: list[float] = []

    for row in eval_test_cf.itertuples(index=False):
        uid = int(row.user_id)
        isbn = row.isbn
        u_hist = train_user_ratings_map.get(uid, {})
        cf_p = train_cf.predict_rating(u_hist, isbn, kaggle_user_id=uid)
        pop_p = float(pop_weighted_map.get(isbn, global_c))
        if pop_p <= 0:
            pop_p = global_c
        hyb_p = float(np.clip(0.85 * cf_p + 0.15 * pop_p, 1.0, 10.0))

        y_true.append(float(row.rating))
        pred_global.append(global_c)
        pred_pop.append(pop_p)
        pred_cf.append(cf_p)
        pred_hybrid.append(hyb_p)

    y_true_arr = np.array(y_true, dtype=np.float64)

    def rmse_mae(preds: list[float]) -> dict[str, float]:
        p = np.array(preds, dtype=np.float64)
        return {
            "rmse": round(float(np.sqrt(np.mean((y_true_arr - p) ** 2))), 4),
            "mae": round(float(np.mean(np.abs(y_true_arr - p))), 4),
        }

    rating_prediction = {
        "evaluated_interactions": int(len(y_true)),
        "global_mean_baseline": rmse_mae(pred_global),
        "popularity_baseline": rmse_mae(pred_pop),
        "collaborative_filtering": rmse_mae(pred_cf),
        "hybrid_engine": rmse_mae(pred_hybrid),
    }

    # B. Top-K Ranking Metrics (Precision@K, Recall@K, NDCG@K, HitRate@10, CatalogCoverage@10)
    algos = ["popularity", "content_based", "collaborative", "hybrid"]
    metrics_acc: dict[str, dict[str, list[float]]] = {
        algo: {
            "p5": [],
            "r5": [],
            "ndcg5": [],
            "p10": [],
            "r10": [],
            "ndcg10": [],
            "hit10": [],
        }
        for algo in algos
    }
    recommended_sets: dict[str, set[str]] = {algo: set() for algo in algos}

    evaluated_ranking_users = 0
    for uid in eval_users:
        uid_int = int(uid)
        u_train = train_user_ratings_map.get(uid_int, {})
        if not u_train:
            continue
        u_test_rows = test_df[(test_df["user_id"] == uid_int) & (test_df["isbn"].isin(cf_item_set))]
        relevant = set(u_test_rows[u_test_rows["rating"] >= 7]["isbn"].tolist())
        if not relevant:
            continue

        evaluated_ranking_users += 1
        seen = set(u_train.keys())

        # 1. Popularity Top-10 unseen
        pop_recs = [x for x in pop_ranked_isbns if x not in seen][:10]

        # 2. Content-Based profile from user's positively rated train items (>= 7, fallback all train)
        liked_train = {k: v for k, v in u_train.items() if v >= 7} or u_train
        content_raw = content_model.score_for_profile(liked_train, exclude_isbns=seen, top_n=120)
        content_in_pool = [(isbn, sc) for isbn, sc, _ in content_raw if isbn in cf_item_set]
        content_recs = [isbn for isbn, _ in content_in_pool[:10]]
        content_map = {}
        if content_in_pool:
            c_max = max(sc for _, sc in content_in_pool) or 1.0
            content_map = {isbn: sc / c_max for isbn, sc in content_in_pool}

        # 3. Collaborative Filtering
        cf_raw = train_cf.recommend(user_ratings=u_train, kaggle_user_id=uid_int, exclude_isbns=seen, top_n=120)
        cf_recs = [item["isbn"] for item in cf_raw[:10]]
        cf_map = {}
        if cf_raw:
            vals = [float(item["cf_score"]) for item in cf_raw]
            c_min, c_max = min(vals), max(vals)
            denom = max(c_max - c_min, 1e-6)
            cf_map = {item["isbn"]: (float(item["cf_score"]) - c_min) / denom for item in cf_raw}

        # 4. Hybrid Fusion over union of candidate sets
        cand_union = set(pop_recs) | set(content_map.keys()) | set(cf_map.keys())
        hybrid_scored: list[tuple[str, float]] = []
        for isbn in cand_union:
            if isbn in seen:
                continue
            s_pop = pop_score_norm_map.get(isbn, 0.0)
            s_cnt = content_map.get(isbn, 0.0)
            s_cf = cf_map.get(isbn, 0.0)
            # Adaptive blend based on user's train history depth
            if len(u_train) >= 12:
                score = 0.12 * s_pop + 0.25 * s_cnt + 0.63 * s_cf
            else:
                score = 0.18 * s_pop + 0.35 * s_cnt + 0.47 * s_cf
            hybrid_scored.append((isbn, score))
        hybrid_scored.sort(key=lambda x: x[1], reverse=True)
        hybrid_recs = [isbn for isbn, _ in hybrid_scored[:10]]

        algo_recs = {
            "popularity": pop_recs,
            "content_based": content_recs,
            "collaborative": cf_recs,
            "hybrid": hybrid_recs,
        }

        for algo, recs in algo_recs.items():
            recommended_sets[algo].update(recs[:10])
            hits5 = len(set(recs[:5]) & relevant)
            hits10 = len(set(recs[:10]) & relevant)
            metrics_acc[algo]["p5"].append(hits5 / 5.0)
            metrics_acc[algo]["r5"].append(hits5 / len(relevant))
            metrics_acc[algo]["ndcg5"].append(ndcg_at_k(recs, relevant, 5))
            metrics_acc[algo]["p10"].append(hits10 / 10.0)
            metrics_acc[algo]["r10"].append(hits10 / len(relevant))
            metrics_acc[algo]["ndcg10"].append(ndcg_at_k(recs, relevant, 10))
            metrics_acc[algo]["hit10"].append(1.0 if hits10 > 0 else 0.0)

    ranking_summary = {}
    n_candidates = max(len(cf_item_set), 1)
    for algo in algos:
        acc = metrics_acc[algo]
        ranking_summary[algo] = {
            "precision_at_5": round(float(np.mean(acc["p5"])), 5),
            "recall_at_5": round(float(np.mean(acc["r5"])), 5),
            "ndcg_at_5": round(float(np.mean(acc["ndcg5"])), 5),
            "precision_at_10": round(float(np.mean(acc["p10"])), 5),
            "recall_at_10": round(float(np.mean(acc["r10"])), 5),
            "ndcg_at_10": round(float(np.mean(acc["ndcg10"])), 5),
            "hit_rate_at_10": round(float(np.mean(acc["hit10"])), 5),
            "catalog_coverage_at_10": round(len(recommended_sets[algo]) / n_candidates, 5),
            "unique_books_recommended": int(len(recommended_sets[algo])),
        }

    report = {
        "methodology": {
            "split": "Per-user 75% train / 25% test leak-free holdout on users with >=10 explicit ratings",
            "candidate_pool_size": int(len(cf_item_set)),
            "train_explicit_ratings": int(len(train_df)),
            "test_explicit_ratings": int(len(test_df)),
            "evaluated_ranking_users": int(evaluated_ranking_users),
            "relevance_threshold": "Book-Rating >= 7 (explicit scale 1-10)",
            "evaluation_duration_sec": round(time.perf_counter() - t0, 2),
        },
        "rating_prediction": rating_prediction,
        "ranking_metrics": ranking_summary,
    }

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    (MODELS_DIR / "evaluation_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    write_markdown_report(report, DOCS_DIR / "ML_EVALUATION_REPORT.md")
    print("[5/5] Evaluation complete:")
    print(json.dumps(report, indent=2))
    return report


def write_markdown_report(report: dict, out_path: Path) -> None:
    m = report["methodology"]
    rp = report["rating_prediction"]
    rk = report["ranking_metrics"]
    lines = [
        "# BookVerse — Offline Machine Learning Evaluation Report",
        "",
        "## Methodology (Zero Data Leakage)",
        f"- **Split Strategy:** {m['split']}",
        f"- **Train Explicit Ratings:** {m['train_explicit_ratings']:,}",
        f"- **Held-out Test Explicit Ratings:** {m['test_explicit_ratings']:,}",
        f"- **Evaluated Users (Top-K Ranking):** {m['evaluated_ranking_users']:,}",
        f"- **Candidate Pool Size:** {m['candidate_pool_size']:,} active books (`explicit_count >= 5` in train)",
        f"- **Relevance Threshold:** {m['relevance_threshold']}",
        "",
        "## Top-K Ranking Performance (Full Candidate Pool)",
        "",
        "| Algorithm | Precision@5 | Recall@5 | NDCG@5 | Precision@10 | Recall@10 | NDCG@10 | HitRate@10 | Catalog Coverage@10 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    labels = {
        "popularity": "Popularity (Bayesian Weighted)",
        "content_based": "Content-Based (TF-IDF Cosine)",
        "collaborative": "Collaborative (Item-Item + SVD)",
        "hybrid": "Hybrid Engine (Adaptive Fusion)",
    }
    for key, label in labels.items():
        r = rk[key]
        lines.append(
            f"| {label} | {r['precision_at_5']:.4f} | {r['recall_at_5']:.4f} | {r['ndcg_at_5']:.4f} | "
            f"{r['precision_at_10']:.4f} | {r['recall_at_10']:.4f} | {r['ndcg_at_10']:.4f} | "
            f"{r['hit_rate_at_10']:.4f} | {r['catalog_coverage_at_10']*100:.2f}% ({r['unique_books_recommended']:,}) |"
        )

    lines.extend(
        [
            "",
            f"## Rating Prediction Accuracy ({rp['evaluated_interactions']:,} Held-out Explicit Ratings)",
            "",
            "| Predictor | RMSE | MAE |",
            "|---|---:|---:|",
            f"| Global Mean Baseline | {rp['global_mean_baseline']['rmse']:.4f} | {rp['global_mean_baseline']['mae']:.4f} |",
            f"| Popularity Weighted Rating Baseline | {rp['popularity_baseline']['rmse']:.4f} | {rp['popularity_baseline']['mae']:.4f} |",
            f"| Collaborative Filtering (Item-Item + SVD) | {rp['collaborative_filtering']['rmse']:.4f} | {rp['collaborative_filtering']['mae']:.4f} |",
            f"| Hybrid Engine (CF + Popularity Anchor) | {rp['hybrid_engine']['rmse']:.4f} | {rp['hybrid_engine']['mae']:.4f} |",
            "",
            "> All metrics above were measured directly on held-out test ratings from `arashnic/book-recommendation-dataset` without seeing test interactions during training.",
        ]
    )
    out_path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    evaluate_all()
