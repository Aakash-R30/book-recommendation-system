import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Check, Sparkles, Star, Wand2 } from "lucide-react";
import { api } from "../services/api";
import type { Book } from "../types/book";
import { BookCover } from "../components/BookCover";
import { useAuth } from "../context/AuthContext";

export function OnboardingPage() {
  const { user, refreshUser } = useAuth();
  const navigate = useNavigate();

  const [books, setBooks] = useState<Book[]>([]);
  const [authors, setAuthors] = useState<string[]>([]);
  const [topics, setTopics] = useState<string[]>([]);

  const [selectedInterests, setSelectedInterests] = useState<string[]>([]);
  const [selectedAuthors, setSelectedAuthors] = useState<string[]>([]);
  const [seedRatings, setSeedRatings] = useState<Record<string, number>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getOnboardingSeeds()
      .then((res) => {
        setBooks(res.books);
        setAuthors(res.top_authors);
        setTopics(res.interest_topics);
      })
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (user) {
      setSelectedInterests(user.interests || []);
      setSelectedAuthors(user.favorite_authors || []);
    }
  }, [user]);

  const toggleItem = (list: string[], val: string, setter: (v: string[]) => void) => {
    setter(list.includes(val) ? list.filter((x) => x !== val) : [...list, val]);
  };

  const handleSave = async () => {
    if (!user) {
      navigate("/auth?next=/onboarding");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const ratingsPayload = Object.entries(seedRatings).map(([isbn, rating]) => ({
        isbn,
        rating,
      }));
      await api.submitOnboarding({
        favorite_authors: selectedAuthors,
        interests: selectedInterests,
        ratings: ratingsPayload,
      });
      await refreshUser();
      navigate("/recommendations?method=hybrid");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-12">
        <div className="h-96 animate-pulse rounded-3xl bg-paper-200" />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-10 px-4 py-10 sm:px-6">
      <div className="rounded-3xl border border-paper-300 bg-gradient-to-br from-white to-indigo-50/60 p-6 shadow-editorial sm:p-8">
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-widest text-indigo-700">
          <Wand2 className="h-4 w-4 text-coral-500" />
          Interactive Reader Onboarding
        </span>
        <h1 className="mt-2 font-serif text-3xl font-bold text-ink-950 sm:text-4xl">
          Calibrate Your BookVerse Taste Profile
        </h1>
        <p className="mt-2 max-w-2xl text-sm text-ink-600">
          Solve cold-start recommendations in 30 seconds. Select themes and authors you enjoy, then
          rate a few iconic titles to activate TF-IDF content and collaborative filtering.
        </p>

        {!user && (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-950">
            <span>
              Create a free account or sign in so your onboarding preferences and ratings persist.
            </span>
            <Link
              to="/auth?next=/onboarding"
              className="rounded-xl bg-ink-950 px-3.5 py-1.5 font-semibold text-white"
            >
              Sign In / Register
            </Link>
          </div>
        )}
      </div>

      {/* Step 1: Interests */}
      <section className="rounded-3xl border border-paper-300 bg-white p-6 shadow-sm">
        <h2 className="font-serif text-xl font-bold text-ink-950">
          1. Choose Reading Interests &amp; Themes
        </h2>
        <div className="mt-4 flex flex-wrap gap-2.5">
          {topics.map((topic) => {
            const active = selectedInterests.includes(topic);
            return (
              <button
                key={topic}
                type="button"
                onClick={() => toggleItem(selectedInterests, topic, setSelectedInterests)}
                className={`inline-flex items-center gap-1.5 rounded-full border px-4 py-2 text-xs font-semibold transition-all ${
                  active
                    ? "border-indigo-700 bg-indigo-700 text-white shadow-sm"
                    : "border-paper-300 bg-paper-50 text-ink-800 hover:border-indigo-400"
                }`}
              >
                {active && <Check className="h-3.5 w-3.5" />}
                {topic}
              </button>
            );
          })}
        </div>
      </section>

      {/* Step 2: Favorite Authors */}
      <section className="rounded-3xl border border-paper-300 bg-white p-6 shadow-sm">
        <h2 className="font-serif text-xl font-bold text-ink-950">
          2. Pick Favorite Authors ({selectedAuthors.length} selected)
        </h2>
        <div className="mt-4 flex flex-wrap gap-2">
          {authors.map((author) => {
            const active = selectedAuthors.includes(author);
            return (
              <button
                key={author}
                type="button"
                onClick={() => toggleItem(selectedAuthors, author, setSelectedAuthors)}
                className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-medium transition-all ${
                  active
                    ? "border-coral-500 bg-coral-500 text-white shadow-sm"
                    : "border-paper-300 bg-white text-ink-800 hover:border-coral-400"
                }`}
              >
                {active && <Check className="h-3 w-3" />}
                {author}
              </button>
            );
          })}
        </div>
      </section>

      {/* Step 3: Quick Rate Books */}
      <section className="rounded-3xl border border-paper-300 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-serif text-xl font-bold text-ink-950">
            3. Rate Any Books You Have Read ({Object.keys(seedRatings).length} rated)
          </h2>
          <span className="text-xs text-ink-500">Rating 2+ books unlocks SVD Collaborative Filtering</span>
        </div>

        <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {books.slice(0, 12).map((b) => {
            const cur = seedRatings[b.isbn];
            return (
              <div
                key={b.isbn}
                className="flex gap-3 rounded-2xl border border-paper-200 bg-paper-50/70 p-3"
              >
                <div className="w-16 shrink-0">
                  <BookCover
                    isbn={b.isbn}
                    title={b.title}
                    author={b.author}
                    year={b.year}
                    imageUrl={b.image_url_l}
                    fallbackUrl={b.fallback_cover_url}
                  />
                </div>
                <div className="min-w-0 flex-1">
                  <p className="line-clamp-2 font-serif text-sm font-semibold text-ink-950">
                    {b.title}
                  </p>
                  <p className="truncate text-[11px] text-ink-500">{b.author}</p>
                  <div className="mt-2 flex flex-wrap gap-1">
                    {[5, 7, 8, 9, 10].map((score) => (
                      <button
                        key={score}
                        type="button"
                        onClick={() =>
                          setSeedRatings((prev) => ({
                            ...prev,
                            [b.isbn]: score,
                          }))
                        }
                        className={`inline-flex items-center gap-0.5 rounded-lg px-2 py-1 font-mono text-[11px] font-semibold ${
                          cur === score
                            ? "bg-indigo-700 text-white"
                            : "border border-paper-300 bg-white text-ink-700 hover:border-indigo-400"
                        }`}
                      >
                        <Star className="h-2.5 w-2.5 fill-amber-400 text-amber-500" />
                        {score}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {error && (
        <div className="rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800">
          {error}
        </div>
      )}

      <div className="flex justify-end gap-3">
        <button
          type="button"
          onClick={handleSave}
          disabled={saving}
          className="inline-flex items-center gap-2 rounded-2xl bg-indigo-700 px-6 py-3 text-sm font-semibold text-white shadow-editorial hover:bg-indigo-800 disabled:opacity-50"
        >
          <Sparkles className="h-4 w-4" />
          {saving
            ? "Generating Personalized Feed..."
            : user
              ? "Save & Launch Personalized Recommendations"
              : "Sign In to Save Profile"}
        </button>
      </div>
    </div>
  );
}
