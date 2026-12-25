"""Reproducible data preprocessing, SQLite catalog indexing, and ML model training pipeline."""
from __future__ import annotations

import json
import sqlite3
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
    clean_users_df,
    compute_popularity_metrics,
)
from app.recommendation.content_model import ContentBasedModel

RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
MODELS_DIR = PROJECT_ROOT / "models"
CATALOG_DB_PATH = PROCESSED_DIR / "catalog.db"


def write_catalog_sqlite(books_df: pd.DataFrame, db_path: Path) -> None:
    """Persist full cleaned book catalog and FTS5 search index into SQLite."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA synchronous=NORMAL;")
        conn.execute(
            """
            CREATE TABLE books (
                isbn TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                author TEXT NOT NULL,
                year INTEGER,
                publisher TEXT NOT NULL,
                image_url_s TEXT,
                image_url_m TEXT,
                image_url_l TEXT,
                title_norm TEXT NOT NULL,
                author_norm TEXT NOT NULL,
                publisher_norm TEXT NOT NULL,
                title_author_key TEXT NOT NULL,
                explicit_count INTEGER NOT NULL DEFAULT 0,
                implicit_count INTEGER NOT NULL DEFAULT 0,
                total_interactions INTEGER NOT NULL DEFAULT 0,
                avg_rating REAL NOT NULL DEFAULT 0.0,
                weighted_rating REAL NOT NULL DEFAULT 0.0,
                popularity_score REAL NOT NULL DEFAULT 0.0
            );
            """
        )

        rows = [
            (
                row.isbn,
                row.title,
                row.author,
                int(row.year) if pd.notna(row.year) else None,
                row.publisher,
                row.image_url_s,
                row.image_url_m,
                row.image_url_l,
                row.title_norm,
                row.author_norm,
                row.publisher_norm,
                row.title_author_key,
                int(row.explicit_count),
                int(row.implicit_count),
                int(row.total_interactions),
                float(row.avg_rating),
                float(row.weighted_rating),
                float(row.popularity_score),
            )
            for row in books_df.itertuples(index=False)
        ]

        conn.executemany(
            """
            INSERT INTO books (
                isbn, title, author, year, publisher,
                image_url_s, image_url_m, image_url_l,
                title_norm, author_norm, publisher_norm, title_author_key,
                explicit_count, implicit_count, total_interactions,
                avg_rating, weighted_rating, popularity_score
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )

        conn.executescript(
            """
            CREATE INDEX idx_books_title_norm ON books(title_norm);
            CREATE INDEX idx_books_author_norm ON books(author_norm);
            CREATE INDEX idx_books_publisher_norm ON books(publisher_norm);
            CREATE INDEX idx_books_year ON books(year);
            CREATE INDEX idx_books_weighted ON books(weighted_rating DESC, explicit_count DESC);
            CREATE INDEX idx_books_popularity ON books(popularity_score DESC, total_interactions DESC);
            CREATE INDEX idx_books_explicit_cnt ON books(explicit_count DESC);
            CREATE INDEX idx_books_avg_rating ON books(avg_rating DESC);
            CREATE INDEX idx_books_edition_key ON books(title_author_key);

            CREATE VIRTUAL TABLE books_fts USING fts5(
                isbn UNINDEXED,
                title,
                author,
                publisher,
                content='books',
                content_rowid='rowid',
                tokenize='unicode61'
            );
            INSERT INTO books_fts(rowid, isbn, title, author, publisher)
            SELECT rowid, isbn, title, author, publisher FROM books;
            """
        )
        conn.commit()
    finally:
        conn.close()


def build_analytics_summary(
    books_df: pd.DataFrame,
    ratings_df: pd.DataFrame,
    users_df: pd.DataFrame,
    cleaning_stats: dict,
    popularity_meta: dict,
    cf_model: CollaborativeModel,
) -> dict:
    """Compute genuine dataset insights and summary distributions for the Analytics Dashboard."""
    explicit_ratings = ratings_df[ratings_df["rating"] > 0]
    rating_dist = [
        {"rating": int(r), "count": int((ratings_df["rating"] == r).sum())}
        for r in range(0, 11)
    ]

    # Top authors with >= 3 rated books
    rated_books = books_df[books_df["explicit_count"] > 0]
    author_stats = (
        rated_books.groupby("author")
        .agg(
            book_count=("isbn", "count"),
            total_explicit_ratings=("explicit_count", "sum"),
            total_interactions=("total_interactions", "sum"),
            avg_weighted_rating=("weighted_rating", "mean"),
        )
        .reset_index()
    )
    top_authors = (
        author_stats[author_stats["book_count"] >= 3]
        .sort_values(by=["total_explicit_ratings", "avg_weighted_rating"], ascending=False)
        .head(15)
    )

    # Top publishers
    pub_stats = (
        rated_books[rated_books["publisher"] != "Unknown Publisher"]
        .groupby("publisher")
        .agg(
            book_count=("isbn", "count"),
            total_explicit_ratings=("explicit_count", "sum"),
            avg_weighted_rating=("weighted_rating", "mean"),
        )
        .reset_index()
        .sort_values(by="total_explicit_ratings", ascending=False)
        .head(12)
    )

    # Top deduplicated popular books
    top_books_df = (
        books_df[books_df["explicit_count"] >= popularity_meta["min_rating_threshold_m"]]
        .sort_values(by=["weighted_rating", "explicit_count"], ascending=False)
        .drop_duplicates(subset=["title_author_key"], keep="first")
        .head(15)
    )

    # Publication decades (1950s..2020s)
    valid_years = books_df.dropna(subset=["year"]).copy()
    valid_years["decade"] = (valid_years["year"].astype(int) // 10) * 10
    decade_counts = (
        valid_years[valid_years["decade"] >= 1950]
        .groupby("decade")["isbn"]
        .count()
        .sort_index()
    )

    # User explicit activity buckets
    u_explicit_counts = explicit_ratings.groupby("user_id").size()
    buckets = [
        ("1 rating", int((u_explicit_counts == 1).sum())),
        ("2–4 ratings", int(((u_explicit_counts >= 2) & (u_explicit_counts <= 4)).sum())),
        ("5–9 ratings", int(((u_explicit_counts >= 5) & (u_explicit_counts <= 9)).sum())),
        ("10–24 ratings", int(((u_explicit_counts >= 10) & (u_explicit_counts <= 24)).sum())),
        ("25–99 ratings", int(((u_explicit_counts >= 25) & (u_explicit_counts <= 99)).sum())),
        ("100+ ratings", int((u_explicit_counts >= 100).sum())),
    ]

    # Top countries
    top_countries = (
        users_df[users_df["country"] != "unknown"]["country"]
        .value_counts()
        .head(10)
    )

    # Sample active Kaggle benchmark users for live Collaborative Filtering explorer
    book_title_map = dict(zip(books_df["isbn"], books_df["title"]))
    cf_user_counts = (
        explicit_ratings[explicit_ratings["user_id"].isin(cf_model.user_to_idx)]
        .groupby("user_id")
        .size()
    )
    sample_users = []
    tiers = [
        ("Casual Reader (4–8 ratings)", (cf_user_counts >= 4) & (cf_user_counts <= 8)),
        ("Active Reader (12–25 ratings)", (cf_user_counts >= 12) & (cf_user_counts <= 25)),
        ("Avid Reader (40–100 ratings)", (cf_user_counts >= 40) & (cf_user_counts <= 100)),
        ("Power Critic (120+ ratings)", cf_user_counts >= 120),
    ]
    for label, mask in tiers:
        candidates = cf_user_counts[mask].index.tolist()[:3]
        for uid in candidates:
            u_ratings = cf_model.get_kaggle_user_ratings(int(uid))
            top_liked = sorted(u_ratings.items(), key=lambda x: x[1], reverse=True)[:3]
            sample_users.append(
                {
                    "user_id": int(uid),
                    "tier": label,
                    "explicit_rating_count": int(len(u_ratings)),
                    "avg_given_rating": round(float(np.mean(list(u_ratings.values()))), 2),
                    "sample_liked_books": [
                        f"{book_title_map.get(isbn, isbn)} ({int(r)}/10)"
                        for isbn, r in top_liked
                    ],
                }
            )

    return {
        "dataset_overview": {
            "total_books": int(len(books_df)),
            "unique_authors": int(books_df["author"].nunique()),
            "unique_publishers": int(books_df["publisher"].nunique()),
            "total_users": int(len(users_df)),
            "total_interactions": int(len(ratings_df)),
            "explicit_ratings": int(len(explicit_ratings)),
            "implicit_interactions": int((ratings_df["rating"] == 0).sum()),
            "global_explicit_mean": round(popularity_meta["global_mean_C"], 4),
            "min_threshold_m": int(popularity_meta["min_rating_threshold_m"]),
            "books_with_explicit_ratings": int(popularity_meta["books_with_explicit_ratings"]),
            "cf_active_books": int(len(cf_model.item_isbns)),
            "cf_active_users": int(len(cf_model.user_ids)),
        },
        "cleaning_summary": cleaning_stats,
        "rating_distribution": rating_dist,
        "top_authors": [
            {
                "author": row.author,
                "book_count": int(row.book_count),
                "total_explicit_ratings": int(row.total_explicit_ratings),
                "total_interactions": int(row.total_interactions),
                "avg_weighted_rating": round(float(row.avg_weighted_rating), 3),
            }
            for row in top_authors.itertuples(index=False)
        ],
        "top_publishers": [
            {
                "publisher": row.publisher,
                "book_count": int(row.book_count),
                "total_explicit_ratings": int(row.total_explicit_ratings),
                "avg_weighted_rating": round(float(row.avg_weighted_rating), 3),
            }
            for row in pub_stats.itertuples(index=False)
        ],
        "top_books": [
            {
                "isbn": row.isbn,
                "title": row.title,
                "author": row.author,
                "explicit_count": int(row.explicit_count),
                "avg_rating": round(float(row.avg_rating), 2),
                "weighted_rating": round(float(row.weighted_rating), 3),
            }
            for row in top_books_df.itertuples(index=False)
        ],
        "publication_decades": [
            {"decade": f"{int(dec)}s", "count": int(cnt)}
            for dec, cnt in decade_counts.items()
        ],
        "user_activity_buckets": [
            {"bucket": label, "users": count} for label, count in buckets
        ],
        "top_countries": [
            {"country": str(country).title(), "users": int(cnt)}
            for country, cnt in top_countries.items()
        ],
        "sample_kaggle_users": sample_users,
    }


def main() -> None:
    t0 = time.perf_counter()
    print("[1/6] Loading raw Kaggle CSV datasets...")
    books_raw = pd.read_csv(RAW_DIR / "Books.csv", low_memory=False)
    ratings_raw = pd.read_csv(RAW_DIR / "Ratings.csv", low_memory=False)
    users_raw = pd.read_csv(RAW_DIR / "Users.csv", low_memory=False)

    print("[2/6] Cleaning books, users, and ratings...")
    books_clean, books_stats = clean_books_df(books_raw)
    users_clean, users_stats = clean_users_df(users_raw)
    valid_isbns = set(books_clean["isbn"].tolist())
    ratings_clean, ratings_stats = clean_ratings_df(ratings_raw, valid_isbns=valid_isbns)

    print("[3/6] Computing Bayesian popularity metrics...")
    books_enriched, pop_meta = compute_popularity_metrics(books_clean, ratings_clean)

    print("[4/6] Writing indexed SQLite catalog + FTS5 search index...")
    write_catalog_sqlite(books_enriched, CATALOG_DB_PATH)
    print(f"      Saved SQLite catalog to {CATALOG_DB_PATH} ({CATALOG_DB_PATH.stat().st_size / 1e6:.2f} MB)")

    print("[5/6] Fitting Content-Based TF-IDF model (full catalog)...")
    import os

    precompute_min = int(os.getenv("PRECOMPUTE_MIN_RATINGS", "5"))
    precompute_mask = (books_enriched["explicit_count"] >= precompute_min).to_numpy()
    content_model = ContentBasedModel.fit(
        isbns=books_enriched["isbn"].tolist(),
        book_soups=books_enriched["book_soup"].tolist(),
        precompute_mask=precompute_mask,
        precompute_top_k=30,
        max_features=45000,
    )
    content_model.save(MODELS_DIR)
    print(f"      Precomputed neighbors for {int(precompute_mask.sum()):,} books; vocab size {len(content_model.vectorizer.vocabulary_):,}")

    print("[6/6] Fitting Collaborative Filtering model (Item-Item Cosine + TruncatedSVD)...")
    explicit_df = ratings_clean[ratings_clean["rating"] > 0].copy()
    cf_model = CollaborativeModel.fit(
        explicit_ratings_df=explicit_df,
        min_book_ratings=5,
        min_user_ratings=3,
        n_factors=64,
        top_k_neighbors=40,
        shrinkage=10.0,
    )
    cf_model.save(MODELS_DIR)
    print(f"      CF subspace: {len(cf_model.user_ids):,} users x {len(cf_model.item_isbns):,} books")

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    (MODELS_DIR / "popularity_meta.json").write_text(json.dumps(pop_meta, indent=2), encoding="utf-8")

    # Save top onboarding seed books & authors for fast onboarding endpoint
    onboarding_books = (
        books_enriched[books_enriched["explicit_count"] >= 40]
        .sort_values(by=["popularity_score", "weighted_rating"], ascending=False)
        .drop_duplicates(subset=["title_author_key"], keep="first")
        .head(36)[["isbn", "title", "author", "year", "publisher", "image_url_l", "avg_rating", "explicit_count", "weighted_rating"]]
        .to_dict(orient="records")
    )
    (MODELS_DIR / "onboarding_seeds.json").write_text(json.dumps(onboarding_books, indent=2), encoding="utf-8")

    analytics = build_analytics_summary(
        books_df=books_enriched,
        ratings_df=ratings_clean,
        users_df=users_clean,
        cleaning_stats={"books": books_stats, "users": users_stats, "ratings": ratings_stats},
        popularity_meta=pop_meta,
        cf_model=cf_model,
    )
    (MODELS_DIR / "analytics_summary.json").write_text(json.dumps(analytics, indent=2), encoding="utf-8")

    elapsed = time.perf_counter() - t0
    print(f"Pipeline completed in {elapsed:.1f}s. Artifacts stored in {MODELS_DIR} and {PROCESSED_DIR}.")


if __name__ == "__main__":
    main()
