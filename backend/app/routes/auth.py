"""Authentication, user profile, preferences, and interactive onboarding routes."""
from __future__ import annotations

import json
import re

from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy import select

from app.database.models import User, UserRating
from app.services.user_service import get_user_context, serialize_user
from app.utils.auth import create_access_token, hash_password, login_required, verify_password

auth_bp = Blueprint("auth", __name__)

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@auth_bp.post("/api/auth/register")
def register():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    if len(name) < 2:
        return jsonify({"error": "Name must be at least 2 characters."}), 400
    if not _EMAIL_RE.match(email):
        return jsonify({"error": "Valid email address is required."}), 400
    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters."}), 400

    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        existing = session.scalar(select(User).where(User.email == email))
        if existing:
            return jsonify({"error": "An account with this email already exists."}), 409

        user = User(
            name=name,
            email=email,
            password_hash=hash_password(password),
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        token = create_access_token(user.id, user.email)
        return jsonify({"token": token, "user": serialize_user(user)}), 201


@auth_bp.post("/api/auth/login")
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        user = session.scalar(select(User).where(User.email == email))
        if not user or not verify_password(password, user.password_hash):
            return jsonify({"error": "Invalid email or password."}), 401

        token = create_access_token(user.id, user.email)
        return jsonify({"token": token, "user": serialize_user(user)}), 200


@auth_bp.get("/api/users/me")
@login_required
def get_me():
    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        ctx = get_user_context(session, g.current_user_id)
        if not ctx:
            return jsonify({"error": "User not found"}), 404
        return jsonify(
            {
                "user": ctx["user"],
                "stats": {
                    "ratings_count": len(ctx["ratings"]),
                    "helpful_feedback_count": len(ctx["liked_feedback"]),
                },
            }
        ), 200


@auth_bp.put("/api/users/me/preferences")
@login_required
def update_preferences():
    data = request.get_json(silent=True) or {}
    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        user = session.get(User, g.current_user_id)
        if not user:
            return jsonify({"error": "User not found"}), 404

        if "name" in data and str(data["name"]).strip():
            user.name = str(data["name"]).strip()[:120]
        if "favorite_authors" in data and isinstance(data["favorite_authors"], list):
            clean_authors = [str(a).strip() for a in data["favorite_authors"] if str(a).strip()][:20]
            user.favorite_authors_json = json.dumps(clean_authors)
        if "interests" in data and isinstance(data["interests"], list):
            clean_interests = [str(i).strip() for i in data["interests"] if str(i).strip()][:20]
            user.interests_json = json.dumps(clean_interests)

        session.commit()
        session.refresh(user)
        return jsonify({"user": serialize_user(user)}), 200


@auth_bp.post("/api/users/me/onboarding")
@login_required
def submit_onboarding():
    """Save onboarding authors, topic interests, and initial book ratings in one transaction."""
    data = request.get_json(silent=True) or {}
    favorite_authors = [
        str(a).strip() for a in data.get("favorite_authors", []) if str(a).strip()
    ][:20]
    interests = [str(i).strip() for i in data.get("interests", []) if str(i).strip()][:20]
    initial_ratings = data.get("ratings", [])

    catalog = current_app.extensions["catalog"]
    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        user = session.get(User, g.current_user_id)
        if not user:
            return jsonify({"error": "User not found"}), 404

        user.favorite_authors_json = json.dumps(favorite_authors)
        user.interests_json = json.dumps(interests)
        user.onboarding_completed = True

        saved_ratings = 0
        if isinstance(initial_ratings, list):
            for entry in initial_ratings:
                if not isinstance(entry, dict):
                    continue
                isbn = str(entry.get("isbn", "")).strip().upper()
                try:
                    rating_val = int(entry.get("rating", 0))
                except (TypeError, ValueError):
                    continue
                if not isbn or rating_val < 1 or rating_val > 10:
                    continue
                if not catalog.get_book(isbn):
                    continue

                existing = session.scalar(
                    select(UserRating).where(
                        UserRating.user_id == user.id, UserRating.isbn == isbn
                    )
                )
                if existing:
                    existing.rating = rating_val
                else:
                    session.add(UserRating(user_id=user.id, isbn=isbn, rating=rating_val))
                saved_ratings += 1

        session.commit()
        session.refresh(user)
        return jsonify(
            {
                "user": serialize_user(user),
                "saved_ratings": saved_ratings,
                "message": "Onboarding preferences saved and recommendation profile initialized.",
            }
        ), 200
