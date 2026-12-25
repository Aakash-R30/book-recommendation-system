"""BookVerse Flask application factory and production entrypoint."""
from __future__ import annotations

import logging
from pathlib import Path

from flask import Flask, jsonify
from flask_cors import CORS

from app.config import settings
from app.database.catalog import CatalogStore
from app.database.models import create_db_session_factory
from app.recommendation.engine import RecommendationEngine
from app.routes.analytics import analytics_bp
from app.routes.auth import auth_bp
from app.routes.books import books_bp
from app.routes.health import health_bp
from app.routes.library import library_bp
from app.routes.recommendations import recommendations_bp


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the BookVerse Flask REST API application."""
    app = Flask(__name__)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    cfg = test_config or {}
    database_url = cfg.get("DATABASE_URL", settings.DATABASE_URL)
    catalog_db_path = Path(cfg.get("CATALOG_DB_PATH", settings.CATALOG_DB_PATH))
    models_dir = Path(cfg.get("MODELS_DIR", settings.MODELS_DIR))
    cors_origins = cfg.get("CORS_ORIGINS", settings.CORS_ORIGINS)

    app.config["SECRET_KEY"] = cfg.get("SECRET_KEY", settings.SECRET_KEY)
    app.config["TESTING"] = bool(cfg.get("TESTING", False))

    CORS(
        app,
        resources={r"/api/*": {"origins": cors_origins}},
        supports_credentials=False,
        allow_headers=["Content-Type", "Authorization"],
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    )

    db_session_factory = create_db_session_factory(database_url)
    catalog = CatalogStore(catalog_db_path)
    rec_engine = RecommendationEngine(catalog=catalog, models_dir=models_dir)

    app.extensions["db_session"] = db_session_factory
    app.extensions["catalog"] = catalog
    app.extensions["rec_engine"] = rec_engine

    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(books_bp)
    app.register_blueprint(recommendations_bp)
    app.register_blueprint(library_bp)
    app.register_blueprint(analytics_bp)

    @app.get("/")
    def root_info():
        return jsonify(
            {
                "service": "BookVerse Recommendation API",
                "status": "ok",
                "health": "/api/health",
            }
        ), 200

    @app.errorhandler(404)
    def handle_not_found(_err):
        return jsonify({"error": "Requested resource was not found."}), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(_err):
        return jsonify({"error": "HTTP method not allowed for this endpoint."}), 405

    @app.errorhandler(500)
    def handle_internal_error(err):
        app.logger.exception("Unhandled server error: %s", err)
        return jsonify({"error": "Internal server error."}), 500

    return app


if __name__ == "__main__":
    application = create_app()
    application.run(host="0.0.0.0", port=5000, debug=settings.DEBUG)
