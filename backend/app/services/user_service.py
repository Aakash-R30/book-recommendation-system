"""Database user data service: ratings, preferences, feedback, favorites, and reading lists."""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.catalog import CatalogStore
from app.database.models import (
    Favorite,
    ReadingList,
    ReadingListItem,
    RecentlyViewed,
    RecommendationFeedback,
    User,
    UserRating,
)


def serialize_user(user: User) -> dict[str, Any]:
    """Serialize User ORM safely without ever exposing password_hash."""
    try:
        fav_authors = json.loads(user.favorite_authors_json or "[]")
    except ValueError:
        fav_authors = []
    try:
        interests = json.loads(user.interests_json or "[]")
    except ValueError:
        interests = []

    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "favorite_authors": fav_authors,
        "interests": interests,
        "onboarding_completed": bool(user.onboarding_completed),
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


def get_user_context(session: Session, user_id: int) -> dict[str, Any] | None:
    """Gather user profile, explicit ratings map, and feedback signals for recommendation engine."""
    user = session.get(User, user_id)
    if user is None:
        return None

    ratings_rows = session.scalars(
        select(UserRating).where(UserRating.user_id == user_id)
    ).all()
    ratings_map = {r.isbn: int(r.rating) for r in ratings_rows}

    feedback_rows = session.scalars(
        select(RecommendationFeedback).where(RecommendationFeedback.user_id == user_id)
    ).all()
    liked_fb = [f.isbn for f in feedback_rows if f.is_helpful]
    disliked_fb = {f.isbn for f in feedback_rows if not f.is_helpful}

    profile = serialize_user(user)
    return {
        "user": profile,
        "ratings": ratings_map,
        "liked_feedback": liked_fb,
        "disliked_feedback": disliked_fb,
    }


def hydrate_user_library(
    session: Session, catalog: CatalogStore, user_id: int
) -> dict[str, Any]:
    """Fetch user's favorites, rated books, reading lists, and recently viewed items hydrated with catalog metadata."""
    favs = session.scalars(
        select(Favorite).where(Favorite.user_id == user_id).order_by(Favorite.created_at.desc())
    ).all()
    ratings = session.scalars(
        select(UserRating).where(UserRating.user_id == user_id).order_by(UserRating.updated_at.desc())
    ).all()
    recents = session.scalars(
        select(RecentlyViewed)
        .where(RecentlyViewed.user_id == user_id)
        .order_by(RecentlyViewed.viewed_at.desc())
        .limit(20)
    ).all()
    lists = session.scalars(
        select(ReadingList).where(ReadingList.user_id == user_id).order_by(ReadingList.created_at.desc())
    ).all()

    all_isbns: list[str] = (
        [f.isbn for f in favs]
        + [r.isbn for r in ratings]
        + [rv.isbn for rv in recents]
        + [item.isbn for lst in lists for item in lst.items]
    )
    book_map = catalog.get_books_batch(all_isbns)

    return {
        "favorites": [
            {**book_map[f.isbn], "saved_at": f.created_at.isoformat()}
            for f in favs
            if f.isbn in book_map
        ],
        "ratings": [
            {
                **book_map[r.isbn],
                "user_rating": int(r.rating),
                "rated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in ratings
            if r.isbn in book_map
        ],
        "recently_viewed": [
            {**book_map[rv.isbn], "viewed_at": rv.viewed_at.isoformat()}
            for rv in recents
            if rv.isbn in book_map
        ],
        "reading_lists": [
            {
                "id": lst.id,
                "name": lst.name,
                "description": lst.description,
                "created_at": lst.created_at.isoformat() if lst.created_at else None,
                "items": [
                    {
                        **book_map[item.isbn],
                        "notes": item.notes,
                        "added_at": item.added_at.isoformat() if item.added_at else None,
                    }
                    for item in lst.items
                    if item.isbn in book_map
                ],
            }
            for lst in lists
        ],
    }
