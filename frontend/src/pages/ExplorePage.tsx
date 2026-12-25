import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  ChevronLeft,
  ChevronRight,
  Filter,
  LayoutGrid,
  List,
  RotateCcw,
  Search,
} from "lucide-react";
import { api } from "../services/api";
import type { Book } from "../types/book";
import { BookCard } from "../components/BookCard";
import { BookGridSkeleton } from "../components/Skeletons";

export function ExplorePage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [q, setQ] = useState(searchParams.get("q") || "");
  const [author, setAuthor] = useState(searchParams.get("author") || "");
  const [publisher, setPublisher] = useState(searchParams.get("publisher") || "");
  const [yearMin, setYearMin] = useState(searchParams.get("year_min") || "");
  const [yearMax, setYearMax] = useState(searchParams.get("year_max") || "");
  const [minRating, setMinRating] = useState(searchParams.get("min_rating") || "");
  const [minVotes, setMinVotes] = useState(searchParams.get("min_votes") || "");
  const [sortBy, setSortBy] = useState(searchParams.get("sort_by") || "popularity");
  const [page, setPage] = useState(Number(searchParams.get("page") || "1"));
  const [layout, setLayout] = useState<"grid" | "list">("grid");
  const [showFilters, setShowFilters] = useState(true);

  const [books, setBooks] = useState<Book[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [facets, setFacets] = useState<{ top_authors: string[]; top_publishers: string[] }>({
    top_authors: [],
    top_publishers: [],
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getFacets().then(setFacets).catch(() => {});
  }, []);

  useEffect(() => {
    setQ(searchParams.get("q") || "");
    setAuthor(searchParams.get("author") || "");
    setPublisher(searchParams.get("publisher") || "");
    setSortBy(searchParams.get("sort_by") || "popularity");
    setMinVotes(searchParams.get("min_votes") || "");
    setPage(Number(searchParams.get("page") || "1"));
  }, [searchParams]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    api
      .searchBooks({
        q: searchParams.get("q") || undefined,
        author: searchParams.get("author") || undefined,
        publisher: searchParams.get("publisher") || undefined,
        year_min: searchParams.get("year_min") || undefined,
        year_max: searchParams.get("year_max") || undefined,
        min_rating: searchParams.get("min_rating") || undefined,
        min_votes: searchParams.get("min_votes") || undefined,
        sort_by: searchParams.get("sort_by") || "popularity",
        page: Number(searchParams.get("page") || "1"),
        per_page: 24,
      })
      .then((res) => {
        if (!active) return;
        setBooks(res.items);
        setTotal(res.total);
        setTotalPages(res.total_pages);
      })
      .catch((err: Error) => {
        if (active) setError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [searchParams]);

  const applyFilters = (targetPage = 1) => {
    const next: Record<string, string> = {};
    if (q.trim()) next.q = q.trim();
    if (author.trim()) next.author = author.trim();
    if (publisher.trim()) next.publisher = publisher.trim();
    if (yearMin.trim()) next.year_min = yearMin.trim();
    if (yearMax.trim()) next.year_max = yearMax.trim();
    if (minRating.trim()) next.min_rating = minRating.trim();
    if (minVotes.trim()) next.min_votes = minVotes.trim();
    if (sortBy) next.sort_by = sortBy;
    if (targetPage > 1) next.page = String(targetPage);
    setSearchParams(next);
  };

  const resetAll = () => {
    setQ("");
    setAuthor("");
    setPublisher("");
    setYearMin("");
    setYearMax("");
    setMinRating("");
    setMinVotes("");
    setSortBy("popularity");
    setSearchParams({});
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    applyFilters(1);
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-indigo-700">
            Full-Text &amp; Faceted Search
          </p>
          <h1 className="mt-1 font-serif text-3xl font-bold text-ink-950 sm:text-4xl">
            Explore the Catalog
          </h1>
          <p className="mt-1 text-sm text-ink-500">
            {total.toLocaleString()} matching editions indexed in SQLite FTS5
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowFilters((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-paper-300 bg-white px-3.5 py-2 text-xs font-semibold text-ink-800 hover:border-indigo-400"
          >
            <Filter className="h-3.5 w-3.5" />
            {showFilters ? "Hide Filters" : "Show Filters"}
          </button>

          <div className="flex rounded-xl border border-paper-300 bg-white p-1">
            <button
              type="button"
              aria-label="Grid View"
              onClick={() => setLayout("grid")}
              className={`rounded-lg p-1.5 ${
                layout === "grid" ? "bg-indigo-700 text-white" : "text-ink-500"
              }`}
            >
              <LayoutGrid className="h-4 w-4" />
            </button>
            <button
              type="button"
              aria-label="List View"
              onClick={() => setLayout("list")}
              className={`rounded-lg p-1.5 ${
                layout === "list" ? "bg-indigo-700 text-white" : "text-ink-500"
              }`}
            >
              <List className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Search & Filter Panel */}
      <form
        onSubmit={handleSubmit}
        className="mt-6 rounded-2xl border border-paper-300 bg-white p-4 shadow-sm sm:p-5"
      >
        <div className="flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" />
            <input
              type="text"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Search title, author, publisher, or ISBN..."
              className="w-full rounded-xl border border-paper-300 bg-paper-50/50 py-2.5 pl-10 pr-3 text-sm focus:border-indigo-500 focus:bg-white focus:outline-none"
            />
          </div>
          <select
            value={sortBy}
            onChange={(e) => {
              const val = e.target.value;
              setSortBy(val);
              const next = Object.fromEntries(searchParams.entries());
              next.sort_by = val;
              delete next.page;
              setSearchParams(next);
            }}
            aria-label="Sort results"
            className="rounded-xl border border-paper-300 bg-white px-3.5 py-2.5 text-sm font-medium text-ink-800 focus:border-indigo-500 focus:outline-none"
          >
            <option value="popularity">Sort: Popularity Score</option>
            <option value="weighted_rating">Sort: Bayesian Weighted Rating</option>
            <option value="avg_rating">Sort: Average Rating</option>
            <option value="most_rated">Sort: Most Rated</option>
            <option value="year_desc">Sort: Publication Year (Newest)</option>
            <option value="year_asc">Sort: Publication Year (Oldest)</option>
            <option value="title_asc">Sort: Title (A–Z)</option>
          </select>
          <button
            type="submit"
            className="rounded-xl bg-indigo-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800"
          >
            Apply
          </button>
        </div>

        {showFilters && (
          <div className="mt-4 grid gap-3 border-t border-paper-200 pt-4 sm:grid-cols-2 lg:grid-cols-5">
            <div>
              <label className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-ink-500">
                Author
              </label>
              <input
                type="text"
                list="author-facets"
                value={author}
                onChange={(e) => setAuthor(e.target.value)}
                placeholder="e.g. Stephen King"
                className="w-full rounded-xl border border-paper-300 px-3 py-2 text-xs focus:border-indigo-500 focus:outline-none"
              />
              <datalist id="author-facets">
                {facets.top_authors.map((a) => (
                  <option key={a} value={a} />
                ))}
              </datalist>
            </div>

            <div>
              <label className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-ink-500">
                Publisher
              </label>
              <input
                type="text"
                list="pub-facets"
                value={publisher}
                onChange={(e) => setPublisher(e.target.value)}
                placeholder="e.g. Scholastic"
                className="w-full rounded-xl border border-paper-300 px-3 py-2 text-xs focus:border-indigo-500 focus:outline-none"
              />
              <datalist id="pub-facets">
                {facets.top_publishers.map((p) => (
                  <option key={p} value={p} />
                ))}
              </datalist>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-ink-500">
                  Year Min
                </label>
                <input
                  type="number"
                  value={yearMin}
                  onChange={(e) => setYearMin(e.target.value)}
                  placeholder="1950"
                  className="w-full rounded-xl border border-paper-300 px-3 py-2 text-xs focus:border-indigo-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-ink-500">
                  Year Max
                </label>
                <input
                  type="number"
                  value={yearMax}
                  onChange={(e) => setYearMax(e.target.value)}
                  placeholder="2026"
                  className="w-full rounded-xl border border-paper-300 px-3 py-2 text-xs focus:border-indigo-500 focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-ink-500">
                Min Avg Rating
              </label>
              <select
                value={minRating}
                onChange={(e) => setMinRating(e.target.value)}
                className="w-full rounded-xl border border-paper-300 bg-white px-3 py-2 text-xs"
              >
                <option value="">Any rating</option>
                <option value="6">6.0+ / 10</option>
                <option value="7">7.0+ / 10</option>
                <option value="8">8.0+ / 10</option>
                <option value="9">9.0+ / 10</option>
              </select>
            </div>

            <div className="flex items-end gap-2">
              <div className="flex-1">
                <label className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-ink-500">
                  Min Votes
                </label>
                <select
                  value={minVotes}
                  onChange={(e) => setMinVotes(e.target.value)}
                  className="w-full rounded-xl border border-paper-300 bg-white px-3 py-2 text-xs"
                >
                  <option value="">Any count</option>
                  <option value="5">5+ ratings</option>
                  <option value="20">20+ ratings</option>
                  <option value="50">50+ ratings</option>
                  <option value="100">100+ ratings</option>
                </select>
              </div>
              <button
                type="button"
                onClick={resetAll}
                title="Reset filters"
                className="inline-flex items-center gap-1 rounded-xl border border-paper-300 px-3 py-2 text-xs font-medium text-ink-700 hover:bg-paper-100"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Reset
              </button>
            </div>
          </div>
        )}
      </form>

      {/* Results */}
      <div className="mt-8">
        {error && (
          <div className="rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
            {error}
          </div>
        )}

        {loading ? (
          <BookGridSkeleton count={12} />
        ) : books.length === 0 ? (
          <div className="rounded-3xl border border-paper-300 bg-white p-12 text-center">
            <p className="font-serif text-xl font-semibold text-ink-950">No matching books found</p>
            <p className="mt-2 text-sm text-ink-500">
              Try broadening your search terms or clearing year and minimum rating filters.
            </p>
            <button
              type="button"
              onClick={resetAll}
              className="mt-4 rounded-xl bg-indigo-700 px-4 py-2 text-xs font-semibold text-white"
            >
              Clear All Filters
            </button>
          </div>
        ) : layout === "grid" ? (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
            {books.map((book) => (
              <BookCard key={book.isbn} book={book} />
            ))}
          </div>
        ) : (
          <div className="space-y-3">
            {books.map((book) => (
              <BookCard key={book.isbn} book={book} layout="list" />
            ))}
          </div>
        )}
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="mt-10 flex items-center justify-center gap-2">
          <button
            type="button"
            disabled={page <= 1}
            onClick={() => applyFilters(page - 1)}
            className="inline-flex items-center gap-1 rounded-xl border border-paper-300 bg-white px-3.5 py-2 text-xs font-semibold text-ink-800 disabled:opacity-40"
          >
            <ChevronLeft className="h-4 w-4" /> Prev
          </button>
          <span className="px-3 font-mono text-xs text-ink-600">
            Page {page} of {totalPages.toLocaleString()}
          </span>
          <button
            type="button"
            disabled={page >= totalPages}
            onClick={() => applyFilters(page + 1)}
            className="inline-flex items-center gap-1 rounded-xl border border-paper-300 bg-white px-3.5 py-2 text-xs font-semibold text-ink-800 disabled:opacity-40"
          >
            Next <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      )}
    </div>
  );
}
