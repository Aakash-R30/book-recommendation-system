"""Dataset statistics and offline ML evaluation analytics routes."""
from __future__ import annotations

from flask import Blueprint, current_app, jsonify

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.get("/api/analytics/overview")
def get_analytics_overview():
    engine = current_app.extensions["rec_engine"]
    return jsonify(engine.analytics_summary), 200


@analytics_bp.get("/api/analytics/evaluation")
def get_analytics_evaluation():
    engine = current_app.extensions["rec_engine"]
    return jsonify(engine.evaluation_report), 200
