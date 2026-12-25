# BookVerse — Complete Project Explanation (Interview & Architecture Guide)

This document explains how **BookVerse** works end to end in clear, practical, interview-ready language.

---

## 1. What Problem This Project Solves

A basic popularity-based book recommender shows the same top-rated list to everyone. It solves the "what is universally liked?" question, but fails in three real-world ways:
1. **No personalization:** A sci-fi fan and a historical fiction fan receive identical recommendations.
2. **Low-vote rating bias:** A book with a single `10/10` rating beats a universally praised classic with `4.8/5` across 500 readers if you sort by raw average rating.
3. **Zero discovery into the long tail:** Lesser-known or newly added books stay invisible because they lack massive vote counts.

**BookVerse** solves these problems by retaining and hardening Bayesian popularity filtering while adding **TF-IDF Content-Based Filtering**, **Item-Item + TruncatedSVD Collaborative Filtering**, an **Adaptive Hybrid Engine**, **Cold-Start Onboarding**, and **Explainable Recommendations** backed by the real Kaggle Book-Crossing dataset (`arashnic/book-recommendation-dataset`).

---

## 2. Complete End-to-End Architecture

BookVerse uses a clean three-tier architecture:

1. **Offline Data & ML Pipeline (`scripts/` + `backend/app/recommendation/`):**
   - Downloads the Kaggle dataset cleanly (`scripts/download_dataset.py`).
   - Cleans books, users, and ratings, computes Bayesian popularity metrics, indexes all **271,045** cleaned books into an SQLite + **FTS5 full-text search** catalog (`data/processed/catalog.db`), and trains sparse TF-IDF and Collaborative Filtering models (`models/`).
   - Evaluates all four recommendation strategies on a strict zero-leakage per-user train/test split (`scripts/evaluate_models.py`).
2. **Backend REST API (`backend/` — Python, Flask, SQLAlchemy):**
   - Loads the read-only SQLite catalog and compact `.npz` ML artifacts once at startup (`RecommendationEngine`).
   - Connects to a relational database (`SQLite` locally, `PostgreSQL` in production via `DATABASE_URL`) for user accounts, JWT authentication, ratings, favorites, custom reading lists, recently viewed items, and recommendation feedback.
3. **Frontend Single-Page Application (`frontend/` — React, TypeScript, Vite, Tailwind CSS, Recharts, Framer Motion):**
   - Communicates exclusively over JSON REST APIs with JWT Bearer authentication.
   - Provides 10 interactive views: Landing Page, Discover Hub, Explore Catalog, Book Detail, Recommendations Workbench, Interactive Onboarding Quiz, My Library, Book Comparison Studio, Analytics & Evaluation Dashboard, and Sign In / Register.

---

## 3. How Kaggle Data Is Downloaded and Processed

1. **Download:** `scripts/download_dataset.py` uses official Kaggle credentials (`KAGGLE_USERNAME`/`KAGGLE_KEY` or `~/.kaggle/kaggle.json`) when configured, or streams the public dataset archive directly from Kaggle's official v1 API endpoint (`https://www.kaggle.com/api/v1/datasets/download/arashnic/book-recommendation-dataset`) into `data/raw/`.
2. **Inspection & Cleaning (`backend/app/recommendation/cleaning.py`):**
   - **Repaired malformed CSV shifts:** 3 rows in `Books.csv` had unescaped quotes/semicolons that shifted `Book-Author`, `Year-Of-Publication`, `Publisher`, and `Image-URL-*` left by one column. The pipeline detects and repairs those rows programmatically.
   - **ISBN Normalization & Deduplication:** Normalizes ISBNs (uppercase, trimmed) and deduplicates `315` case-variant duplicates (`271,360` raw -> `271,045` unique cleaned books).
   - **Missing & Invalid Metadata:** Fills missing authors (`"Unknown Author"`) and publishers (`"Unknown Publisher"`), unescapes HTML entities (`&amp;` -> `&`), nullifies invalid publication years outside `1800–2026` (`4,624` records), and upgrades legacy `http://images.amazon.com/` cover URLs to HTTPS (`https://images-na.ssl-images-amazon.com/`).
   - **Explicit vs. Implicit Ratings Separation:** In Book-Crossing, `Book-Rating == 0` represents an **implicit interaction** (recorded interaction without a star rating), whereas `1–10` represents an **explicit rating**. Keeping `0` inside the star-average would falsely drag ratings down, so we track `explicit_count`, `avg_rating`, and `implicit_count` separately.
   - **Catalog Alignment:** Filters `Ratings.csv` (`1,149,780` raw rows) to ISBNs present in the cleaned book catalog (`1,031,139` verified interactions: `383,843` explicit + `647,296` implicit).

---

## 4. How Each Recommendation Algorithm Works

### A. Popularity-Based Filtering (Bayesian Weighted Rating)
Uses the IMDB-style Bayesian weighted formula:

$$\text{Weighted Rating} = \frac{v}{v + m} \cdot R + \frac{m}{v + m} \cdot C$$

- $R$: book's average explicit rating (`1–10`)
- $v$: book's explicit rating count
- $C$: global explicit mean rating across the dataset (`7.6267`)
- $m$: minimum rating threshold (`20`, derived dynamically from the 95th percentile of rated books)

When $v$ is tiny (e.g., 1 rating of 10), the score shrinks heavily toward $C$. As $v$ grows large, the score converges to the book's true $R$.

### B. Content-Based Filtering (TF-IDF + Cosine Similarity)
- Builds a clean metadata representation (`title`, weighted `author` slug + name tokens, `publisher`, and `decade`) strictly from verified Kaggle columns without inventing fake genres or blurbs.
- Fits a sparse `TfidfVectorizer` (unigrams + bigrams, `max_features=45,000`, L2-normalized float32 CSR matrix) across all **271,045** books.
- Precomputes Top-30 neighbors for active books and computes on-demand cosine similarity (`tfidf_matrix @ query_vec.T`) for any rare cold-start ISBN in ~15ms.
- For personalized user content recommendations, builds an L2-normalized weighted centroid vector over the user's liked/rated books plus favorite author & interest signals.

### C. Collaborative Filtering (Item-Item Cosine + TruncatedSVD)
- Focuses on the dense active interaction subspace (`books >= 5 explicit ratings` and `users >= 3 explicit ratings`, yielding **10,757 books** and **12,171 users**).
- Computes regularized global, item, and user baseline biases ($b_{ui} = \mu + b_u + b_i$) to adjust for harsh vs. generous raters.
- **Item-Item Cosine Similarity:** Computes cosine similarity over baseline-adjusted item vectors with co-rating shrinkage $\frac{n_{ij}}{n_{ij} + 10}$ to prevent 1-user coincidences from dominating, storing the Top-40 neighbors per item.
- **TruncatedSVD (64 Latent Factors):** Factorizes the sparse residual matrix into compact `user_factors` and `item_factors`.
- **Real-Time Live User Fold-In:** When a logged-in BookVerse user rates books on the website, the backend projects their ratings into the 64D latent space using ridge regression (`solve(V_S^T V_S + λI, V_S^T r_res)`) in under 1 millisecond—no model retraining needed.

---

## 5. How the Hybrid Recommendation Engine Works

The Hybrid Engine (`backend/app/recommendation/engine.py`) blends **Popularity**, **Content-Based**, and **Collaborative Filtering** using **adaptive weights** determined by the user's interaction depth:

| User Stage | History | Popularity | Content-Based | Collaborative |
|---|---|---:|---:|---:|
| `cold_start` | 0 ratings, no quiz | 100% | 0% | 0% |
| `onboarding_seed` | 0 ratings, quiz done | 35% | 65% | 0% |
| `early_explorer` | 1–4 ratings | 20% | 55% | 25% |
| `active_reader` | 5–14 ratings | 15% | 35% | 50% |
| `power_reader` | 15+ ratings | 10% | 25% | 65% |

- Signals from each engine are min-max normalized to `[0, 1]`, weighted, and given a small consensus bonus when multiple independent engines agree on the same book.
- Multi-edition duplicates (e.g., paperback vs. hardcover of the same title & author) are collapsed using `title_author_key`.
- Positive/negative user feedback (`POST /api/recommendations/feedback`) hides dismissed picks and reinforces helpful signals.

---

## 6. How the React Frontend Communicates with Flask

- The React SPA uses a typed client (`frontend/src/services/api.ts`) wrapping `fetch` against `VITE_API_BASE_URL` (proxied to `http://127.0.0.1:5000` in local Vite dev, and pointed to the deployed Flask API URL in production).
- On login/registration, Flask returns an HS256 JWT token signed with `SECRET_KEY`. The frontend stores the token and sends `Authorization: Bearer <token>` on authenticated requests (`POST /api/ratings`, `/api/users/me/favorites`, `/api/users/me/lists`, `/api/recommendations/feedback`, `/api/users/me/onboarding`).
- CORS is explicitly configured in Flask (`Flask-Cors`) for `/api/*` routes.

---

## 7. How the Database Stores User Information

BookVerse separates **read-heavy static catalog data** from **transactional user data**:
1. **Catalog Store (`data/processed/catalog.db`):** SQLite + FTS5 holding 271,045 cleaned books and precomputed rating counts/Bayesian scores.
2. **Application Database (SQLAlchemy ORM — `SQLite` locally, `PostgreSQL` in production):**
   - `users`: profile, `bcrypt` password hash (never returned in API responses), `favorite_authors_json`, `interests_json`, `onboarding_completed`.
   - `user_ratings`: unique `(user_id, isbn)` explicit 1–10 ratings.
   - `favorites`: unique `(user_id, isbn)` bookmarked books.
   - `reading_lists` & `reading_list_items`: custom user collections.
   - `recently_viewed`: timestamped browsing history.
   - `recommendation_feedback`: helpful / not-helpful signals per `(user_id, isbn, algorithm)`.

---

## 8. How a Recommendation Is Generated When a User Opens the Application

1. The frontend opens `/discover` or `/recommendations` and calls `GET /api/recommendations/for-you`.
2. Flask checks the optional JWT token (`@optional_auth`).
3. If signed in, Flask queries SQLAlchemy for the user's explicit ratings, onboarding authors/interests, and feedback history.
4. `RecommendationEngine.recommend_hybrid(...)` selects the adaptive weight tier, retrieves candidate scores from Popularity (SQLite indexed query), Content TF-IDF (sparse matrix dot product), and Collaborative Filtering (Item-Item neighbors + ridge-folded SVD factors), deduplicates editions, hydrates book metadata in one batched SQLite `WHERE isbn IN (...)` query, and returns ranked JSON with human-readable explanations and score breakdowns.

---

## 9. How the System Handles New Users (Cold Start)

BookVerse handles cold start at three layers so no user ever sees an error or empty page:
- **Guest / Zero-History User:** Receives deduplicated Bayesian Popularity picks with clear explanation badges explaining the weighted formula.
- **Onboarded User (Zero Ratings, Quiz Completed):** Uses selected favorite authors (SQLite indexed lookup) + reading topic TF-IDF queries (`score_for_text_query`) blended with Bayesian Popularity.
- **Cold-Start Item (Rare Book with 0 Ratings):** Content-Based TF-IDF covers all 271,045 books—even unrated editions—so every book detail page shows meaningful similar titles.

---

## 10. What Makes This Project Advanced & Resume-Ready

1. **Real 271K+ Book / 1.14M+ Rating Kaggle Pipeline:** Repairs real CSV shift bugs, distinguishes explicit vs. implicit ratings, and serves full-catalog FTS5 search in milliseconds with low memory (~34 MB ML artifacts).
2. **True Multi-Paradigm Hybrid ML:** Combines Bayesian statistics, sparse TF-IDF cosine similarity, Item-Item CF with co-rating shrinkage, and 64D TruncatedSVD with real-time ridge fold-in for live web users.
3. **Zero-Leakage Offline Evaluation:** Reports measured Precision@K, Recall@K, NDCG@K, HitRate@10, Catalog Coverage@10, and RMSE/MAE across algorithms.
4. **Explainable & Interactive UX:** Every recommendation shows *why* it appeared, its algorithm weight breakdown, live user feedback adaptation, side-by-side book comparison, and an editorial reading design.
