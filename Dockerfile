FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=5000 \
    PYTHONPATH=/app/backend

WORKDIR /app

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --upgrade pip && pip install -r backend/requirements.txt

COPY backend ./backend
COPY scripts ./scripts
COPY models/evaluation_report.json ./models/evaluation_report.json

# Download the Kaggle Book-Crossing dataset cleanly and build catalog + ML artifacts
RUN PRECOMPUTE_MIN_RATINGS=18 python scripts/download_dataset.py && \
    PRECOMPUTE_MIN_RATINGS=18 python scripts/prepare_and_train.py && \
    rm -rf data/raw/*

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.getenv(\"PORT\", \"5000\")}/api/health')"

CMD ["sh", "-c", "gunicorn --chdir /app/backend --bind 0.0.0.0:${PORT:-5000} --workers 1 --threads 4 --timeout 120 wsgi:app"]
