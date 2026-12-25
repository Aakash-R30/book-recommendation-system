import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Clock, Flame, Sparkles, Star, Wand2 } from "lucide-react";
import { api } from "../services/api";
import type { Book, RecommendationResponse } from "../types/book";
import { BookCard } from "../components/BookCard";
import { BookGridSkeleton } from "../components/Skeletons";
import { useAuth } from "../context/AuthContext";

const GUEST_RECENT_KEY = "bookverse_recent_isbns";

export function readGuestRecentIsbns(): string[] {
  try {
    const raw = localStorage.getItem(GUEST_RECENT_KEY);
    return raw ? (JSON.parse(raw) as string[]) : [];
  } catch {
    return [];
  }
}

export function pushGuestRecentIsbn(isbn: string): void {
  try {
    const prev = readGuestRecentIsbns().filter((x) => x !== isbn);
    localStorage.setItem(GUEST_RECENT_KEY, JSON.stringify([isbn, ...prev].slice(0, 8)));
  } catch {
    // ignore storage limits
  }
}

export function DiscoverPage() {
  const { user } = useAuth();
  const [forYou, setForYou] = useState<RecommendationResponse | null>(null);
  const [popular, setPopular] = useState<Book[]>([]);
  const [topRatedGems, setTopRatedGems] = useState<Book[]>([]);
  const [recentlyViewed, setRecentlyViewed] = useState<Book[]>([]);
  const [topAuthors, setTopAuthors] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    setLoading(true);

    const loadRecent = async () => {
      if (user) {
        try {
          const lib = await api.getLibrary();
          return lib.recently_viewed.slice(0, 4);
        } catch {
          return [];
        }
      }
      const isbns = readGuestRecentIsbns().slice(0, 4);
      if (isbns.length === 0) return [];
      try {
        const res = await api.compareBooks(isbns.length >= 2 ? isbns : [...isbns, isbns[0]]);
        return res.books;
      } catch {
        return [];
      }
    };

    Promise.all([
      api.getForYou("hybrid", 8),
      api.getPopular(8, 0),
      api.searchBooks({ sort_by: "avg_rating", min_votes: 25, per_page: 8 }),
      api.getFacets(),
      loadRecent(),
    ])
      .then(([fy, pop, gems, facets, recent]) => {
        if (!active) return;
        setForYou(fy);
        setPopular(pop.items);
        setTopRatedGems(gems.items);
        setTopAuthors(facets.top_authors.slice(0, 12));
        setRecentlyViewed(recent);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [user]);

  return (
    <div className="mx-auto max-w-7xl space-y-12 px-4 py-10 sm:px-6">
      {/* Header Banner */}
      <div className="flex flex-col justify-between gap-6 rounded-3xl border border-paper-300 bg-gradient-to-br from-white via-paper-50 to-indigo-50/60 p-6 shadow-editorial sm:flex-row sm:items-center sm:p-8">
        <div className="max-w-2xl space-y-2">
          <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-widest text-indigo-700">
            <Sparkles className="h-3.5 w-3.5 text-coral-500" />
            {user ? `Welcome back, ${user.name}` : "Editorial Discovery Hub"}
          </span>
          <h1 className="font-serif text-3xl font-bold text-ink-950 sm:text-4xl">
            Curated Reading Discovery
          </h1>
          <p className="text-sm text-ink-600">
            {forYou?.cold_start_reason ||
              "Adaptive recommendations fusing your ratings, favorite authors, and collaborative reader neighborhoods."}
          </p>
        </div>

        <div className="flex shrink-0 flex-wrap gap-2.5">
          <Link
            to="/onboarding"
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800"
          >
            <Wand2 className="h-4 w-4" />
            {user?.onboarding_completed ? "Refine Taste Quiz" : "Personalize Feed"}
          </Link>
          <Link
            to="/recommendations"
            className="inline-flex items-center gap-2 rounded-xl border border-paper-300 bg-white px-4 py-2.5 text-sm font-semibold text-ink-900 hover:border-indigo-400"
          >
            Switch Algorithm
          </Link>
        </div>
      </div>

      {/* Author Spotlight Chips */}
      {topAuthors.length > 0 && (
        <section>
          <h2 className="font-serif text-xl font-semibold text-ink-950">
            Continue Exploring by Notable Authors
          </h2>
          <div className="mt-3 flex flex-wrap gap-2">
            {topAuthors.map((author) => (
              <Link
                key={author}
                to={`/explore?author=${encodeURIComponent(author)}`}
                className="rounded-full border border-paper-300 bg-white px-3.5 py-1.5 text-xs font-medium text-ink-800 transition-colors hover:border-indigo-400 hover:bg-indigo-50 hover:text-indigo-800"
              >
                {author}
              </Link>
            ))}
          </div>
        </section>
      )}

      {/* Personalized For You */}
      <section>
        <div className="flex items-end justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-indigo-700">
              {forYou?.user_stage ? `Stage: ${forYou.user_stage.replace("_", " ")}` : "Adaptive Hybrid"}
            </p>
            <h2 className="mt-1 font-serif text-2xl font-bold text-ink-950">
              Picked For You
            </h2>
          </div>
          <Link
            to="/recommendations"
            className="inline-flex items-center gap-1 text-sm font-semibold text-indigo-700 hover:underline"
          >
            Deep-Dive Engine <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
        <div className="mt-5">
          {loading ? (
            <BookGridSkeleton count={8} />
          ) : (
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
              {(forYou?.items || []).map((book) => (
                <BookCard key={book.isbn} book={book} showExplanation />
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Recently Viewed */}
      {recentlyViewed.length > 0 && (
        <section>
          <div className="flex items-center gap-2">
            <Clock className="h-5 w-5 text-indigo-700" />
            <h2 className="font-serif text-2xl font-bold text-ink-950">Recently Viewed</h2>
          </div>
          <div className="mt-5 grid grid-cols-2 gap-4 sm:grid-cols-4">
            {recentlyViewed.map((book) => (
              <BookCard key={`recent-${book.isbn}`} book={book} />
            ))}
          </div>
        </section>
      )}

      {/* Popular Classics */}
      <section>
        <div className="flex items-end justify-between gap-4">
          <div className="flex items-center gap-2">
            <Flame className="h-5 w-5 text-coral-500" />
            <h2 className="font-serif text-2xl font-bold text-ink-950">
              Most Popular Bayesian Picks
            </h2>
          </div>
          <Link
            to="/explore?sort_by=most_rated"
            className="inline-flex items-center gap-1 text-sm font-semibold text-indigo-700 hover:underline"
          >
            Explore All <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
        <div className="mt-5">
          {loading ? (
            <BookGridSkeleton count={4} />
          ) : (
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
              {popular.slice(0, 8).map((book) => (
                <BookCard key={`pop-${book.isbn}`} book={book} />
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Top Rated */}
      <section>
        <div className="flex items-end justify-between gap-4">
          <div className="flex items-center gap-2">
            <Star className="h-5 w-5 fill-amber-500 text-amber-500" />
            <h2 className="font-serif text-2xl font-bold text-ink-950">
              Highest Average Ratings (25+ Reviews)
            </h2>
          </div>
          <Link
            to="/explore?sort_by=avg_rating&min_votes=25"
            className="inline-flex items-center gap-1 text-sm font-semibold text-indigo-700 hover:underline"
          >
            Filter Top Rated <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
        <div className="mt-5">
          {loading ? (
            <BookGridSkeleton count={4} />
          ) : (
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
              {topRatedGems.map((book) => (
                <BookCard key={`gem-${book.isbn}`} book={book} />
              ))}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
