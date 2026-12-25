import React, { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  ArrowRight,
  BarChart3,
  BookOpen,
  Compass,
  Layers,
  Search,
  Sparkles,
  TrendingUp,
  Users,
  Wand2,
} from "lucide-react";
import { api } from "../services/api";
import type { AnalyticsOverview, Book } from "../types/book";
import { BookCard } from "../components/BookCard";
import { BookGridSkeleton } from "../components/Skeletons";
import { useAuth } from "../context/AuthContext";

const ALGO_CARDS = [
  {
    icon: TrendingUp,
    title: "Bayesian Popularity",
    desc: "Balances average rating and rating volume via weighted scoring so viral 1-vote outliers never outrank proven literary classics.",
    badge: "Cold-Start Ready",
    color: "bg-amber-50 text-amber-800 border-amber-200",
  },
  {
    icon: BookOpen,
    title: "TF-IDF Content Filtering",
    desc: "Analyzes titles, authors, publishers, and publication eras across 271K+ editions using sparse cosine similarity.",
    badge: "Full Catalog Coverage",
    color: "bg-indigo-50 text-indigo-800 border-indigo-200",
  },
  {
    icon: Users,
    title: "Item-Item & SVD Collaborative",
    desc: "Learns subtle reader taste neighborhoods and 64-dimensional latent preferences from hundreds of thousands of explicit ratings.",
    badge: "Personalized Taste",
    color: "bg-rose-50 text-rose-800 border-rose-200",
  },
  {
    icon: Layers,
    title: "Adaptive Hybrid Engine",
    desc: "Dynamically adjusts algorithm weights as your reading history grows—and explains every single recommendation clearly.",
    badge: "Explainable AI",
    color: "bg-emerald-50 text-emerald-800 border-emerald-200",
  },
];

export function LandingPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [suggestions, setSuggestions] = useState<Book[]>([]);
  const [showDropdown, setShowDropdown] = useState(false);
  const [popularBooks, setPopularBooks] = useState<Book[]>([]);
  const [overview, setOverview] = useState<AnalyticsOverview["dataset_overview"] | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    Promise.all([api.getPopular(8, 0), api.getAnalyticsOverview()])
      .then(([popRes, analyticsRes]) => {
        if (!active) return;
        setPopularBooks(popRes.items);
        setOverview(analyticsRes.dataset_overview);
      })
      .catch(() => {
        // Handled cleanly via empty state
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    const trimmed = query.trim();
    if (trimmed.length < 2) {
      setSuggestions([]);
      return;
    }
    const timer = window.setTimeout(() => {
      api
        .searchBooks({ q: trimmed, per_page: 5, sort_by: "popularity" })
        .then((res) => setSuggestions(res.items))
        .catch(() => setSuggestions([]));
    }, 220);
    return () => window.clearTimeout(timer);
  }, [query]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setShowDropdown(false);
    navigate(`/explore?q=${encodeURIComponent(query.trim())}`);
  };

  return (
    <div className="paper-grid-bg">
      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-paper-300/70 bg-gradient-to-b from-paper-50 via-paper-50 to-paper-100/70">
        <div className="pointer-events-none absolute -top-24 right-0 h-96 w-96 rounded-full bg-indigo-200/35 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 left-0 h-80 w-80 rounded-full bg-coral-500/10 blur-3xl" />

        <div className="relative mx-auto max-w-7xl px-4 py-14 sm:px-6 sm:py-20 lg:py-24">
          <motion.div
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4 }}
            className="mx-auto max-w-3xl text-center"
          >
            <span className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-white/90 px-3.5 py-1 text-xs font-semibold text-indigo-800 shadow-sm">
              <Sparkles className="h-3.5 w-3.5 text-coral-500" />
              Powered by Kaggle Book-Crossing Data &amp; Hybrid ML
            </span>

            <h1 className="mt-6 font-serif text-4xl font-bold tracking-tight text-ink-950 sm:text-5xl lg:text-6xl">
              Discover books you will{" "}
              <span className="bg-gradient-to-r from-indigo-700 via-violet-700 to-coral-500 bg-clip-text text-transparent">
                genuinely remember.
              </span>
            </h1>

            <p className="mx-auto mt-5 max-w-2xl text-base leading-relaxed text-ink-700 sm:text-lg">
              BookVerse blends Bayesian weighted ratings, full-catalog TF-IDF content similarity,
              and Item-Item + SVD collaborative filtering into transparent, explainable book
              discovery.
            </p>

            {/* Interactive Hero Search Bar */}
            <form onSubmit={handleSubmit} className="relative mx-auto mt-8 max-w-2xl">
              <div className="flex flex-col gap-2 rounded-2xl border border-paper-300 bg-white p-2 shadow-editorial sm:flex-row sm:items-center">
                <div className="relative flex-1">
                  <Search className="pointer-events-none absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-ink-400" />
                  <input
                    type="text"
                    value={query}
                    onFocus={() => setShowDropdown(true)}
                    onBlur={() => setTimeout(() => setShowDropdown(false), 180)}
                    onChange={(e) => {
                      setQuery(e.target.value);
                      setShowDropdown(true);
                    }}
                    placeholder="Search by title, author, publisher, or ISBN..."
                    className="w-full rounded-xl py-2.5 pl-11 pr-3 text-sm text-ink-950 placeholder:text-ink-400 focus:outline-none sm:text-base"
                  />
                </div>
                <button
                  type="submit"
                  className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-700 px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-indigo-800"
                >
                  Explore Catalog
                  <ArrowRight className="h-4 w-4" />
                </button>
              </div>

              {showDropdown && suggestions.length > 0 && (
                <div className="absolute left-0 right-0 top-full z-30 mt-2 overflow-hidden rounded-2xl border border-paper-300 bg-white text-left shadow-xl">
                  {suggestions.map((b) => (
                    <Link
                      key={b.isbn}
                      to={`/books/${b.isbn}`}
                      className="flex items-center justify-between gap-3 border-b border-paper-100 px-4 py-2.5 last:border-none hover:bg-paper-50"
                    >
                      <div className="min-w-0">
                        <p className="truncate font-serif text-sm font-semibold text-ink-950">
                          {b.title}
                        </p>
                        <p className="truncate text-xs text-ink-500">
                          {b.author} {b.year ? `· ${b.year}` : ""}
                        </p>
                      </div>
                      <span className="shrink-0 rounded-full bg-paper-100 px-2 py-0.5 font-mono text-[11px] text-ink-700">
                        {b.weighted_rating > 0 ? `${b.weighted_rating.toFixed(2)}★` : "View"}
                      </span>
                    </Link>
                  ))}
                </div>
              )}
            </form>

            {/* Primary Action Pills */}
            <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
              <Link
                to="/onboarding"
                className="inline-flex items-center gap-2 rounded-xl bg-ink-950 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition-colors hover:bg-indigo-800"
              >
                <Wand2 className="h-4 w-4 text-amber-300" />
                Start Taste Onboarding
              </Link>
              <Link
                to="/discover"
                className="inline-flex items-center gap-2 rounded-xl border border-paper-300 bg-white px-5 py-2.5 text-sm font-semibold text-ink-900 transition-colors hover:border-indigo-400 hover:text-indigo-700"
              >
                <Compass className="h-4 w-4 text-indigo-600" />
                Open Discover Feed
              </Link>
              {!user && (
                <Link
                  to="/auth"
                  className="inline-flex items-center gap-2 rounded-xl border border-indigo-200 bg-indigo-50/70 px-5 py-2.5 text-sm font-semibold text-indigo-800 transition-colors hover:bg-indigo-100"
                >
                  Create Free Profile
                </Link>
              )}
            </div>
          </motion.div>

          {/* Live Dataset Stats Strip */}
          {overview && (
            <div className="mx-auto mt-12 grid max-w-4xl grid-cols-2 gap-3 sm:grid-cols-4">
              {[
                { label: "Cleaned Catalog Books", value: overview.total_books.toLocaleString() },
                { label: "Verified Interactions", value: overview.total_interactions.toLocaleString() },
                { label: "Explicit Ratings (1–10)", value: overview.explicit_ratings.toLocaleString() },
                { label: "Unique Authors", value: overview.unique_authors.toLocaleString() },
              ].map((stat) => (
                <div
                  key={stat.label}
                  className="rounded-2xl border border-paper-300/80 bg-white/85 px-4 py-3 text-center shadow-sm backdrop-blur-sm"
                >
                  <p className="font-serif text-2xl font-bold text-ink-950">{stat.value}</p>
                  <p className="mt-0.5 text-[11px] font-medium text-ink-500">{stat.label}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Architecture Highlights */}
      <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-indigo-700">
              Recommendation Intelligence
            </p>
            <h2 className="mt-1 font-serif text-3xl font-bold text-ink-950">
              Four Engines Working Together
            </h2>
          </div>
          <Link
            to="/analytics"
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-indigo-700 hover:underline"
          >
            <BarChart3 className="h-4 w-4" />
            Inspect Offline Evaluation Metrics
          </Link>
        </div>

        <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {ALGO_CARDS.map(({ icon: Icon, title, desc, badge, color }) => (
            <div
              key={title}
              className="rounded-2xl border border-paper-300/80 bg-white p-5 shadow-sm transition-shadow hover:shadow-editorial"
            >
              <div className="flex items-center justify-between">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-paper-100 text-indigo-700">
                  <Icon className="h-5 w-5" />
                </div>
                <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${color}`}>
                  {badge}
                </span>
              </div>
              <h3 className="mt-4 font-serif text-lg font-semibold text-ink-950">{title}</h3>
              <p className="mt-2 text-xs leading-relaxed text-ink-600">{desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Popular Classics Showcase */}
      <section className="mx-auto max-w-7xl px-4 pb-16 sm:px-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-coral-600">
              Bayesian Weighted Filtering
            </p>
            <h2 className="mt-1 font-serif text-3xl font-bold text-ink-950">
              Top Rated Across the Community
            </h2>
          </div>
          <Link
            to="/recommendations?method=popular"
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-indigo-700 hover:underline"
          >
            View All Ranked Picks <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        <div className="mt-8">
          {loading ? (
            <BookGridSkeleton count={8} />
          ) : (
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
              {popularBooks.map((book) => (
                <BookCard key={book.isbn} book={book} showExplanation />
              ))}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
