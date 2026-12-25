"""Book catalog, smart search, comparison, facets, and onboarding seed routes."""
from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy import select

from app.database.models import Favorite, UserRating
from app.utils.auth import optional_auth

books_bp = Blueprint("books", __name__)


def _parse_int(val: str | None) -> int | None:
    if val is None or not str(val).strip():
        return None
    try:
        return int(val)
    except ValueError:
        return None


def _parse_float(val: str | None) -> float | None:
    if val is None or not str(val).strip():
        return None
    try:
        return float(val)
    except ValueError:
        return None


@books_bp.get("/api/books")
@books_bp.get("/api/search")
def list_or_search_books():
    catalog = current_app.extensions["catalog"]
    q = request.args.get("q", "")
    author = request.args.get("author", "")
    publisher = request.args.get("publisher", "")
    year_min = _parse_int(request.args.get("year_min"))
    year_max = _parse_int(request.args.get("year_max"))
    min_rating = _parse_float(request.args.get("min_rating"))
    min_votes = _parse_int(request.args.get("min_votes"))
    sort_by = request.args.get("sort_by", "popularity")
    page = _parse_int(request.args.get("page")) or 1
    per_page = _parse_int(request.args.get("per_page")) or 24

    result = catalog.search_books(
        q=q,
        author=author,
        publisher=publisher,
        year_min=year_min,
        year_max=year_max,
        min_rating=min_rating,
        min_votes=min_votes,
        sort_by=sort_by,
        page=page,
        per_page=per_page,
    )
    return jsonify(result), 200


@books_bp.get("/api/books/facets")
def get_facets():
    catalog = current_app.extensions["catalog"]
    return jsonify(catalog.get_facets()), 200


@books_bp.get("/api/books/compare")
def compare_books():
    catalog = current_app.extensions["catalog"]
    raw_isbns = request.args.get("isbns", "")
    isbn_list = [x.strip().upper() for x in raw_isbns.split(",") if x.strip()][:6]
    if len(isbn_list) < 2:
        return jsonify({"error": "Provide at least 2 ISBNs separated by commas (?isbns=...)."}), 400

    book_map = catalog.get_books_batch(isbn_list)
    books = [book_map[i] for i in isbn_list if i in book_map]
    return jsonify({"books": books, "count": len(books)}), 200


@books_bp.get("/api/books/<isbn>")
@optional_auth
def get_book_detail(isbn: str):
    catalog = current_app.extensions["catalog"]
    book = catalog.get_book(isbn)
    if not book:
        return jsonify({"error": f"Book with ISBN '{isbn}' was not found."}), 404

    user_state: dict[str, object] = {"user_rating": None, "is_favorite": False}
    if g.current_user_id is not None:
        session_factory = current_app.extensions["db_session"]
        with session_factory() as session:
            rating_row = session.scalar(
                select(UserRating).where(
                    UserRating.user_id == g.current_user_id,
                    UserRating.isbn == book["isbn"],
                )
            )
            fav_row = session.scalar(
                select(Favorite).where(
                    Favorite.user_id == g.current_user_id,
                    Favorite.isbn == book["isbn"],
                )
            )
            user_state["user_rating"] = int(rating_row.rating) if rating_row else None
            user_state["is_favorite"] = fav_row is not None

    return jsonify({"book": book, "user_state": user_state}), 200


@books_bp.get("/api/onboarding/seeds")
def get_onboarding_seeds():
    engine = current_app.extensions["rec_engine"]
    catalog = current_app.extensions["catalog"]
    facets = catalog.get_facets()
    interest_topics = [
        "Mystery & Thriller",
        "Science Fiction & Fantasy",
        "Historical Fiction",
        "Classic Literature",
        "Psychology & Philosophy",
        "Biography & Memoir",
        "Adventure & Harry Potter",
        "Romance & Drama",
        "Horror & Suspense",
        "Science & Technology",
    ]
    return jsonify(
        {
            "books": engine.onboarding_seeds[:24],
            "top_authors": facets["top_authors"][:24],
            "interest_topics": interest_topics,
        }
    ), 200
