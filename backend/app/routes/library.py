"""User library routes: ratings, favorites, reading lists, and recently viewed books."""
from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy import select

from app.database.models import Favorite, ReadingList, ReadingListItem, RecentlyViewed, UserRating
from app.services.user_service import hydrate_user_library
from app.utils.auth import login_required

library_bp = Blueprint("library", __name__)


@library_bp.get("/api/users/me/library")
@login_required
def get_my_library():
    catalog = current_app.extensions["catalog"]
    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        data = hydrate_user_library(session, catalog, g.current_user_id)
    return jsonify(data), 200


@library_bp.post("/api/ratings")
@login_required
def upsert_rating():
    data = request.get_json(silent=True) or {}
    isbn = str(data.get("isbn", "")).strip().upper()
    try:
        rating_val = int(data.get("rating", 0))
    except (TypeError, ValueError):
        return jsonify({"error": "Rating must be an integer between 1 and 10."}), 400

    if not isbn or rating_val < 1 or rating_val > 10:
        return jsonify({"error": "Valid 'isbn' and 'rating' (1-10) are required."}), 400

    catalog = current_app.extensions["catalog"]
    book = catalog.get_book(isbn)
    if not book:
        return jsonify({"error": f"Book '{isbn}' not found."}), 404

    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        existing = session.scalar(
            select(UserRating).where(
                UserRating.user_id == g.current_user_id, UserRating.isbn == isbn
            )
        )
        if existing:
            existing.rating = rating_val
        else:
            session.add(UserRating(user_id=g.current_user_id, isbn=isbn, rating=rating_val))
        session.commit()

    return jsonify(
        {
            "isbn": isbn,
            "rating": rating_val,
            "book": book,
            "message": "Rating saved.",
        }
    ), 200


@library_bp.get("/api/users/me/ratings")
@login_required
def get_my_ratings():
    catalog = current_app.extensions["catalog"]
    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        data = hydrate_user_library(session, catalog, g.current_user_id)
    return jsonify({"items": data["ratings"]}), 200


@library_bp.delete("/api/ratings/<isbn>")
@login_required
def delete_rating(isbn: str):
    isbn_u = isbn.strip().upper()
    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        row = session.scalar(
            select(UserRating).where(
                UserRating.user_id == g.current_user_id, UserRating.isbn == isbn_u
            )
        )
        if not row:
            return jsonify({"error": "Rating not found."}), 404
        session.delete(row)
        session.commit()
    return jsonify({"deleted": isbn_u}), 200


@library_bp.get("/api/users/me/favorites")
@login_required
def get_favorites():
    catalog = current_app.extensions["catalog"]
    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        data = hydrate_user_library(session, catalog, g.current_user_id)
    return jsonify({"items": data["favorites"]}), 200


@library_bp.post("/api/users/me/favorites")
@login_required
def add_favorite():
    data = request.get_json(silent=True) or {}
    isbn = str(data.get("isbn", "")).strip().upper()
    if not isbn:
        return jsonify({"error": "ISBN is required."}), 400

    catalog = current_app.extensions["catalog"]
    book = catalog.get_book(isbn)
    if not book:
        return jsonify({"error": f"Book '{isbn}' not found."}), 404

    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        existing = session.scalar(
            select(Favorite).where(
                Favorite.user_id == g.current_user_id, Favorite.isbn == isbn
            )
        )
        if not existing:
            session.add(Favorite(user_id=g.current_user_id, isbn=isbn))
            session.commit()

    return jsonify({"isbn": isbn, "book": book, "message": "Added to favorites."}), 201


@library_bp.delete("/api/users/me/favorites/<isbn>")
@login_required
def remove_favorite(isbn: str):
    isbn_u = isbn.strip().upper()
    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        row = session.scalar(
            select(Favorite).where(
                Favorite.user_id == g.current_user_id, Favorite.isbn == isbn_u
            )
        )
        if not row:
            return jsonify({"error": "Favorite not found."}), 404
        session.delete(row)
        session.commit()
    return jsonify({"removed": isbn_u}), 200


@library_bp.get("/api/users/me/recently-viewed")
@login_required
def get_recently_viewed():
    catalog = current_app.extensions["catalog"]
    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        data = hydrate_user_library(session, catalog, g.current_user_id)
    return jsonify({"items": data["recently_viewed"]}), 200


@library_bp.post("/api/users/me/recently-viewed")
@login_required
def record_recently_viewed():
    data = request.get_json(silent=True) or {}
    isbn = str(data.get("isbn", "")).strip().upper()
    if not isbn:
        return jsonify({"error": "ISBN is required."}), 400

    catalog = current_app.extensions["catalog"]
    if not catalog.get_book(isbn):
        return jsonify({"error": f"Book '{isbn}' not found."}), 404

    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        existing = session.scalar(
            select(RecentlyViewed).where(
                RecentlyViewed.user_id == g.current_user_id, RecentlyViewed.isbn == isbn
            )
        )
        if existing:
            from app.database.models import utc_now

            existing.viewed_at = utc_now()
        else:
            session.add(RecentlyViewed(user_id=g.current_user_id, isbn=isbn))
        session.commit()
    return jsonify({"recorded": isbn}), 200


@library_bp.get("/api/users/me/lists")
@login_required
def get_reading_lists():
    catalog = current_app.extensions["catalog"]
    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        data = hydrate_user_library(session, catalog, g.current_user_id)
    return jsonify({"lists": data["reading_lists"]}), 200


@library_bp.post("/api/users/me/lists")
@login_required
def create_reading_list():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    description = str(data.get("description", "")).strip()[:400]
    if len(name) < 2:
        return jsonify({"error": "Reading list name must be at least 2 characters."}), 400

    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        lst = ReadingList(user_id=g.current_user_id, name=name[:120], description=description)
        session.add(lst)
        session.commit()
        session.refresh(lst)
        return jsonify(
            {
                "list": {
                    "id": lst.id,
                    "name": lst.name,
                    "description": lst.description,
                    "created_at": lst.created_at.isoformat() if lst.created_at else None,
                    "items": [],
                }
            }
        ), 201


@library_bp.delete("/api/users/me/lists/<int:list_id>")
@login_required
def delete_reading_list(list_id: int):
    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        lst = session.scalar(
            select(ReadingList).where(
                ReadingList.id == list_id, ReadingList.user_id == g.current_user_id
            )
        )
        if not lst:
            return jsonify({"error": "Reading list not found."}), 404
        session.delete(lst)
        session.commit()
    return jsonify({"deleted_list_id": list_id}), 200


@library_bp.post("/api/users/me/lists/<int:list_id>/items")
@login_required
def add_item_to_reading_list(list_id: int):
    data = request.get_json(silent=True) or {}
    isbn = str(data.get("isbn", "")).strip().upper()
    notes = str(data.get("notes", "")).strip()[:300]
    if not isbn:
        return jsonify({"error": "ISBN is required."}), 400

    catalog = current_app.extensions["catalog"]
    book = catalog.get_book(isbn)
    if not book:
        return jsonify({"error": f"Book '{isbn}' not found."}), 404

    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        lst = session.scalar(
            select(ReadingList).where(
                ReadingList.id == list_id, ReadingList.user_id == g.current_user_id
            )
        )
        if not lst:
            return jsonify({"error": "Reading list not found."}), 404

        existing = session.scalar(
            select(ReadingListItem).where(
                ReadingListItem.list_id == list_id, ReadingListItem.isbn == isbn
            )
        )
        if existing:
            existing.notes = notes
        else:
            session.add(ReadingListItem(list_id=list_id, isbn=isbn, notes=notes))
        session.commit()

    return jsonify({"list_id": list_id, "isbn": isbn, "book": book}), 201


@library_bp.delete("/api/users/me/lists/<int:list_id>/items/<isbn>")
@login_required
def remove_item_from_reading_list(list_id: int, isbn: str):
    isbn_u = isbn.strip().upper()
    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        lst = session.scalar(
            select(ReadingList).where(
                ReadingList.id == list_id, ReadingList.user_id == g.current_user_id
            )
        )
        if not lst:
            return jsonify({"error": "Reading list not found."}), 404
        item = session.scalar(
            select(ReadingListItem).where(
                ReadingListItem.list_id == list_id, ReadingListItem.isbn == isbn_u
            )
        )
        if not item:
            return jsonify({"error": "Book not in reading list."}), 404
        session.delete(item)
        session.commit()
    return jsonify({"removed": isbn_u, "list_id": list_id}), 200
