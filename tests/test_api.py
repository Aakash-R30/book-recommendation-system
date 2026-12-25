"""End-to-end Flask API integration tests covering auth, catalog, recommendations, and library."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
SCRIPTS_DIR = PROJECT_ROOT / "scripts"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from app.main import create_app
from app.recommendation.cf_model import CollaborativeModel
from app.recommendation.cleaning import clean_books_df, clean_ratings_df, compute_popularity_metrics
from app.recommendation.content_model import ContentBasedModel
from prepare_and_train import write_catalog_sqlite


@pytest.fixture()
def client(tmp_path: Path):
    books_raw = pd.DataFrame(
        [
            {"ISBN": "ISBN01", "Book-Title": "Harry Potter Sorcerer Stone", "Book-Author": "J.K. Rowling", "Year-Of-Publication": "1998", "Publisher": "Scholastic", "Image-URL-S": "", "Image-URL-M": "", "Image-URL-L": ""},
            {"ISBN": "ISBN02", "Book-Title": "Harry Potter Chamber Secrets", "Book-Author": "J.K. Rowling", "Year-Of-Publication": "1999", "Publisher": "Scholastic", "Image-URL-S": "", "Image-URL-M": "", "Image-URL-L": ""},
            {"ISBN": "ISBN03", "Book-Title": "The Hobbit", "Book-Author": "J.R.R. Tolkien", "Year-Of-Publication": "1995", "Publisher": "Houghton", "Image-URL-S": "", "Image-URL-M": "", "Image-URL-L": ""},
            {"ISBN": "ISBN04", "Book-Title": "The Fellowship of the Ring", "Book-Author": "J.R.R. Tolkien", "Year-Of-Publication": "1999", "Publisher": "Houghton", "Image-URL-S": "", "Image-URL-M": "", "Image-URL-L": ""},
            {"ISBN": "ISBN05", "Book-Title": "Dune", "Book-Author": "Frank Herbert", "Year-Of-Publication": "1984", "Publisher": "Ace", "Image-URL-S": "", "Image-URL-M": "", "Image-URL-L": ""},
            {"ISBN": "ISBN06", "Book-Title": "Dune Messiah", "Book-Author": "Frank Herbert", "Year-Of-Publication": "1987", "Publisher": "Ace", "Image-URL-S": "", "Image-URL-M": "", "Image-URL-L": ""},
        ]
    )
    rating_rows = []
    for uid in range(1, 8):
        for isbn, r in [("ISBN01", 10), ("ISBN02", 9), ("ISBN03", 9), ("ISBN04", 8)]:
            rating_rows.append({"User-ID": uid, "ISBN": isbn, "Book-Rating": r})
    for uid in range(8, 15):
        for isbn, r in [("ISBN05", 9), ("ISBN06", 8), ("ISBN03", 7)]:
            rating_rows.append({"User-ID": uid, "ISBN": isbn, "Book-Rating": r})

    books_clean, _ = clean_books_df(books_raw)
    ratings_clean, _ = clean_ratings_df(pd.DataFrame(rating_rows), set(books_clean["isbn"]))
    books_enriched, pop_meta = compute_popularity_metrics(books_clean, ratings_clean, min_threshold_floor=3)

    catalog_db = tmp_path / "catalog.db"
    models_dir = tmp_path / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    write_catalog_sqlite(books_enriched, catalog_db)

    cm = ContentBasedModel.fit(
        isbns=books_enriched["isbn"].tolist(),
        book_soups=books_enriched["book_soup"].tolist(),
        precompute_mask=np.ones(len(books_enriched), dtype=bool),
        precompute_top_k=4,
        max_features=500,
    )
    cm.save(models_dir)

    cf = CollaborativeModel.fit(
        ratings_clean[ratings_clean["rating"] > 0],
        min_book_ratings=3,
        min_user_ratings=3,
        n_factors=3,
        top_k_neighbors=4,
    )
    cf.save(models_dir)
    (models_dir / "popularity_meta.json").write_text(json.dumps(pop_meta), encoding="utf-8")
    (models_dir / "analytics_summary.json").write_text(
        json.dumps({"dataset_overview": {"total_books": 6}}), encoding="utf-8"
    )
    (models_dir / "evaluation_report.json").write_text(
        json.dumps({"methodology": {"evaluated_ranking_users": 10}}), encoding="utf-8"
    )
    (models_dir / "onboarding_seeds.json").write_text(
        json.dumps(books_enriched[["isbn", "title", "author", "year", "publisher", "image_url_l", "avg_rating", "explicit_count", "weighted_rating"]].to_dict(orient="records")),
        encoding="utf-8",
    )

    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret-key-at-least-thirty-two-bytes-long",
            "DATABASE_URL": f"sqlite:///{(tmp_path / 'app.db').as_posix()}",
            "CATALOG_DB_PATH": str(catalog_db),
            "MODELS_DIR": str(models_dir),
        }
    )
    with app.test_client() as test_client:
        yield test_client


def test_health_search_compare_and_recommendations(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.get_json()
    assert body["status"] == "healthy"
    assert body["catalog_books"] == 6

    search = client.get("/api/search?q=Hobbit")
    assert search.status_code == 200
    assert search.get_json()["items"][0]["isbn"] == "ISBN03"

    # Multi-match FTS5 query preserves accurate total across pages
    hp_search = client.get("/api/search?q=Harry+Potter&per_page=1")
    assert hp_search.status_code == 200
    assert hp_search.get_json()["total"] == 2
    assert len(hp_search.get_json()["items"]) == 1

    compare = client.get("/api/books/compare?isbns=ISBN01,ISBN03")
    assert compare.status_code == 200
    assert compare.get_json()["count"] == 2

    pop = client.get("/api/recommendations/popular?limit=4&min_ratings=3")
    assert pop.status_code == 200
    assert len(pop.get_json()["items"]) >= 4

    content = client.get("/api/recommendations/content-based/ISBN01?limit=3")
    assert content.status_code == 200
    assert content.get_json()["items"][0]["isbn"] == "ISBN02"

    similar = client.get("/api/recommendations/similar/ISBN05?limit=3")
    assert similar.status_code == 200
    assert similar.get_json()["items"][0]["isbn"] == "ISBN06"

    guest_fy = client.get("/api/recommendations/for-you")
    assert guest_fy.status_code == 200
    assert guest_fy.get_json()["cold_start"] is True


def test_auth_onboarding_ratings_library_and_adaptive_hybrid(client):
    # Register
    reg = client.post(
        "/api/auth/register",
        json={"name": "Test Reader", "email": "reader@test.dev", "password": "Password123"},
    )
    assert reg.status_code == 201
    reg_data = reg.get_json()
    assert "password_hash" not in reg_data["user"]
    token = reg_data["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Duplicate email returns 409
    dup = client.post(
        "/api/auth/register",
        json={"name": "Test Reader", "email": "reader@test.dev", "password": "Password123"},
    )
    assert dup.status_code == 409

    # Onboarding saves preferences and ratings
    onb = client.post(
        "/api/users/me/onboarding",
        headers=headers,
        json={
            "favorite_authors": ["J.R.R. Tolkien"],
            "interests": ["Fantasy"],
            "ratings": [{"isbn": "ISBN01", "rating": 9}, {"isbn": "ISBN02", "rating": 10}],
        },
    )
    assert onb.status_code == 200
    assert onb.get_json()["saved_ratings"] == 2

    # Hybrid adapts to early_explorer and excludes already rated books
    hyb = client.get("/api/recommendations/hybrid/me?limit=5", headers=headers)
    assert hyb.status_code == 200
    hyb_data = hyb.get_json()
    assert hyb_data["user_stage"] == "early_explorer"
    rec_isbns = {b["isbn"] for b in hyb_data["items"]}
    assert "ISBN01" not in rec_isbns and "ISBN02" not in rec_isbns

    # Feedback marks ISBN05 not helpful and hides it in future recommendations
    fb = client.post(
        "/api/recommendations/feedback",
        headers=headers,
        json={"isbn": "ISBN05", "algorithm": "hybrid", "is_helpful": False},
    )
    assert fb.status_code == 200

    hyb_after = client.get("/api/recommendations/hybrid/me?limit=5", headers=headers)
    assert "ISBN05" not in {b["isbn"] for b in hyb_after.get_json()["items"]}

    # Favorites & Reading Lists CRUD
    assert client.post("/api/users/me/favorites", headers=headers, json={"isbn": "ISBN03"}).status_code == 201
    lst_res = client.post("/api/users/me/lists", headers=headers, json={"name": "Sci-Fi Classics"})
    assert lst_res.status_code == 201
    list_id = lst_res.get_json()["list"]["id"]
    assert client.post(f"/api/users/me/lists/{list_id}/items", headers=headers, json={"isbn": "ISBN05"}).status_code == 201

    lib = client.get("/api/users/me/library", headers=headers).get_json()
    assert len(lib["favorites"]) == 1
    assert len(lib["ratings"]) == 2
    assert lib["reading_lists"][0]["items"][0]["isbn"] == "ISBN05"
