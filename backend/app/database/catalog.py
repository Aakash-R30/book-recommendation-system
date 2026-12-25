"""Indexed SQLite read store for the cleaned 271K+ book Kaggle catalog."""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path
from typing import Any

_FTS_STRIP_RE = re.compile(r"[^\w\s]", re.UNICODE)

BOOK_COLUMNS = (
    "isbn, title, author, year, publisher, "
    "image_url_s, image_url_m, image_url_l, "
    "title_author_key, explicit_count, implicit_count, "
    "total_interactions, avg_rating, weighted_rating, popularity_score"
)
B_BOOK_COLUMNS = ", ".join(f"b.{c.strip()}" for c in BOOK_COLUMNS.split(","))


def _row_to_book(row: sqlite3.Row) -> dict[str, Any]:
    isbn = row["isbn"]
    return {
        "isbn": isbn,
        "title": row["title"],
        "author": row["author"],
        "year": int(row["year"]) if row["year"] is not None else None,
        "publisher": row["publisher"],
        "image_url_s": row["image_url_s"] or "",
        "image_url_m": row["image_url_m"] or "",
        "image_url_l": row["image_url_l"] or "",
        "fallback_cover_url": f"https://covers.openlibrary.org/b/isbn/{isbn}-L.jpg?default=false",
        "title_author_key": row["title_author_key"],
        "explicit_count": int(row["explicit_count"]),
        "implicit_count": int(row["implicit_count"]),
        "total_interactions": int(row["total_interactions"]),
        "avg_rating": round(float(row["avg_rating"]), 2),
        "weighted_rating": round(float(row["weighted_rating"]), 3),
        "popularity_score": round(float(row["popularity_score"]), 3),
    }


def _build_fts_query(raw_query: str) -> str:
    tokens = [t for t in _FTS_STRIP_RE.sub(" ", raw_query).split() if t]
    if not tokens:
        return ""
    return " ".join(f'"{tok}"*' for tok in tokens[:8])


class CatalogStore:
    """Thread-safe indexed SQLite catalog query engine."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def is_ready(self) -> bool:
        return self.db_path.exists()

    def count_books(self) -> int:
        if not self.is_ready():
            return 0
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM books").fetchone()
            return int(row["cnt"]) if row else 0

    def get_book(self, isbn: str) -> dict[str, Any] | None:
        isbn_u = isbn.strip().upper()
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT {BOOK_COLUMNS} FROM books WHERE isbn = ?", (isbn_u,)
            ).fetchone()
            return _row_to_book(row) if row else None

    def get_books_batch(self, isbns: list[str]) -> dict[str, dict[str, Any]]:
        clean = list(dict.fromkeys(x.strip().upper() for x in isbns if x and x.strip()))
        if not clean:
            return {}
        results: dict[str, dict[str, Any]] = {}
        with self._connect() as conn:
            for start in range(0, len(clean), 400):
                chunk = clean[start : start + 400]
                placeholders = ",".join("?" for _ in chunk)
                rows = conn.execute(
                    f"SELECT {BOOK_COLUMNS} FROM books WHERE isbn IN ({placeholders})",
                    chunk,
                ).fetchall()
                for row in rows:
                    results[row["isbn"]] = _row_to_book(row)
        return results

    def get_popular_books(
        self,
        limit: int = 24,
        offset: int = 0,
        min_ratings: int = 20,
        deduplicate_editions: bool = True,
        exclude_isbns: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        exclude = {x.strip().upper() for x in (exclude_isbns or set())}
        fetch_cap = max((limit + offset + len(exclude)) * 2, 120)
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT {BOOK_COLUMNS}
                FROM books
                WHERE explicit_count >= ?
                ORDER BY weighted_rating DESC, explicit_count DESC
                LIMIT ?
                """,
                (min_ratings, fetch_cap),
            ).fetchall()

        seen_editions: set[str] = set()
        selected: list[dict[str, Any]] = []
        for row in rows:
            book = _row_to_book(row)
            if book["isbn"] in exclude:
                continue
            if deduplicate_editions:
                ek = book["title_author_key"]
                if ek in seen_editions:
                    continue
                seen_editions.add(ek)
            selected.append(book)

        return selected[offset : offset + limit]

    def get_top_by_authors(
        self, authors: list[str], exclude_isbns: set[str] | None = None, limit: int = 40
    ) -> list[dict[str, Any]]:
        clean_authors = [a.strip().lower() for a in authors if a and a.strip()]
        if not clean_authors:
            return []
        exclude = {x.strip().upper() for x in (exclude_isbns or set())}
        placeholders = ",".join("?" for _ in clean_authors)
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT {BOOK_COLUMNS}
                FROM books
                WHERE author_norm IN ({placeholders})
                ORDER BY weighted_rating DESC, total_interactions DESC
                LIMIT ?
                """,
                (*clean_authors, limit * 2),
            ).fetchall()

        seen_editions: set[str] = set()
        out: list[dict[str, Any]] = []
        for row in rows:
            book = _row_to_book(row)
            if book["isbn"] in exclude:
                continue
            ek = book["title_author_key"]
            if ek in seen_editions:
                continue
            seen_editions.add(ek)
            out.append(book)
            if len(out) >= limit:
                break
        return out

    def search_books(
        self,
        q: str = "",
        author: str = "",
        publisher: str = "",
        year_min: int | None = None,
        year_max: int | None = None,
        min_rating: float | None = None,
        min_votes: int | None = None,
        sort_by: str = "popularity",
        page: int = 1,
        per_page: int = 24,
    ) -> dict[str, Any]:
        page = max(1, page)
        per_page = min(max(1, per_page), 60)
        offset = (page - 1) * per_page

        sort_clauses = {
            "popularity": "b.popularity_score DESC, b.explicit_count DESC",
            "weighted_rating": "b.weighted_rating DESC, b.explicit_count DESC",
            "avg_rating": "b.avg_rating DESC, b.explicit_count DESC",
            "most_rated": "b.explicit_count DESC, b.weighted_rating DESC",
            "year_desc": "COALESCE(b.year, 0) DESC, b.popularity_score DESC",
            "year_asc": "COALESCE(b.year, 9999) ASC, b.popularity_score DESC",
            "title_asc": "b.title_norm ASC",
        }
        order_sql = sort_clauses.get(sort_by, sort_clauses["popularity"])

        where_parts: list[str] = []
        params: list[Any] = []
        from_clause = "books b"

        q_clean = q.strip()
        if q_clean:
            fts_q = _build_fts_query(q_clean)
            isbn_probe = q_clean.upper()
            if len(isbn_probe) >= 8 and isbn_probe.replace("-", "").isalnum():
                where_parts.append("(b.isbn = ? OR b.title_norm LIKE ?)")
                params.extend([isbn_probe.replace("-", ""), f"%{q_clean.lower()}%"])
            elif fts_q:
                from_clause = "books b JOIN books_fts f ON b.rowid = f.rowid"
                where_parts.append("books_fts MATCH ?")
                params.append(fts_q)
            else:
                where_parts.append(
                    "(b.title_norm LIKE ? OR b.author_norm LIKE ? OR b.publisher_norm LIKE ?)"
                )
                like_q = f"%{q_clean.lower()}%"
                params.extend([like_q, like_q, like_q])

        if author.strip():
            where_parts.append("b.author_norm LIKE ?")
            params.append(f"%{author.strip().lower()}%")
        if publisher.strip():
            where_parts.append("b.publisher_norm LIKE ?")
            params.append(f"%{publisher.strip().lower()}%")
        if year_min is not None:
            where_parts.append("b.year >= ?")
            params.append(int(year_min))
        if year_max is not None:
            where_parts.append("b.year <= ?")
            params.append(int(year_max))
        if min_rating is not None and min_rating > 0:
            where_parts.append("b.avg_rating >= ? AND b.explicit_count > 0")
            params.append(float(min_rating))
        if min_votes is not None and min_votes > 0:
            where_parts.append("b.explicit_count >= ?")
            params.append(int(min_votes))

        where_sql = f"WHERE {' AND '.join(where_parts)}" if where_parts else ""

        with self._connect() as conn:
            try:
                count_row = conn.execute(
                    f"SELECT COUNT(*) AS total FROM {from_clause} {where_sql}", params
                ).fetchone()
                total = int(count_row["total"]) if count_row else 0

                rows = conn.execute(
                    f"""
                    SELECT {B_BOOK_COLUMNS}
                    FROM {from_clause}
                    {where_sql}
                    ORDER BY {order_sql}
                    LIMIT ? OFFSET ?
                    """,
                    (*params, per_page, offset),
                ).fetchall()
            except sqlite3.OperationalError:
                # Safe LIKE fallback if an exotic query string upsets FTS5 parser
                if q_clean:
                    like_q = f"%{q_clean.lower()}%"
                    cnt_row = conn.execute(
                        """
                        SELECT COUNT(*) AS total FROM books
                        WHERE title_norm LIKE ? OR author_norm LIKE ? OR publisher_norm LIKE ?
                        """,
                        (like_q, like_q, like_q),
                    ).fetchone()
                    total = int(cnt_row["total"]) if cnt_row else 0
                    rows = conn.execute(
                        f"""
                        SELECT {BOOK_COLUMNS} FROM books
                        WHERE title_norm LIKE ? OR author_norm LIKE ? OR publisher_norm LIKE ?
                        ORDER BY popularity_score DESC
                        LIMIT ? OFFSET ?
                        """,
                        (like_q, like_q, like_q, per_page, offset),
                    ).fetchall()
                else:
                    raise

        return {
            "items": [_row_to_book(r) for r in rows],
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": max(1, (total + per_page - 1) // per_page),
        }

    def get_facets(self) -> dict[str, Any]:
        with self._connect() as conn:
            authors = [
                r["display_author"]
                for r in conn.execute(
                    """
                    SELECT
                        COALESCE(
                            MAX(CASE WHEN author != UPPER(author) THEN author END),
                            MIN(author)
                        ) AS display_author,
                        SUM(explicit_count) AS votes
                    FROM books
                    WHERE author != 'Unknown Author' AND explicit_count > 0
                    GROUP BY author_norm
                    ORDER BY votes DESC
                    LIMIT 40
                    """
                ).fetchall()
            ]
            publishers = [
                r["display_pub"]
                for r in conn.execute(
                    """
                    SELECT
                        COALESCE(
                            MAX(CASE WHEN publisher != UPPER(publisher) THEN publisher END),
                            MIN(publisher)
                        ) AS display_pub,
                        SUM(explicit_count) AS votes
                    FROM books
                    WHERE publisher != 'Unknown Publisher' AND explicit_count > 0
                    GROUP BY publisher_norm
                    ORDER BY votes DESC
                    LIMIT 30
                    """
                ).fetchall()
            ]
            yr_row = conn.execute(
                "SELECT MIN(year) AS min_y, MAX(year) AS max_y FROM books WHERE year IS NOT NULL"
            ).fetchone()
        return {
            "top_authors": authors,
            "top_publishers": publishers,
            "min_year": int(yr_row["min_y"]) if yr_row and yr_row["min_y"] else 1806,
            "max_year": int(yr_row["max_y"]) if yr_row and yr_row["max_y"] else 2026,
        }
