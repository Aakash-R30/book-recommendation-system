"""Health check route."""
from __future__ import annotations

from flask import Blueprint, current_app, jsonify

health_bp = Blueprint("health", __name__)


@health_bp.get("/api/health")
def health_check():
    engine = current_app.extensions["rec_engine"]
    catalog = current_app.extensions["catalog"]
    book_count = catalog.count_books()
    return jsonify(
        {
            "status": "healthy" if engine.is_ready() else "degraded",
            "catalog_ready": catalog.is_ready(),
            "ml_models_ready": engine.is_ready(),
            "catalog_books": book_count,
            "cf_active_books": len(engine.cf_model.item_isbns) if engine.cf_model else 0,
            "cf_active_users": len(engine.cf_model.user_ids) if engine.cf_model else 0,
        }
    ), 200
