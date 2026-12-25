"""Gunicorn WSGI entrypoint for production deployments."""
from app.main import create_app

app = create_app()
