"""Unit tests for Kaggle cleaning, Bayesian scoring, Content-Based TF-IDF, and CF models."""
from __future__ import annotations

import sys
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
from app.recommendation.content_model import ContentBasedModel, explain_content_match


def test_clean_books_repairs_shifted_rows_and_normalizes_metadata():
    raw = pd.DataFrame(
        [
            {
                "ISBN": "078946697x",
                "Book-Title": 'DK Readers: X-Men";Michael Teitelbaum',
                "Book-Author": "2000",
                "Year-Of-Publication": "DK Publishing Inc",
                "Publisher": "http://images.amazon.com/images/P/078946697X.01.THUMBZZZ.jpg",
                "Image-URL-S": "http://images.amazon.com/images/P/078946697X.01.MZZZZZZZ.jpg",
                "Image-URL-M": "http://images.amazon.com/images/P/078946697X.01.LZZZZZZZ.jpg",
                "Image-URL-L": np.nan,
            },
            {
                "ISBN": "078946697X",
                "Book-Title": "Duplicate Lower/Upper ISBN",
                "Book-Author": "Someone",
                "Year-Of-Publication": "2001",
                "Publisher": "Test",
                "Image-URL-S": "",
                "Image-URL-M": "",
                "Image-URL-L": "",
            },
            {
                "ISBN": "1111111111",
                "Book-Title": "Missing Meta &amp; Bad Year",
                "Book-Author": np.nan,
                "Year-Of-Publication": "0",
                "Publisher": np.nan,
                "Image-URL-S": "",
                "Image-URL-M": "",
                "Image-URL-L": "http://images.amazon.com/images/P/1111111111.01.LZZZZZZZ.jpg",
            },
        ]
    )

    cleaned, stats = clean_books_df(raw)
    assert stats["repaired_shifted_rows"] == 1
    assert stats["duplicate_isbns_removed"] == 1
    assert len(cleaned) == 2

    repaired = cleaned[cleaned["isbn"] == "078946697X"].iloc[0]
    assert repaired["author"] == "Michael Teitelbaum"
    assert repaired["year"] == 2000
    assert repaired["publisher"] == "DK Publishing Inc"
    assert repaired["image_url_l"].startswith("https://images-na.ssl-images-amazon.com/")

    bad_year = cleaned[cleaned["isbn"] == "1111111111"].iloc[0]
    assert bad_year["author"] == "Unknown Author"
    assert bad_year["publisher"] == "Unknown Publisher"
    assert pd.isna(bad_year["year"])
    assert "&" in bad_year["title"]


def test_bayesian_popularity_penalizes_low_vote_outliers_and_ignores_zeros():
    books = pd.DataFrame(
        [
            {"isbn": "POP1", "title": "Popular Classic", "author": "A", "year": 2000, "publisher": "P", "image_url_s": "", "image_url_m": "", "image_url_l": "", "title_norm": "popular classic", "author_norm": "a", "publisher_norm": "p", "title_author_key": "popularclassic__a"},
            {"isbn": "ONE1", "title": "Single Vote Gem", "author": "B", "year": 2001, "publisher": "P", "image_url_s": "", "image_url_m": "", "image_url_l": "", "title_norm": "single vote gem", "author_norm": "b", "publisher_norm": "p", "title_author_key": "singlevotegem__b"},
            {"isbn": "AVG1", "title": "Average Read", "author": "C", "year": 2002, "publisher": "P", "image_url_s": "", "image_url_m": "", "image_url_l": "", "title_norm": "average read", "author_norm": "c", "publisher_norm": "p", "title_author_key": "averageread__c"},
        ]
    )
    rows = [{"User-ID": i, "ISBN": "POP1", "Book-Rating": 9} for i in range(1, 31)]
    rows.extend([{"User-ID": 100 + i, "ISBN": "POP1", "Book-Rating": 0} for i in range(10)])
    rows.extend([{"User-ID": 200 + i, "ISBN": "AVG1", "Book-Rating": 6} for i in range(25)])
    rows.append({"User-ID": 999, "ISBN": "ONE1", "Book-Rating": 10})

    ratings_clean, _ = clean_ratings_df(pd.DataFrame(rows), {"POP1", "ONE1", "AVG1"})
    enriched, meta = compute_popularity_metrics(books, ratings_clean, min_threshold_floor=20)

    pop_row = enriched[enriched["isbn"] == "POP1"].iloc[0]
    one_row = enriched[enriched["isbn"] == "ONE1"].iloc[0]

    assert pop_row["avg_rating"] == 9.0
    assert pop_row["explicit_count"] == 30
    assert pop_row["implicit_count"] == 10
    assert pop_row["weighted_rating"] > one_row["weighted_rating"]
    assert 7.0 <= meta["global_mean_C"] <= 8.5


def test_content_and_collaborative_models_fit_and_recommend():
    isbns = ["B1", "B2", "B3", "B4", "B5", "B6"]
    soups = [
        "Harry Potter Sorcerer Stone author_jk_rowling Scholastic decade_1990s",
        "Harry Potter Chamber Secrets author_jk_rowling Scholastic decade_1990s",
        "The Hobbit author_jrr_tolkien Houghton decade_1930s",
        "Lord of the Rings author_jrr_tolkien Houghton decade_1950s",
        "Dune Messiah author_frank_herbert Chilton decade_1960s",
        "Foundation Empire author_isaac_asimov Gnome decade_1950s",
    ]
    cm = ContentBasedModel.fit(
        isbns=isbns,
        book_soups=soups,
        precompute_mask=np.array([True, True, False, False, False, False]),
        precompute_top_k=3,
        max_features=500,
    )
    sims = cm.similar_to_isbn("B1", top_n=3)
    assert sims[0][0] == "B2"
    exp = explain_content_match(
        {"title": "Harry Potter 1", "author": "J.K. Rowling", "publisher": "Scholastic", "year": 1998},
        {"title": "Harry Potter 2", "author": "J.K. Rowling", "publisher": "Scholastic", "year": 1999},
        0.92,
    )
    assert "Same author" in exp

    # Build collaborative interaction matrix across users
    cf_rows = []
    for uid in range(1, 9):
        for isbn, r in [("B1", 9), ("B2", 9), ("B3", 8), ("B4", 8)]:
            cf_rows.append({"user_id": uid, "isbn": isbn, "rating": r - (uid % 2)})
    for uid in range(9, 17):
        for isbn, r in [("B5", 9), ("B6", 9), ("B3", 5), ("B4", 5)]:
            cf_rows.append({"user_id": uid, "isbn": isbn, "rating": r})

    cf = CollaborativeModel.fit(
        pd.DataFrame(cf_rows), min_book_ratings=4, min_user_ratings=3, n_factors=4, top_k_neighbors=4
    )
    recs = cf.recommend(user_ratings={"B1": 10, "B2": 9}, top_n=4)
    rec_isbns = [r["isbn"] for r in recs]
    assert "B1" not in rec_isbns and "B2" not in rec_isbns
    assert len(rec_isbns) > 0
    pred = cf.predict_rating({"B1": 10, "B2": 9}, "B3")
    assert 1.0 <= pred <= 10.0
