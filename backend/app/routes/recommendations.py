"""Recommendation endpoints: Popularity, Content-Based, Collaborative, Hybrid, Similar & Feedback."""
from __future__ import annotations

from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy import select

from app.database.models import RecommendationFeedback
from app.services.user_service import get_user_context
from app.utils.auth import login_required, optional_auth

recommendations_bp = Blueprint("recommendations", __name__)


def _parse_limit(default: int = 16, max_limit: int = 40) -> int:
    raw = request.args.get("limit")
    if not raw:
        return default
    try:
        return min(max(1, int(raw)), max_limit)
    except ValueError:
        return default


def _parse_offset() -> int:
    raw = request.args.get("offset", "0")
    try:
        return max(0, int(raw))
    except ValueError:
        return 0


@recommendations_bp.get("/api/recommendations/popular")
def get_popular_recommendations():
    engine = current_app.extensions["rec_engine"]
    limit = _parse_limit(20)
    offset = _parse_offset()
    min_ratings = request.args.get("min_ratings")
    min_r_int = int(min_ratings) if (min_ratings and min_ratings.isdigit()) else None
    result = engine.recommend_popular(limit=limit, offset=offset, min_ratings=min_r_int)
    return jsonify(result), 200


@recommendations_bp.get("/api/recommendations/content-based/<isbn>")
def get_content_based_by_book(isbn: str):
    engine = current_app.extensions["rec_engine"]
    limit = _parse_limit(12)
    result = engine.recommend_content_for_book(isbn=isbn, limit=limit)
    if result.get("source_book") is None:
        return jsonify({"error": f"Book '{isbn}' not found."}), 404
    return jsonify(result), 200


@recommendations_bp.get("/api/recommendations/content-based/user/<user_id>")
@optional_auth
def get_content_based_by_user(user_id: str):
    engine = current_app.extensions["rec_engine"]
    limit = _parse_limit(16)
    app_ctx, kaggle_uid, err = _resolve_target_user_context(user_id)
    if err:
        return jsonify({"error": err[0]}), err[1]

    if kaggle_uid is not None and engine.cf_model is not None:
        k_ratings = engine.cf_model.get_kaggle_user_ratings(kaggle_uid)
        result = engine.recommend_content_for_user(
            user_ratings={k: int(v) for k, v in k_ratings.items()}, limit=limit
        )
        result["target_user"] = {"type": "kaggle_user", "user_id": kaggle_uid}
        return jsonify(result), 200

    assert app_ctx is not None
    u_prof = app_ctx.get("user", {})
    result = engine.recommend_content_for_user(
        user_ratings=app_ctx["ratings"],
        favorite_authors=u_prof.get("favorite_authors", []),
        interests=u_prof.get("interests", []),
        exclude_isbns=app_ctx.get("disliked_feedback", set()),
        limit=limit,
    )
    result["target_user"] = {"type": "app_user", "user_id": user_id}
    return jsonify(result), 200


@recommendations_bp.get("/api/recommendations/similar/<isbn>")
def get_similar_books(isbn: str):
    engine = current_app.extensions["rec_engine"]
    limit = _parse_limit(12)
    result = engine.recommend_similar(isbn=isbn, limit=limit)
    if result.get("source_book") is None:
        return jsonify({"error": f"Book '{isbn}' not found."}), 404
    return jsonify(result), 200


def _resolve_target_user_context(user_ref: str):
    """Resolve 'me' (authenticated user) or numeric Kaggle User-ID / App user_id."""
    engine = current_app.extensions["rec_engine"]
    session_factory = current_app.extensions["db_session"]

    if user_ref == "me":
        if g.current_user_id is None:
            return None, None, ("Authentication required for 'me'.", 401)
        with session_factory() as session:
            ctx = get_user_context(session, g.current_user_id)
            if not ctx:
                return None, None, ("Authenticated user not found.", 404)
            return ctx, None, None

    try:
        numeric_id = int(user_ref)
    except ValueError:
        return None, None, ("user_id must be 'me' or an integer user identifier.", 400)

    # Check Kaggle benchmark user subspace first if numeric_id is a known Kaggle User-ID
    if engine.cf_model and numeric_id in engine.cf_model.user_to_idx:
        return None, numeric_id, None

    # Otherwise check App DB user
    with session_factory() as session:
        ctx = get_user_context(session, numeric_id)
        if ctx:
            return ctx, None, None

    # Cold-start fallback for unknown numeric user IDs
    return {"user": {"favorite_authors": [], "interests": []}, "ratings": {}, "liked_feedback": [], "disliked_feedback": set()}, None, None


@recommendations_bp.get("/api/recommendations/collaborative/<user_id>")
@optional_auth
def get_collaborative_recommendations(user_id: str):
    engine = current_app.extensions["rec_engine"]
    limit = _parse_limit(16)
    app_ctx, kaggle_uid, err = _resolve_target_user_context(user_id)
    if err:
        return jsonify({"error": err[0]}), err[1]

    if kaggle_uid is not None:
        result = engine.recommend_collaborative(kaggle_user_id=kaggle_uid, limit=limit)
        result["target_user"] = {"type": "kaggle_user", "user_id": kaggle_uid}
        return jsonify(result), 200

    assert app_ctx is not None
    result = engine.recommend_collaborative(
        user_ratings=app_ctx["ratings"],
        exclude_isbns=app_ctx["disliked_feedback"],
        limit=limit,
    )
    result["target_user"] = {"type": "app_user", "user_id": user_id}
    return jsonify(result), 200


@recommendations_bp.get("/api/recommendations/hybrid/<user_id>")
@optional_auth
def get_hybrid_recommendations(user_id: str):
    engine = current_app.extensions["rec_engine"]
    limit = _parse_limit(16)
    app_ctx, kaggle_uid, err = _resolve_target_user_context(user_id)
    if err:
        return jsonify({"error": err[0]}), err[1]

    if kaggle_uid is not None:
        result = engine.recommend_hybrid(kaggle_user_id=kaggle_uid, limit=limit)
        result["target_user"] = {"type": "kaggle_user", "user_id": kaggle_uid}
        return jsonify(result), 200

    assert app_ctx is not None
    user_profile = app_ctx.get("user", {})
    result = engine.recommend_hybrid(
        user_ratings=app_ctx["ratings"],
        favorite_authors=user_profile.get("favorite_authors", []),
        interests=user_profile.get("interests", []),
        liked_feedback_isbns=app_ctx.get("liked_feedback", []),
        disliked_feedback_isbns=app_ctx.get("disliked_feedback", set()),
        limit=limit,
    )
    result["target_user"] = {"type": "app_user", "user_id": user_id}
    return jsonify(result), 200


@recommendations_bp.get("/api/recommendations/for-you")
@optional_auth
def get_for_you_recommendations():
    """Return personalized hybrid feed for signed-in users, or cold-start discovery for guests."""
    engine = current_app.extensions["rec_engine"]
    limit = _parse_limit(16)
    method = request.args.get("method", "hybrid").lower()

    if g.current_user_id is None:
        res = engine.recommend_popular(limit=limit)
        res["cold_start"] = True
        res["user_stage"] = "guest_cold_start"
        res["cold_start_reason"] = (
            "Browsing as guest: showing Bayesian top-rated books. Sign in or complete onboarding for personalized recommendations."
        )
        return jsonify(res), 200

    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        ctx = get_user_context(session, g.current_user_id)
        if not ctx:
            return jsonify({"error": "User not found"}), 404

    u_prof = ctx["user"]
    if method == "popular":
        res = engine.recommend_popular(limit=limit, exclude_isbns=ctx["disliked_feedback"])
    elif method == "content_based":
        res = engine.recommend_content_for_user(
            user_ratings=ctx["ratings"],
            favorite_authors=u_prof["favorite_authors"],
            interests=u_prof["interests"],
            exclude_isbns=ctx["disliked_feedback"],
            limit=limit,
        )
    elif method == "collaborative":
        res = engine.recommend_collaborative(
            user_ratings=ctx["ratings"],
            exclude_isbns=ctx["disliked_feedback"],
            limit=limit,
        )
    else:
        res = engine.recommend_hybrid(
            user_ratings=ctx["ratings"],
            favorite_authors=u_prof["favorite_authors"],
            interests=u_prof["interests"],
            liked_feedback_isbns=ctx["liked_feedback"],
            disliked_feedback_isbns=ctx["disliked_feedback"],
            limit=limit,
        )

    return jsonify(res), 200


@recommendations_bp.post("/api/recommendations/feedback")
@login_required
def record_recommendation_feedback():
    data = request.get_json(silent=True) or {}
    isbn = str(data.get("isbn", "")).strip().upper()
    algorithm = str(data.get("algorithm", "hybrid")).strip().lower()[:40]
    is_helpful = data.get("is_helpful")

    if not isbn or not isinstance(is_helpful, bool):
        return jsonify({"error": "Valid 'isbn' and boolean 'is_helpful' are required."}), 400

    catalog = current_app.extensions["catalog"]
    if not catalog.get_book(isbn):
        return jsonify({"error": f"Book '{isbn}' not found."}), 404

    session_factory = current_app.extensions["db_session"]
    with session_factory() as session:
        existing = session.scalar(
            select(RecommendationFeedback).where(
                RecommendationFeedback.user_id == g.current_user_id,
                RecommendationFeedback.isbn == isbn,
                RecommendationFeedback.algorithm == algorithm,
            )
        )
        if existing:
            existing.is_helpful = is_helpful
        else:
            session.add(
                RecommendationFeedback(
                    user_id=g.current_user_id,
                    isbn=isbn,
                    algorithm=algorithm,
                    is_helpful=is_helpful,
                )
            )
        session.commit()

    return jsonify(
        {
            "isbn": isbn,
            "algorithm": algorithm,
            "is_helpful": is_helpful,
            "message": "Feedback recorded and will adapt future recommendations.",
        }
    ), 200
