"""Unified BookVerse Recommendation Engine: Popularity, Content-Based, Collaborative, Hybrid & Cold-Start."""
from __future__ import annotations

import json
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Any

from app.database.catalog import CatalogStore
from app.recommendation.cf_model import CollaborativeModel
from app.recommendation.content_model import ContentBasedModel, explain_content_match


class RecommendationEngine:
    """Thread-safe recommendation orchestrator backed by SQLite catalog and trained ML artifacts."""

    def __init__(self, catalog: CatalogStore, models_dir: Path) -> None:
        self.catalog = catalog
        self.models_dir = Path(models_dir)
        self._cache_lock = threading.Lock()
        self._cache: OrderedDict[tuple[Any, ...], Any] = OrderedDict()
        self._max_cache_items = 256

        self.popularity_meta: dict[str, Any] = self._load_json(
            "popularity_meta.json",
            {
                "global_mean_C": 7.6,
                "min_rating_threshold_m": 20.0,
                "total_explicit_ratings": 0,
                "total_implicit_interactions": 0,
                "books_with_explicit_ratings": 0,
            },
        )
        self.onboarding_seeds: list[dict[str, Any]] = self._load_json("onboarding_seeds.json", [])
        self.analytics_summary: dict[str, Any] = self._load_json("analytics_summary.json", {})
        self.evaluation_report: dict[str, Any] = self._load_json("evaluation_report.json", {})

        self.content_model: ContentBasedModel | None = None
        self.cf_model: CollaborativeModel | None = None
        self._load_ml_models()

    def _load_json(self, filename: str, default: Any) -> Any:
        path = self.models_dir / filename
        if not path.exists():
            return default
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return default

    def _load_ml_models(self) -> None:
        if (self.models_dir / "content_tfidf.npz").exists():
            self.content_model = ContentBasedModel.load(self.models_dir)
        if (self.models_dir / "cf_artifacts.npz").exists():
            self.cf_model = CollaborativeModel.load(self.models_dir)

    def is_ready(self) -> bool:
        return (
            self.catalog.is_ready()
            and self.content_model is not None
            and self.cf_model is not None
        )

    def _cache_get(self, key: tuple[Any, ...]) -> Any | None:
        with self._cache_lock:
            if key in self._cache:
                self._cache.move_to_end(key)
                return self._cache[key]
        return None

    def _cache_set(self, key: tuple[Any, ...], value: Any) -> None:
        with self._cache_lock:
            self._cache[key] = value
            self._cache.move_to_end(key)
            while len(self._cache) > self._max_cache_items:
                self._cache.popitem(last=False)

    def _format_popularity_explanation(self, book: dict[str, Any]) -> str:
        c_val = self.popularity_meta.get("global_mean_C", 7.6)
        m_val = int(self.popularity_meta.get("min_rating_threshold_m", 20))
        return (
            f"Bayesian score {book['weighted_rating']:.2f}/10 across "
            f"{book['explicit_count']:,} explicit ratings (avg {book['avg_rating']:.2f}, "
            f"C={c_val:.2f}, m={m_val})"
        )

    def recommend_popular(
        self,
        limit: int = 20,
        offset: int = 0,
        min_ratings: int | None = None,
        exclude_isbns: set[str] | None = None,
    ) -> dict[str, Any]:
        m_default = int(self.popularity_meta.get("min_rating_threshold_m", 20))
        eff_min = max(1, int(min_ratings)) if min_ratings is not None else m_default
        exclude = {x.strip().upper() for x in (exclude_isbns or set())}

        cache_key = ("popular", limit, offset, eff_min, frozenset(exclude))
        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        books = self.catalog.get_popular_books(
            limit=limit,
            offset=offset,
            min_ratings=eff_min,
            deduplicate_editions=True,
            exclude_isbns=exclude,
        )
        # Fallback if a very high min_ratings filter yields few books
        if len(books) < limit and eff_min > 5:
            books = self.catalog.get_popular_books(
                limit=limit,
                offset=offset,
                min_ratings=5,
                deduplicate_editions=True,
                exclude_isbns=exclude,
            )

        items = []
        for rank, b in enumerate(books, start=offset + 1):
            items.append(
                {
                    **b,
                    "rank": rank,
                    "method": "popularity",
                    "recommendation_score": b["weighted_rating"],
                    "explanation": self._format_popularity_explanation(b),
                    "score_breakdown": {
                        "popularity": 1.0,
                        "content": 0.0,
                        "collaborative": 0.0,
                    },
                }
            )

        payload = {
            "method": "popularity",
            "formula": "WR = (v / (v + m)) * R + (m / (v + m)) * C",
            "global_mean_C": self.popularity_meta.get("global_mean_C", 7.6),
            "min_threshold_m": eff_min,
            "cold_start": False,
            "items": items,
        }
        self._cache_set(cache_key, payload)
        return payload

    def recommend_content_for_book(self, isbn: str, limit: int = 12) -> dict[str, Any]:
        isbn_u = isbn.strip().upper()
        cache_key = ("content_book", isbn_u, limit)
        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        source_book = self.catalog.get_book(isbn_u)
        if source_book is None or self.content_model is None:
            return {"source_book": source_book, "method": "content_based", "items": []}

        raw_sims = self.content_model.similar_to_isbn(isbn_u, top_n=max(limit * 4, 45))
        cand_isbns = [cand for cand, _ in raw_sims]
        book_map = self.catalog.get_books_batch(cand_isbns)

        seen_editions = {source_book["title_author_key"]}
        items = []
        for cand_isbn, sim in raw_sims:
            b = book_map.get(cand_isbn)
            if not b:
                continue
            if b["title_author_key"] in seen_editions:
                continue
            seen_editions.add(b["title_author_key"])
            items.append(
                {
                    **b,
                    "method": "content_based",
                    "recommendation_score": round(float(sim), 4),
                    "similarity": round(float(sim), 4),
                    "explanation": explain_content_match(source_book, b, sim),
                    "anchor_book": {
                        "isbn": source_book["isbn"],
                        "title": source_book["title"],
                        "author": source_book["author"],
                    },
                    "score_breakdown": {
                        "popularity": 0.0,
                        "content": round(float(sim), 3),
                        "collaborative": 0.0,
                    },
                }
            )
            if len(items) >= limit:
                break

        payload = {
            "method": "content_based",
            "source_book": source_book,
            "items": items,
        }
        self._cache_set(cache_key, payload)
        return payload

    def recommend_similar(self, isbn: str, limit: int = 12) -> dict[str, Any]:
        """Similar book finder combining TF-IDF metadata similarity and Item-Item CF neighbors."""
        isbn_u = isbn.strip().upper()
        cache_key = ("similar", isbn_u, limit)
        cached = self._cache_get(cache_key)
        if cached is not None:
            return cached

        source_book = self.catalog.get_book(isbn_u)
        if source_book is None or self.content_model is None:
            return {"source_book": source_book, "method": "similar", "items": []}

        content_pairs = self.content_model.similar_to_isbn(isbn_u, top_n=max(limit * 4, 48))
        content_scores = {c_isbn: float(sim) for c_isbn, sim in content_pairs}

        cf_scores: dict[str, float] = {}
        if self.cf_model is not None and isbn_u in self.cf_model.isbn_to_idx:
            src_idx = self.cf_model.isbn_to_idx[isbn_u]
            nbr_idxs = self.cf_model.item_nbr_indices[src_idx]
            nbr_sims = self.cf_model.item_nbr_sims[src_idx]
            for n_idx, sim in zip(nbr_idxs, nbr_sims):
                if n_idx >= 0 and sim > 0:
                    cf_scores[self.cf_model.item_isbns[int(n_idx)]] = float(sim)

        all_cands = list(dict.fromkeys([*content_scores.keys(), *cf_scores.keys()]))
        book_map = self.catalog.get_books_batch(all_cands)

        seen_editions = {source_book["title_author_key"]}
        ranked: list[tuple[str, float, float, float]] = []
        for cand_isbn in all_cands:
            c_sim = content_scores.get(cand_isbn, 0.0)
            cf_sim = cf_scores.get(cand_isbn, 0.0)
            combined = 0.60 * c_sim + 0.40 * cf_sim if cf_scores else c_sim
            ranked.append((cand_isbn, combined, c_sim, cf_sim))

        ranked.sort(key=lambda x: x[1], reverse=True)
        items = []
        for cand_isbn, combined, c_sim, cf_sim in ranked:
            b = book_map.get(cand_isbn)
            if not b or b["title_author_key"] in seen_editions:
                continue
            seen_editions.add(b["title_author_key"])

            reasons = []
            if c_sim > 0.15:
                reasons.append(explain_content_match(source_book, b, c_sim))
            if cf_sim > 0.05:
                reasons.append(f"Co-rated similarly by readers (CF sim {cf_sim:.2f})")
            if not reasons:
                reasons.append(explain_content_match(source_book, b, c_sim))

            items.append(
                {
                    **b,
                    "method": "similar",
                    "recommendation_score": round(combined, 4),
                    "explanation": " • ".join(reasons),
                    "score_breakdown": {
                        "popularity": 0.0,
                        "content": round(c_sim, 3),
                        "collaborative": round(cf_sim, 3),
                    },
                }
            )
            if len(items) >= limit:
                break

        payload = {
            "method": "similar",
            "source_book": source_book,
            "cf_neighbors_available": bool(cf_scores),
            "items": items,
        }
        self._cache_set(cache_key, payload)
        return payload

    def recommend_content_for_user(
        self,
        user_ratings: dict[str, int] | None = None,
        favorite_authors: list[str] | None = None,
        interests: list[str] | None = None,
        exclude_isbns: set[str] | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        """Personalized content-based recommendations from rated books, favorite authors, and interests."""
        ratings_map = {k.strip().upper(): float(v) for k, v in (user_ratings or {}).items() if v > 0}
        exclude = {x.strip().upper() for x in (exclude_isbns or set())} | set(ratings_map.keys())
        fav_authors = [a.strip() for a in (favorite_authors or []) if a and a.strip()]
        interest_tags = [t.strip() for t in (interests or []) if t and t.strip()]

        if self.content_model is None:
            return self.recommend_popular(limit=limit, exclude_isbns=exclude)

        rated_books = self.catalog.get_books_batch(list(ratings_map.keys()))
        seen_editions = {b["title_author_key"] for b in rated_books.values()}

        # Build profile weights emphasizing positively rated books (>= 6)
        seed_weights: dict[str, float] = {}
        for isbn, r in ratings_map.items():
            if r >= 6:
                seed_weights[isbn] = (r - 4.0) / 6.0
        if not seed_weights and ratings_map:
            seed_weights = {isbn: 0.5 for isbn in ratings_map}

        candidate_scores: dict[str, tuple[float, str, str | None]] = {}

        if seed_weights:
            profile_hits = self.content_model.score_for_profile(
                seed_weights, exclude_isbns=exclude, top_n=max(limit * 4, 80)
            )
            for cand_isbn, sim, anchor_isbn in profile_hits:
                candidate_scores[cand_isbn] = (sim, "profile", anchor_isbn)

        if fav_authors:
            author_books = self.catalog.get_top_by_authors(
                fav_authors, exclude_isbns=exclude, limit=max(limit * 2, 30)
            )
            for idx, b in enumerate(author_books):
                bonus = max(0.35, 0.88 - idx * 0.02)
                prev = candidate_scores.get(b["isbn"])
                if prev is None or bonus > prev[0]:
                    candidate_scores[b["isbn"]] = (bonus, "favorite_author", None)

        if interest_tags:
            query = " ".join(interest_tags)
            tag_hits = self.content_model.score_for_text_query(query, top_n=max(limit * 2, 40))
            for cand_isbn, sim in tag_hits:
                if cand_isbn in exclude:
                    continue
                boosted = min(1.0, sim * 1.45)
                prev = candidate_scores.get(cand_isbn)
                if prev is None or boosted > prev[0]:
                    candidate_scores[cand_isbn] = (boosted, "interest_query", None)

        if not candidate_scores:
            pop = self.recommend_popular(limit=limit, exclude_isbns=exclude)
            pop["cold_start"] = True
            pop["cold_start_reason"] = (
                "No ratings or author preferences recorded yet; displaying Bayesian popular books."
            )
            return pop

        ranked = sorted(candidate_scores.items(), key=lambda x: x[1][0], reverse=True)
        cand_isbns = [c[0] for c in ranked[: limit * 4]]
        book_map = self.catalog.get_books_batch(cand_isbns)

        items = []
        for cand_isbn, (score, source_kind, anchor_isbn) in ranked:
            b = book_map.get(cand_isbn)
            if not b or b["title_author_key"] in seen_editions:
                continue
            seen_editions.add(b["title_author_key"])

            anchor_book = rated_books.get(anchor_isbn) if anchor_isbn else None
            if source_kind == "profile" and anchor_book:
                explanation = (
                    f"Similar to '{anchor_book['title']}' (you rated {int(ratings_map.get(anchor_isbn, 0))}/10) — "
                    + explain_content_match(anchor_book, b, score)
                )
            elif source_kind == "favorite_author":
                explanation = f"By one of your favorite authors ({b['author']}) • Bayesian score {b['weighted_rating']:.2f}"
            else:
                explanation = f"Matches your selected reading interests ({', '.join(interest_tags[:3])})"

            items.append(
                {
                    **b,
                    "method": "content_based",
                    "recommendation_score": round(float(score), 4),
                    "explanation": explanation,
                    "anchor_book": (
                        {
                            "isbn": anchor_book["isbn"],
                            "title": anchor_book["title"],
                            "author": anchor_book["author"],
                        }
                        if anchor_book
                        else None
                    ),
                    "score_breakdown": {
                        "popularity": 0.0,
                        "content": round(float(score), 3),
                        "collaborative": 0.0,
                    },
                }
            )
            if len(items) >= limit:
                break

        return {
            "method": "content_based",
            "cold_start": False,
            "items": items,
        }

    def recommend_collaborative(
        self,
        user_ratings: dict[str, int] | None = None,
        kaggle_user_id: int | None = None,
        exclude_isbns: set[str] | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        """Item-Item + TruncatedSVD collaborative filtering with graceful cold-start fallback."""
        ratings_map = {k.strip().upper(): float(v) for k, v in (user_ratings or {}).items() if v > 0}
        exclude = {x.strip().upper() for x in (exclude_isbns or set())} | set(ratings_map.keys())

        if self.cf_model is None:
            pop = self.recommend_popular(limit=limit, exclude_isbns=exclude)
            pop["cold_start"] = True
            pop["cold_start_reason"] = "Collaborative model artifacts not loaded; serving popularity baseline."
            return pop

        effective_ratings = ratings_map
        if kaggle_user_id is not None and int(kaggle_user_id) in self.cf_model.user_to_idx and not effective_ratings:
            effective_ratings = self.cf_model.get_kaggle_user_ratings(int(kaggle_user_id))
            exclude |= set(effective_ratings.keys())

        in_cf_count = sum(1 for isbn in effective_ratings if isbn in self.cf_model.isbn_to_idx)
        if in_cf_count == 0 and (
            kaggle_user_id is None or int(kaggle_user_id) not in self.cf_model.user_to_idx
        ):
            pop = self.recommend_popular(limit=limit, exclude_isbns=exclude)
            pop["method"] = "collaborative"
            pop["cold_start"] = True
            pop["cold_start_reason"] = (
                "Insufficient collaborative overlap yet (rate at least 1–2 books from the active catalog to unlock Item-Item & SVD filtering). Showing Bayesian popular picks meanwhile."
            )
            return pop

        raw_cf = self.cf_model.recommend(
            user_ratings=effective_ratings,
            kaggle_user_id=kaggle_user_id,
            exclude_isbns=exclude,
            top_n=max(limit * 4, 80),
        )
        if not raw_cf:
            pop = self.recommend_popular(limit=limit, exclude_isbns=exclude)
            pop["method"] = "collaborative"
            pop["cold_start"] = True
            pop["cold_start_reason"] = "Cold-start fallback to popular books."
            return pop

        cand_isbns = [r["isbn"] for r in raw_cf]
        anchor_isbns = [r["anchor_isbn"] for r in raw_cf if r.get("anchor_isbn")]
        rated_isbns = list(effective_ratings.keys())
        book_map = self.catalog.get_books_batch(cand_isbns + anchor_isbns + rated_isbns)

        seen_editions = {
            book_map[i]["title_author_key"] for i in rated_isbns if i in book_map
        }

        max_cf = max(float(r["cf_score"]) for r in raw_cf) or 10.0
        min_cf = min(float(r["cf_score"]) for r in raw_cf)
        denom = max(max_cf - min_cf, 1e-5)

        items = []
        for rec in raw_cf:
            b = book_map.get(rec["isbn"])
            if not b or b["title_author_key"] in seen_editions:
                continue
            seen_editions.add(b["title_author_key"])

            anchor_isbn = rec.get("anchor_isbn")
            anchor_book = book_map.get(anchor_isbn) if anchor_isbn else None
            pred_r = float(rec["predicted_rating"])
            norm_cf = (float(rec["cf_score"]) - min_cf) / denom

            if anchor_book and rec["neighbor_support"] > 0:
                explanation = (
                    f"Readers who enjoyed '{anchor_book['title']}' also rated this highly "
                    f"(predicted {pred_r:.1f}/10 via Item-Item + SVD)"
                )
            else:
                explanation = (
                    f"Matches your latent reading profile across {len(effective_ratings)} rated books "
                    f"(predicted {pred_r:.1f}/10 via SVD)"
                )

            items.append(
                {
                    **b,
                    "method": "collaborative",
                    "recommendation_score": round(float(rec["cf_score"]), 4),
                    "predicted_rating": pred_r,
                    "explanation": explanation,
                    "anchor_book": (
                        {
                            "isbn": anchor_book["isbn"],
                            "title": anchor_book["title"],
                            "author": anchor_book["author"],
                        }
                        if anchor_book
                        else None
                    ),
                    "score_breakdown": {
                        "popularity": 0.0,
                        "content": 0.0,
                        "collaborative": round(float(norm_cf), 3),
                    },
                }
            )
            if len(items) >= limit:
                break

        return {
            "method": "collaborative",
            "cold_start": False,
            "rated_books_used": len(effective_ratings),
            "items": items,
        }

    def recommend_hybrid(
        self,
        user_ratings: dict[str, int] | None = None,
        favorite_authors: list[str] | None = None,
        interests: list[str] | None = None,
        liked_feedback_isbns: list[str] | None = None,
        disliked_feedback_isbns: set[str] | None = None,
        kaggle_user_id: int | None = None,
        exclude_isbns: set[str] | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        """Adaptive Hybrid Engine dynamically weighting Popularity, Content-Based, and CF."""
        ratings_map = {k.strip().upper(): float(v) for k, v in (user_ratings or {}).items() if v > 0}
        if kaggle_user_id is not None and self.cf_model and int(kaggle_user_id) in self.cf_model.user_to_idx and not ratings_map:
            ratings_map = self.cf_model.get_kaggle_user_ratings(int(kaggle_user_id))

        disliked = {x.strip().upper() for x in (disliked_feedback_isbns or set())}
        liked_fb = [x.strip().upper() for x in (liked_feedback_isbns or []) if x]
        exclude = (
            {x.strip().upper() for x in (exclude_isbns or set())}
            | set(ratings_map.keys())
            | disliked
        )

        # Incorporate positive recommendation feedback as mild seed signals for content profile
        augmented_ratings = dict(ratings_map)
        for l_isbn in liked_fb:
            if l_isbn not in augmented_ratings:
                augmented_ratings[l_isbn] = 8.0

        n_ratings = len(ratings_map)
        has_onboarding = bool((favorite_authors and len(favorite_authors) > 0) or (interests and len(interests) > 0))

        # Determine adaptive user stage & weights
        if n_ratings == 0 and not has_onboarding and not liked_fb:
            stage = "cold_start"
            weights = {"popularity": 1.0, "content": 0.0, "collaborative": 0.0}
            pop_res = self.recommend_popular(limit=limit, exclude_isbns=exclude)
            pop_res["method"] = "hybrid"
            pop_res["user_stage"] = stage
            pop_res["weights"] = weights
            pop_res["cold_start"] = True
            pop_res["cold_start_reason"] = (
                "New reader cold-start: showing top Bayesian-weighted classics. Complete onboarding or rate 1–3 books to personalize!"
            )
            return pop_res

        if n_ratings == 0:
            stage = "onboarding_seed"
            weights = {"popularity": 0.35, "content": 0.65, "collaborative": 0.0}
        elif n_ratings < 5:
            stage = "early_explorer"
            weights = {"popularity": 0.20, "content": 0.55, "collaborative": 0.25}
        elif n_ratings < 15:
            stage = "active_reader"
            weights = {"popularity": 0.15, "content": 0.35, "collaborative": 0.50}
        else:
            stage = "power_reader"
            weights = {"popularity": 0.10, "content": 0.25, "collaborative": 0.65}

        # Gather normalized candidate pools from all three algorithms
        pop_pool = self.recommend_popular(limit=60, exclude_isbns=exclude)["items"]
        content_pool = self.recommend_content_for_user(
            user_ratings={k: int(v) for k, v in augmented_ratings.items()},
            favorite_authors=favorite_authors,
            interests=interests,
            exclude_isbns=exclude,
            limit=60,
        )["items"]
        cf_res = (
            self.recommend_collaborative(
                user_ratings={k: int(v) for k, v in ratings_map.items()},
                kaggle_user_id=kaggle_user_id,
                exclude_isbns=exclude,
                limit=60,
            )
            if (n_ratings > 0 or kaggle_user_id is not None)
            else {"cold_start": True, "items": []}
        )
        cf_pool = [] if cf_res.get("cold_start") else cf_res.get("items", [])

        # If CF returned no subspace matches (e.g., user rated ultra-rare books), reallocate CF weight to content
        eff_weights = dict(weights)
        if not cf_pool and eff_weights["collaborative"] > 0:
            eff_weights["content"] += eff_weights["collaborative"] * 0.75
            eff_weights["popularity"] += eff_weights["collaborative"] * 0.25
            eff_weights["collaborative"] = 0.0

        pop_scores: dict[str, float] = {}
        if pop_pool:
            p_vals = [float(b["weighted_rating"]) for b in pop_pool]
            p_min, p_max = min(p_vals), max(p_vals)
            denom = max(p_max - p_min, 1e-5)
            pop_scores = {b["isbn"]: 0.35 + 0.65 * ((float(b["weighted_rating"]) - p_min) / denom) for b in pop_pool}

        cnt_scores = {
            b["isbn"]: float(b["score_breakdown"]["content"]) for b in content_pool
        }
        cf_scores = {
            b["isbn"]: float(b["score_breakdown"]["collaborative"]) for b in cf_pool
        }

        book_lookup: dict[str, dict[str, Any]] = {}
        explain_meta: dict[str, dict[str, Any]] = {}
        for lst in (pop_pool, content_pool, cf_pool):
            for item in lst:
                isbn_k = item["isbn"]
                if isbn_k not in book_lookup:
                    book_lookup[isbn_k] = item
                meta = explain_meta.setdefault(isbn_k, {})
                if item.get("predicted_rating") is not None:
                    meta["predicted_rating"] = item["predicted_rating"]
                if item.get("anchor_book") and "anchor_book" not in meta:
                    meta["anchor_book"] = item["anchor_book"]
                meta.setdefault("reasons", []).append((item["method"], item["explanation"]))

        # Exclude editions already rated by user
        rated_lookup = self.catalog.get_books_batch(list(ratings_map.keys()))
        seen_editions = {b["title_author_key"] for b in rated_lookup.values()}

        scored: list[tuple[str, float]] = []
        for isbn_k, b in book_lookup.items():
            s_pop = pop_scores.get(isbn_k, min(0.45, b["weighted_rating"] / 10.0) if b["explicit_count"] >= 5 else 0.0)
            s_cnt = cnt_scores.get(isbn_k, 0.0)
            s_cf = cf_scores.get(isbn_k, 0.0)
            signals_active = int(s_cnt > 0.1) + int(s_cf > 0.1) + int(s_pop > 0.2)
            consensus_bonus = 0.06 * max(0, signals_active - 1)
            total = (
                eff_weights["popularity"] * s_pop
                + eff_weights["content"] * s_cnt
                + eff_weights["collaborative"] * s_cf
                + consensus_bonus
            )
            scored.append((isbn_k, total))

        scored.sort(key=lambda x: x[1], reverse=True)

        items = []
        for isbn_k, total_score in scored:
            b = book_lookup[isbn_k]
            if b["title_author_key"] in seen_editions:
                continue
            seen_editions.add(b["title_author_key"])

            s_pop = round(pop_scores.get(isbn_k, 0.0), 3)
            s_cnt = round(cnt_scores.get(isbn_k, 0.0), 3)
            s_cf = round(cf_scores.get(isbn_k, 0.0), 3)
            meta = explain_meta.get(isbn_k, {})

            # Pick clearest human-readable hybrid explanation combining top active drivers
            parts: list[str] = []
            reasons_by_method = dict(meta.get("reasons", []))
            if "collaborative" in reasons_by_method and s_cf > 0:
                parts.append(reasons_by_method["collaborative"])
            if "content_based" in reasons_by_method and s_cnt > 0:
                parts.append(reasons_by_method["content_based"])
            if "popularity" in reasons_by_method and (not parts or s_pop > 0.6):
                parts.append(f"Highly rated community pick ({b['weighted_rating']:.2f}/10 across {b['explicit_count']:,} ratings)")
            if not parts:
                parts.append(self._format_popularity_explanation(b))

            clean_book = {
                k: v
                for k, v in b.items()
                if k not in {"rank", "method", "recommendation_score", "explanation", "score_breakdown", "anchor_book", "predicted_rating", "similarity"}
            }
            items.append(
                {
                    **clean_book,
                    "method": "hybrid",
                    "recommendation_score": round(float(total_score), 4),
                    "predicted_rating": meta.get("predicted_rating"),
                    "anchor_book": meta.get("anchor_book"),
                    "explanation": " | ".join(parts[:2]),
                    "score_breakdown": {
                        "popularity": s_pop,
                        "content": s_cnt,
                        "collaborative": s_cf,
                    },
                }
            )
            if len(items) >= limit:
                break

        return {
            "method": "hybrid",
            "user_stage": stage,
            "weights": {k: round(v, 3) for k, v in eff_weights.items()},
            "cold_start": False,
            "rated_books_count": n_ratings,
            "items": items,
        }
