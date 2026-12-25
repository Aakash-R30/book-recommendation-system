# BookVerse — Intelligent Book Discovery & Hybrid Recommendation Platform

[![Python](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.1-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Scikit-Learn](https://img.shields.io/badge/Scikit--Learn-1.9-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![Tests](https://img.shields.io/badge/Tests-Pytest%20%26%20Vitest-22c55e)](#11-testing)
[![Live Frontend](https://img.shields.io/badge/Frontend-Vercel-000000?logo=vercel)](https://bookverse-discovery.vercel.app)

---

## Live Links & Repository

- **GitHub Repository:** https://github.com/Aakash-R30/book-recommendation-system
- **Live Frontend (Vercel):** https://bookverse-discovery.vercel.app
- **Backend API Blueprint:** Ready for one-click Docker deployment via [`render.yaml`](render.yaml) (connect `Aakash-R30/book-recommendation-system` on Render and set `VITE_API_BASE_URL` on Vercel).

---

## 1. Project Overview & Problem Statement

**BookVerse** is a full-stack book discovery and personalized recommendation platform built on the real Kaggle **Book Recommendation Dataset** (`arashnic/book-recommendation-dataset`).

Traditional popularity-based recommenders treat every reader identically, struggle with low-vote rating outliers (`10/10` from a single review outranking proven classics), and trap users inside a narrow blockbuster filter bubble. BookVerse retains and hardens **Bayesian Popularity-Based Filtering** while evolving it into an **explainable multi-engine ML platform** combining:

- **Bayesian Popularity Filtering** with dynamic minimum rating thresholds ($m$) and global prior ($C$).
- **Full-Catalog Content-Based Filtering** via sparse **TF-IDF + Cosine Similarity** across all **271,045** cleaned books.
- **Collaborative Filtering** combining **Item-Item Cosine Similarity (with co-rating shrinkage)** and **64-Dimensional TruncatedSVD Matrix Factorization** with real-time user ridge fold-in.
- **Adaptive Hybrid Recommendation Engine** that dynamically shifts algorithm weights as a reader's interaction history grows (`cold_start` → `onboarding_seed` → `early_explorer` → `active_reader` → `power_reader`).

---

## 2. Key Features

- **Editorial Reading Experience:** Warm paper-inspired UI pairing *Newsreader* display typography with *Plus Jakarta Sans*, smooth Framer Motion transitions (respecting `prefers-reduced-motion`), and responsive desktop/tablet/mobile layouts.
- **Full-Catalog FTS5 Smart Search:** Instant search and faceted filtering across **271,045** books by title, author, publisher, publication year, minimum average rating, explicit vote count, and 7 sort modes.
- **Explainable Recommendations:** Every recommended title includes a transparent human-readable explanation (*"Readers who enjoyed X also rated this highly"* / *"Same author • Shared title keywords"*) and a component score breakdown (`Pop %` / `Content %` / `CF %`).
- **Interactive Taste Onboarding:** 3-step cold-start calibration quiz (reading interests, favorite authors, and quick seed ratings).
- **Personal Reading Library:** JWT-authenticated workspace for 1–10 book ratings, favorites, custom reading lists, recently viewed history, and recommendation helpfulness feedback.
- **Side-by-Side Book Comparison Studio:** Compare up to 4 books across Bayesian weighted rating, raw average rating, interaction counts, and Recharts visualizations.
- **Dataset & ML Evaluation Dashboard:** Live Recharts analytics built strictly from verified Kaggle counts and zero-leakage offline evaluation benchmarks.
- **Resilient Cover Rendering:** Automatically upgrades legacy HTTP Amazon cover URLs to HTTPS, falls back to OpenLibrary Covers API, and renders deterministic typographic hardcover art when external images are unavailable (`1×1` placeholder or network failure).

---

## 3. Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Framer Motion, Lucide React, Recharts, Vitest, Testing Library |
| **Backend** | Python 3.11, Flask 3.1, Flask-Cors, Gunicorn, SQLAlchemy 2.1, PyJWT, bcrypt, Pytest |
| **ML & Data** | Pandas, NumPy, Scikit-learn (`TfidfVectorizer`, `TruncatedSVD`), SciPy sparse CSR/CSC matrices |
| **Database & Storage** | SQLite + FTS5 (indexed 271K-book catalog), SQLite (local user DB) / PostgreSQL (`psycopg` in production) |
| **Deployment** | Docker, Docker Compose, Render Blueprint (`render.yaml`), Vercel (`frontend/vercel.json`) |

---

## 4. Kaggle Dataset Source & Actual Verified Statistics

Dataset: [`arashnic/book-recommendation-dataset`](https://www.kaggle.com/datasets/arashnic/book-recommendation-dataset)

All statistics below were measured directly during preprocessing (`scripts/prepare_and_train.py` → `models/analytics_summary.json`):

| Metric | Raw Kaggle CSV | Cleaned & Catalog-Aligned |
|---|---:|---:|
| **Books (`Books.csv`)** | 271,360 | **271,045** unique ISBNs |
| **Repaired CSV Shift Rows** | 3 | Fixed unescaped `";Author"` column shifts |
| **Duplicate Case-Variant ISBNs Removed** | — | 315 |
| **Invalid Publication Years Nullified** | — | 4,624 (outside `1800–2026`) |
| **Unique Authors / Publishers** | — | **101,625** authors · **16,805** publishers |
| **Users (`Users.csv`)** | 278,858 | **278,858** (`167,108` valid ages `5–105`) |
| **Ratings (`Ratings.csv`)** | 1,149,780 | **1,031,139** matched to catalog ISBNs |
| **Explicit Ratings (`Book-Rating` 1–10)** | 433,671 | **383,843** (global mean $C = \mathbf{7.6267}$) |
| **Implicit Interactions (`Book-Rating == 0`)** | 716,109 | **647,296** (tracked separately from star average) |
| **Active CF Subspace (`book >= 5`, `user >= 3`)** | — | **12,171** users × **10,757** books |

> **Critical Data Engineering Detail:** In Book-Crossing, `Book-Rating = 0` denotes an implicit interaction rather than a 0-star negative review. BookVerse tracks implicit reads separately so they never depress average star ratings $R$ or distort collaborative filtering residuals.

---

## 5. System Architecture

```mermaid
flowchart LR
    UI["React 18 + TypeScript + Tailwind SPA"] -->|REST + Bearer JWT| API["Flask 3.1 REST API"]
    API --> ENG["RecommendationEngine"]
    ENG --> POP["Bayesian Popularity Scorer"]
    ENG --> CNT["TF-IDF Content Model (271K Books)"]
    ENG --> CF["Item-Item Cosine + 64D TruncatedSVD"]
    ENG --> CAT[("SQLite + FTS5 Catalog (catalog.db)")]
    API --> APPDB[("SQLite Dev / PostgreSQL Prod (Users, Ratings, Lists, Feedback)")]
```

---

## 6. Recommendation Algorithms & Offline Evaluation

### Algorithms Implemented

1. **Bayesian Popularity Filtering:**
   $$\text{Weighted Rating} = \frac{v}{v + m} \cdot R + \frac{m}{v + m} \cdot C$$
   With dataset-derived $C = 7.6267$ and $m = 20$ (95th percentile explicit-vote floor).
2. **Content-Based Filtering:** `TfidfVectorizer` (unigrams + bigrams, `max_features=45,000`, `sublinear_tf=True`, L2-normalized CSR matrix) over cleaned title, weighted author slug/tokens, publisher, and decade bucket. Supports both instant precomputed neighbors and dynamic full-catalog queries across all 271,045 books.
3. **Collaborative Filtering:** Regularized user/item baseline bias decomposition ($b_{ui} = \mu + b_u + b_i$), Item-Item Cosine similarity with co-rating shrinkage $\frac{n_{ij}}{n_{ij}+10}$, and 64-component `TruncatedSVD` with sub-millisecond ridge fold-in for live web users.
4. **Adaptive Hybrid Engine:** Dynamically interpolates signals by user stage, collapses duplicate ISBN editions via `title_author_key`, and adapts to user feedback.

### Zero-Leakage Offline Evaluation Results (`scripts/evaluate_models.py`)

Evaluated on a leak-free **75% train / 25% test per-user split** across **617** qualified users (`376,151` train / `7,692` test explicit ratings, full `10,487`-book candidate pool, relevance threshold `Book-Rating >= 7`):

| Algorithm | P@5 | P@10 | Recall@10 | NDCG@10 | HitRate@10 | Catalog Coverage@10 |
|---|---:|---:|---:|---:|---:|---:|
| **Popularity (Bayesian)** | 0.0075 | 0.0052 | 0.0175 | 0.0110 | 4.54% | 0.15% (16 books) |
| **Content-Based (TF-IDF)** | 0.0263 | 0.0224 | 0.0637 | 0.0490 | 17.83% | 30.27% (3,174 books) |
| **Collaborative (Item + SVD)** | 0.0049 | 0.0062 | 0.0144 | 0.0094 | 5.02% | 13.22% (1,386 books) |
| **Hybrid Engine** | 0.0100 | 0.0096 | 0.0243 | 0.0183 | 7.78% | 15.28% (1,602 books) |

**Explicit Rating Prediction Error (2,968 Held-Out Ratings, 1–10 Scale):**

| Predictor | RMSE | MAE |
|---|---:|---:|
| Global Mean Baseline | 1.7488 | 1.4432 |
| Popularity Weighted Baseline | 1.6706 | 1.3512 |
| **Collaborative Filtering (Item + SVD)** | **1.4595** | **1.1186** |
| Hybrid Engine (CF + Popularity Anchor) | 1.4625 | 1.1371 |

See [docs/ML_EVALUATION_REPORT.md](docs/ML_EVALUATION_REPORT.md) and [docs/PROJECT_EXPLANATION.md](docs/PROJECT_EXPLANATION.md) for deeper analysis.

---

## 7. Database Design

- **Catalog Read Store (`data/processed/catalog.db`):** Read-only SQLite database storing the `books` table (with B-tree indexes on `title_norm`, `author_norm`, `year`, `weighted_rating`, `popularity_score`, `explicit_count`) and `books_fts` (`FTS5` virtual table).
- **Relational User Database (`DATABASE_URL` — SQLite locally, PostgreSQL in production):**
  - `users` (`id`, `name`, `email`, `password_hash`, `favorite_authors_json`, `interests_json`, `onboarding_completed`)
  - `user_ratings` (`user_id`, `isbn`, `rating`)
  - `favorites` (`user_id`, `isbn`)
  - `reading_lists` & `reading_list_items`
  - `recently_viewed` (`user_id`, `isbn`, `viewed_at`)
  - `recommendation_feedback` (`user_id`, `isbn`, `algorithm`, `is_helpful`)

---

## 8. API Documentation

| Endpoint | Method | Auth | Description |
|---|---|---|---|
| `/api/health` | `GET` | No | Health check & catalog/ML readiness |
| `/api/books` & `/api/search` | `GET` | No | FTS5 search, multi-facet filtering & pagination |
| `/api/books/<isbn>` | `GET` | Optional | Book metadata, stats & user state |
| `/api/books/compare?isbns=...` | `GET` | No | Side-by-side comparison for 2–6 books |
| `/api/books/facets` | `GET` | No | Top authors, publishers & year bounds |
| `/api/onboarding/seeds` | `GET` | No | Curated onboarding books, authors & topics |
| `/api/recommendations/popular` | `GET` | No | Bayesian popularity ranked books |
| `/api/recommendations/content-based/<isbn>` | `GET` | No | TF-IDF similar books for a given ISBN |
| `/api/recommendations/similar/<isbn>` | `GET` | No | Blended TF-IDF + Item-Item CF similar books |
| `/api/recommendations/collaborative/<user_id>` | `GET` | Optional | CF picks for `"me"` or a Kaggle `User-ID` |
| `/api/recommendations/hybrid/<user_id>` | `GET` | Optional | Adaptive Hybrid picks for `"me"` or Kaggle `User-ID` |
| `/api/recommendations/for-you` | `GET` | Optional | Personalized feed (`hybrid`, `collaborative`, `content_based`, `popular`) |
| `/api/recommendations/feedback` | `POST` | JWT | Record helpful / not-helpful feedback |
| `/api/auth/register` & `/api/auth/login` | `POST` | No | User registration & JWT login |
| `/api/users/me`, `/preferences`, `/onboarding` | `GET/PUT/POST` | JWT | Profile & onboarding persistence |
| `/api/ratings`, `/favorites`, `/lists`, `/recently-viewed` | CRUD | JWT | Manage ratings, favorites, reading lists & history |
| `/api/analytics/overview` & `/evaluation` | `GET` | No | Verified dataset statistics & ML evaluation JSON |

---

## 9. Installation, Kaggle Setup & Local Execution

### Prerequisites
- Python 3.11+
- Node.js 20+ (`npm`)

### 1. Clone & Configure Environment
```bash
git clone https://github.com/Aakash-R30/book-recommendation-system.git
cd book-recommendation-system
cp .env.example .env
```

### 2. Kaggle Authentication (Optional for Public Dataset)
`scripts/download_dataset.py` checks standard Kaggle credentials first (`KAGGLE_USERNAME`/`KAGGLE_KEY` env vars or `~/.kaggle/kaggle.json`) using the official `kaggle` SDK, and automatically falls back to Kaggle's official public dataset archive endpoint for `arashnic/book-recommendation-dataset` if no local key is set.

To configure private/authenticated Kaggle CLI access:
1. Create an API token in your Kaggle Account Settings (`kaggle.json`).
2. Place it at `~/.kaggle/kaggle.json` (or `%USERPROFILE%\.kaggle\kaggle.json` on Windows) or export `KAGGLE_USERNAME` and `KAGGLE_KEY` in your shell—never commit credentials to Git.

### 3. Download Dataset, Train Models & Evaluate
```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate

pip install -r backend/requirements.txt
python scripts/download_dataset.py
python scripts/prepare_and_train.py
python scripts/evaluate_models.py
```

### 4. Run Backend & Frontend Locally
**Backend (Flask):**
```powershell
$env:PYTHONPATH = "backend"
python -m flask --app app.main:create_app run --host 127.0.0.1 --port 5000
```
**Frontend (React + Vite):**
```powershell
cd frontend
npm install
npm run dev
```
Open `http://127.0.0.1:5173`.

---

## 10. Deployment

- **Docker Compose (Full Stack + PostgreSQL):**
  ```bash
  docker compose up --build
  ```
- **Render (Backend Docker Blueprint via `render.yaml`):**
  The root `Dockerfile` downloads the Kaggle dataset and builds `catalog.db` + `.npz` ML artifacts reproducibly at image build time (`PRECOMPUTE_MIN_RATINGS=18`), serving via single-worker multi-threaded Gunicorn (`--workers 1 --threads 4`).
- **Vercel (Frontend SPA via `frontend/vercel.json`):**
  Deploy `frontend/` with `VITE_API_BASE_URL` pointing to the deployed Flask API URL.

> **Hosting Note:** Free cloud tiers (such as Render Free) sleep after 15 minutes of inactivity and take ~30–50 seconds on cold start. Continuous 24/7 always-on availability without sleep requires a paid starter instance.

---

## 11. Testing

```bash
# Backend unit & API integration tests (pytest)
pytest -v tests

# Frontend component tests & TypeScript production build
cd frontend
npm test
npm run build
```

---

## 12. Project Structure

```text
book-recommendation-system/
├── backend/
│   ├── app/
│   │   ├── config.py
│   │   ├── main.py
│   │   ├── database/        # SQLAlchemy user models + SQLite FTS5 catalog
│   │   ├── recommendation/  # Cleaning, TF-IDF content, Item-Item + SVD CF, Hybrid engine
│   │   ├── routes/          # Modular Flask Blueprints
│   │   ├── services/        # User context & library hydration
│   │   └── utils/           # bcrypt & PyJWT helpers
│   ├── requirements.txt
│   └── wsgi.py
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   ├── context/
│   │   ├── pages/
│   │   ├── services/
│   │   ├── test/
│   │   └── types/
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── vercel.json
│   └── package.json
├── scripts/
│   ├── download_dataset.py
│   ├── inspect_dataset.py
│   ├── prepare_and_train.py
│   └── evaluate_models.py
├── tests/
│   ├── test_api.py
│   └── test_cleaning_and_ml.py
├── docs/
│   ├── ML_EVALUATION_REPORT.md
│   └── PROJECT_EXPLANATION.md
├── models/                  # Trained .npz/.joblib artifacts (ignored in Git) + JSON summaries
├── data/                    # Raw CSVs & processed SQLite (ignored in Git)
├── Dockerfile
├── docker-compose.yml
├── render.yaml
├── .env.example
└── README.md
```

---

## 13. Author

- **Aakash Rai** — GitHub: [@Aakash-R30](https://github.com/Aakash-R30)
