# BookVerse — Offline Machine Learning Evaluation Report

## Methodology (Zero Data Leakage)
- **Split Strategy:** Per-user 75% train / 25% test leak-free holdout on users with >=10 explicit ratings
- **Train Explicit Ratings:** 376,151
- **Held-out Test Explicit Ratings:** 7,692
- **Evaluated Users (Top-K Ranking):** 617
- **Candidate Pool Size:** 10,487 active books (`explicit_count >= 5` in train)
- **Relevance Threshold:** Book-Rating >= 7 (explicit scale 1-10)

## Top-K Ranking Performance (Full Candidate Pool)

| Algorithm | Precision@5 | Recall@5 | NDCG@5 | Precision@10 | Recall@10 | NDCG@10 | HitRate@10 | Catalog Coverage@10 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Popularity (Bayesian Weighted) | 0.0075 | 0.0140 | 0.0099 | 0.0052 | 0.0175 | 0.0110 | 0.0454 | 0.15% (16) |
| Content-Based (TF-IDF Cosine) | 0.0263 | 0.0364 | 0.0397 | 0.0224 | 0.0637 | 0.0490 | 0.1783 | 30.27% (3,174) |
| Collaborative (Item-Item + SVD) | 0.0049 | 0.0042 | 0.0054 | 0.0062 | 0.0144 | 0.0094 | 0.0502 | 13.22% (1,386) |
| Hybrid Engine (Adaptive Fusion) | 0.0100 | 0.0139 | 0.0145 | 0.0096 | 0.0243 | 0.0183 | 0.0778 | 15.28% (1,602) |

## Rating Prediction Accuracy (2,968 Held-out Explicit Ratings)

| Predictor | RMSE | MAE |
|---|---:|---:|
| Global Mean Baseline | 1.7488 | 1.4432 |
| Popularity Weighted Rating Baseline | 1.6706 | 1.3512 |
| Collaborative Filtering (Item-Item + SVD) | 1.4595 | 1.1186 |
| Hybrid Engine (CF + Popularity Anchor) | 1.4625 | 1.1371 |

> All metrics above were measured directly on held-out test ratings from `arashnic/book-recommendation-dataset` without seeing test interactions during training.