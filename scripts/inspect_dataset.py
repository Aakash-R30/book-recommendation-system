"""Inspect raw Kaggle Book Recommendation CSV files and emit real dataset statistics."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
REPORT_PATH = PROJECT_ROOT / "data" / "raw_inspection_report.json"


def inspect_csvs() -> dict:
    books = pd.read_csv(RAW_DIR / "Books.csv", low_memory=False)
    ratings = pd.read_csv(RAW_DIR / "Ratings.csv", low_memory=False)
    users = pd.read_csv(RAW_DIR / "Users.csv", low_memory=False)

    books_isbn_set = set(books["ISBN"].astype(str).str.strip())
    ratings_isbn_set = set(ratings["ISBN"].astype(str).str.strip())
    users_id_set = set(users["User-ID"])
    ratings_uid_set = set(ratings["User-ID"])

    explicit_ratings = ratings[ratings["Book-Rating"] > 0]
    implicit_ratings = ratings[ratings["Book-Rating"] == 0]

    year_num = pd.to_numeric(books["Year-Of-Publication"], errors="coerce")
    age_num = pd.to_numeric(users["Age"], errors="coerce")

    report = {
        "books": {
            "rows": int(len(books)),
            "columns": list(books.columns),
            "dtypes": {k: str(v) for k, v in books.dtypes.items()},
            "null_counts": {k: int(v) for k, v in books.isna().sum().items()},
            "duplicate_isbn_count": int(books["ISBN"].duplicated().sum()),
            "duplicate_title_author_count": int(
                books.duplicated(subset=["Book-Title", "Book-Author"]).sum()
            ),
            "unique_authors": int(books["Book-Author"].nunique(dropna=True)),
            "unique_publishers": int(books["Publisher"].nunique(dropna=True)),
            "non_numeric_years": int(year_num.isna().sum()),
            "year_min_valid": int(year_num[(year_num >= 1400) & (year_num <= 2026)].min()),
            "year_max_valid": int(year_num[(year_num >= 1400) & (year_num <= 2026)].max()),
            "year_zero_or_out_of_range": int(((year_num == 0) | (year_num < 1400) | (year_num > 2026)).sum()),
        },
        "ratings": {
            "rows": int(len(ratings)),
            "columns": list(ratings.columns),
            "dtypes": {k: str(v) for k, v in ratings.dtypes.items()},
            "null_counts": {k: int(v) for k, v in ratings.isna().sum().items()},
            "duplicate_user_isbn_pairs": int(
                ratings.duplicated(subset=["User-ID", "ISBN"]).sum()
            ),
            "unique_users": int(ratings["User-ID"].nunique()),
            "unique_isbns": int(ratings["ISBN"].nunique()),
            "explicit_count_gt_0": int(len(explicit_ratings)),
            "implicit_count_eq_0": int(len(implicit_ratings)),
            "explicit_mean": round(float(explicit_ratings["Book-Rating"].mean()), 4),
            "rating_value_counts": {
                str(int(k)): int(v)
                for k, v in ratings["Book-Rating"].value_counts().sort_index().items()
            },
            "isbns_present_in_books_csv": int(
                ratings["ISBN"].astype(str).str.strip().isin(books_isbn_set).sum()
            ),
            "isbns_missing_from_books_csv": int(
                (~ratings["ISBN"].astype(str).str.strip().isin(books_isbn_set)).sum()
            ),
        },
        "users": {
            "rows": int(len(users)),
            "columns": list(users.columns),
            "dtypes": {k: str(v) for k, v in users.dtypes.items()},
            "null_counts": {k: int(v) for k, v in users.isna().sum().items()},
            "duplicate_user_ids": int(users["User-ID"].duplicated().sum()),
            "age_invalid_lt_5_or_gt_110": int(((age_num < 5) | (age_num > 110)).sum()),
            "users_with_ratings": int(len(users_id_set.intersection(ratings_uid_set))),
        },
        "relationship_overlap": {
            "books_with_any_rating": int(len(books_isbn_set.intersection(ratings_isbn_set))),
            "unique_rated_isbns_not_in_books": int(len(ratings_isbn_set - books_isbn_set)),
        },
    }
    return report


def main() -> None:
    report = inspect_csvs()
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
