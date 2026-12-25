"""Data cleaning, normalization, and Bayesian popularity scoring for Book-Crossing Kaggle dataset."""
from __future__ import annotations

import html
import re
from typing import Any

import numpy as np
import pandas as pd

CURRENT_MAX_YEAR = 2026
MIN_VALID_YEAR = 1800
VALID_MIN_AGE = 5
VALID_MAX_AGE = 105

_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_MULTI_SPACE_RE = re.compile(r"\s+")


def normalize_text(value: Any) -> str:
    """Unescape HTML entities, normalize whitespace, and strip."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return ""
    text = html.unescape(str(value)).strip()
    return _MULTI_SPACE_RE.sub(" ", text)


def normalize_slug(value: Any) -> str:
    """Lowercase alphanumeric slug for deduplication and exact author/publisher tokens."""
    text = normalize_text(value).lower()
    return _NON_ALNUM_RE.sub("_", text).strip("_")


def make_title_author_key(title: str, author: str) -> str:
    """Canonical edition key to deduplicate multiple ISBN editions of the same book."""
    t_clean = re.sub(r"\([^)]*\)", "", title.lower())
    t_slug = _NON_ALNUM_RE.sub("", t_clean)
    a_slug = _NON_ALNUM_RE.sub("", author.lower())
    return f"{t_slug}__{a_slug}" if t_slug else a_slug


def upgrade_image_url(url: Any) -> str:
    """Convert legacy HTTP Amazon cover URLs to HTTPS so browsers do not block mixed content."""
    text = normalize_text(url)
    if not text or text.lower() == "nan":
        return ""
    if text.startswith("http://images.amazon.com/"):
        return text.replace("http://images.amazon.com/", "https://images-na.ssl-images-amazon.com/", 1)
    if text.startswith("http://"):
        return "https://" + text[len("http://"):]
    return text


def build_book_soup(title: str, author: str, publisher: str, year: int | None) -> str:
    """Construct metadata text representation strictly from real Kaggle fields (no invented genres)."""
    author_slug = normalize_slug(author)
    pub_slug = normalize_slug(publisher)
    decade_tok = f"decade_{(year // 10) * 10}s" if year is not None else ""
    parts = [
        title,
        title,
        author,
        f"author_{author_slug}" if author_slug else "",
        f"author_{author_slug}" if author_slug else "",
        publisher,
        f"pub_{pub_slug}" if pub_slug else "",
        decade_tok,
    ]
    return " ".join(p for p in parts if p)


def clean_books_df(books_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Clean Books.csv: repair shifted rows, handle missing metadata, validate years, normalize ISBNs."""
    df = books_df.copy()
    raw_rows = len(df)

    # Repair semicolon-shifted Book-Crossing CSV rows where Book-Author shifted into Year-Of-Publication
    year_numeric_probe = pd.to_numeric(df["Year-Of-Publication"], errors="coerce")
    shifted_mask = year_numeric_probe.isna() & df["Book-Title"].astype(str).str.contains(";", na=False)
    repaired_shifted_rows = int(shifted_mask.sum())

    if repaired_shifted_rows > 0:
        for idx in df.index[shifted_mask]:
            raw_title = str(df.at[idx, "Book-Title"])
            split_parts = raw_title.rsplit(";", 1)
            fixed_title = split_parts[0].replace('\\"', '"').rstrip('"').strip()
            fixed_author = split_parts[1].strip('" ').strip() if len(split_parts) > 1 else "Unknown Author"
            fixed_year = df.at[idx, "Book-Author"]
            fixed_publisher = df.at[idx, "Year-Of-Publication"]
            fixed_img_s = df.at[idx, "Publisher"]
            fixed_img_m = df.at[idx, "Image-URL-S"]
            fixed_img_l = df.at[idx, "Image-URL-M"]

            df.at[idx, "Book-Title"] = fixed_title
            df.at[idx, "Book-Author"] = fixed_author
            df.at[idx, "Year-Of-Publication"] = fixed_year
            df.at[idx, "Publisher"] = fixed_publisher
            df.at[idx, "Image-URL-S"] = fixed_img_s
            df.at[idx, "Image-URL-M"] = fixed_img_m
            df.at[idx, "Image-URL-L"] = fixed_img_l

    df["isbn"] = df["ISBN"].astype(str).str.strip().str.upper()
    df = df[df["isbn"].str.len() > 0].copy()
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["isbn"], keep="first").reset_index(drop=True)
    duplicate_isbns_removed = before_dedup - len(df)

    df["title"] = df["Book-Title"].map(normalize_text)
    df = df[df["title"].str.len() > 0].copy()

    missing_authors_filled = int(df["Book-Author"].isna().sum() + (df["Book-Author"].astype(str).str.strip() == "").sum())
    missing_publishers_filled = int(df["Publisher"].isna().sum() + (df["Publisher"].astype(str).str.strip() == "").sum())

    df["author"] = df["Book-Author"].map(normalize_text)
    df.loc[df["author"] == "", "author"] = "Unknown Author"
    all_caps_author = (df["author"] != "Unknown Author") & (df["author"].str.len() > 3) & (df["author"] == df["author"].str.upper())
    df.loc[all_caps_author, "author"] = df.loc[all_caps_author, "author"].str.title()

    df["publisher"] = df["Publisher"].map(normalize_text)
    df.loc[df["publisher"] == "", "publisher"] = "Unknown Publisher"

    years = pd.to_numeric(df["Year-Of-Publication"], errors="coerce")
    invalid_year_mask = years.isna() | (years < MIN_VALID_YEAR) | (years > CURRENT_MAX_YEAR)
    invalid_years_nullified = int(invalid_year_mask.sum())
    df["year"] = years.where(~invalid_year_mask, np.nan).astype("Int64")

    df["image_url_s"] = df["Image-URL-S"].map(upgrade_image_url)
    df["image_url_m"] = df["Image-URL-M"].map(upgrade_image_url)
    df["image_url_l"] = df["Image-URL-L"].map(upgrade_image_url)
    # Fallback chain within available URL sizes
    df.loc[df["image_url_l"] == "", "image_url_l"] = df["image_url_m"]
    df.loc[df["image_url_l"] == "", "image_url_l"] = df["image_url_s"]

    df["title_norm"] = df["title"].str.lower()
    df["author_norm"] = df["author"].str.lower()
    df["publisher_norm"] = df["publisher"].str.lower()
    df["title_author_key"] = [
        make_title_author_key(t, a) for t, a in zip(df["title"], df["author"])
    ]
    df["book_soup"] = [
        build_book_soup(t, a, p, int(y) if pd.notna(y) else None)
        for t, a, p, y in zip(df["title"], df["author"], df["publisher"], df["year"])
    ]

    cleaned = df[
        [
            "isbn",
            "title",
            "author",
            "year",
            "publisher",
            "image_url_s",
            "image_url_m",
            "image_url_l",
            "title_norm",
            "author_norm",
            "publisher_norm",
            "title_author_key",
            "book_soup",
        ]
    ].reset_index(drop=True)

    stats = {
        "raw_books": raw_rows,
        "cleaned_books": int(len(cleaned)),
        "repaired_shifted_rows": repaired_shifted_rows,
        "duplicate_isbns_removed": int(duplicate_isbns_removed),
        "missing_authors_filled": missing_authors_filled,
        "missing_publishers_filled": missing_publishers_filled,
        "invalid_years_nullified": invalid_years_nullified,
    }
    return cleaned, stats


def clean_users_df(users_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Clean Users.csv: normalize User-ID, extract country from Location, sanitize Age."""
    df = users_df.copy()
    raw_users = len(df)
    df["user_id"] = pd.to_numeric(df["User-ID"], errors="coerce")
    df = df.dropna(subset=["user_id"]).copy()
    df["user_id"] = df["user_id"].astype("int64")
    df = df.drop_duplicates(subset=["user_id"], keep="first").reset_index(drop=True)

    ages = pd.to_numeric(df["Age"], errors="coerce")
    invalid_age_mask = ages.isna() | (ages < VALID_MIN_AGE) | (ages > VALID_MAX_AGE)
    df["age"] = ages.where(~invalid_age_mask, np.nan).astype("Float32")

    df["location"] = df["Location"].map(normalize_text)
    df["country"] = (
        df["location"]
        .str.split(",")
        .str[-1]
        .str.strip()
        .str.lower()
        .replace({"": "unknown", "n/a": "unknown"})
    )

    stats = {
        "raw_users": int(raw_users),
        "cleaned_users": int(len(df)),
        "valid_ages": int(df["age"].notna().sum()),
        "null_or_invalid_ages": int(df["age"].isna().sum()),
    }
    return df[["user_id", "location", "country", "age"]], stats


def clean_ratings_df(
    ratings_df: pd.DataFrame, valid_isbns: set[str]
) -> tuple[pd.DataFrame, dict[str, int]]:
    """Clean Ratings.csv: align ISBNs to cleaned catalog, enforce 0..10 range, deduplicate."""
    df = ratings_df.copy()
    raw_ratings = len(df)
    df["isbn"] = df["ISBN"].astype(str).str.strip().str.upper()
    df["user_id"] = pd.to_numeric(df["User-ID"], errors="coerce")
    df["rating"] = pd.to_numeric(df["Book-Rating"], errors="coerce")

    df = df.dropna(subset=["user_id", "rating"]).copy()
    df["user_id"] = df["user_id"].astype("int64")
    df["rating"] = df["rating"].astype("int8")

    valid_range_mask = (df["rating"] >= 0) & (df["rating"] <= 10)
    df = df[valid_range_mask].copy()

    in_catalog_mask = df["isbn"].isin(valid_isbns)
    dropped_orphan_isbns = int((~in_catalog_mask).sum())
    df = df[in_catalog_mask].copy()

    before_dedup = len(df)
    df = df.drop_duplicates(subset=["user_id", "isbn"], keep="last").reset_index(drop=True)
    duplicates_removed = before_dedup - len(df)

    explicit_count = int((df["rating"] > 0).sum())
    implicit_count = int((df["rating"] == 0).sum())

    stats = {
        "raw_ratings": int(raw_ratings),
        "cleaned_ratings_in_catalog": int(len(df)),
        "dropped_orphan_isbn_ratings": dropped_orphan_isbns,
        "duplicate_user_isbn_removed": int(duplicates_removed),
        "explicit_ratings": explicit_count,
        "implicit_interactions": implicit_count,
        "unique_active_users": int(df["user_id"].nunique()),
        "unique_rated_books": int(df["isbn"].nunique()),
    }
    return df[["user_id", "isbn", "rating"]], stats


def compute_popularity_metrics(
    books_df: pd.DataFrame,
    ratings_df: pd.DataFrame,
    min_threshold_floor: int = 20,
    quantile: float = 0.95,
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Compute explicit/implicit counts, average rating R, global mean C, threshold m, and Bayesian weighted rating."""
    explicit = ratings_df[ratings_df["rating"] > 0]
    implicit = ratings_df[ratings_df["rating"] == 0]

    explicit_agg = (
        explicit.groupby("isbn")["rating"]
        .agg(explicit_count="count", avg_rating="mean")
        .reset_index()
    )
    implicit_agg = (
        implicit.groupby("isbn")["rating"]
        .agg(implicit_count="count")
        .reset_index()
    )

    merged = books_df.merge(explicit_agg, on="isbn", how="left").merge(
        implicit_agg, on="isbn", how="left"
    )
    merged["explicit_count"] = merged["explicit_count"].fillna(0).astype("int32")
    merged["implicit_count"] = merged["implicit_count"].fillna(0).astype("int32")
    merged["total_interactions"] = (
        merged["explicit_count"] + merged["implicit_count"]
    ).astype("int32")
    merged["avg_rating"] = merged["avg_rating"].fillna(0.0).astype("float32")

    rated_only = merged[merged["explicit_count"] > 0]
    global_mean_c = float(explicit["rating"].mean()) if len(explicit) > 0 else 0.0
    quantile_val = (
        int(np.ceil(rated_only["explicit_count"].quantile(quantile)))
        if len(rated_only) > 0
        else min_threshold_floor
    )
    min_threshold_m = float(max(min_threshold_floor, quantile_val))

    v = merged["explicit_count"].astype("float64")
    r = merged["avg_rating"].astype("float64")
    weighted = np.where(
        v > 0,
        (v / (v + min_threshold_m)) * r + (min_threshold_m / (v + min_threshold_m)) * global_mean_c,
        0.0,
    )
    merged["weighted_rating"] = np.round(weighted, 6).astype("float32")

    # Popularity rank score blends Bayesian weighted rating with log interaction volume
    # so widely-read classics rank cleanly alongside high-average gems
    merged["popularity_score"] = np.where(
        v > 0,
        merged["weighted_rating"] + 0.12 * np.log1p(merged["total_interactions"]),
        0.0,
    ).astype("float32")

    meta = {
        "global_mean_C": round(global_mean_c, 6),
        "min_rating_threshold_m": float(min_threshold_m),
        "total_explicit_ratings": int(len(explicit)),
        "total_implicit_interactions": int(len(implicit)),
        "books_with_explicit_ratings": int((merged["explicit_count"] > 0).sum()),
    }
    return merged, meta
