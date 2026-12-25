import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import {
  BookOpen,
  Layers,
  Search,
  SlidersHorizontal,
  Sparkles,
  TrendingUp,
  Users,
} from "lucide-react";
import { api } from "../services/api";
import type { AnalyticsOverview, Book, RecommendationResponse } from "../types/book";
import { BookCard } from "../components/BookCard";
import { BookGridSkeleton } from "../components/Skeletons";
import { useAuth } from "../context/AuthContext";

type MethodTab = "hybrid" | "collaborative" | "content_based" | "popular";

const METHODS: Array<{
  id: MethodTab;
  label: string;
  subtitle: string;
  icon: typeof Layers;
}> = [
  {
    id: "hybrid",
    label: "Hybrid Engine",
    subtitle: "Adaptive blend of Popularity, Content & Collaborative Filtering",
    icon: Layers,
  },
  {
    id: "collaborative",
    label: "Collaborative Filtering",
    subtitle: "Item-Item Cosine neighbors + 64D TruncatedSVD latent factors",
    icon: Users,
  },
  {
    id: "content_based",
    label: "Content-Based (TF-IDF)",
    subtitle: "Title, author, publisher & era cosine similarity",
    icon: BookOpen,
  },
  {
    id: "popular",
    label: "Bayesian Popularity",
    subtitle: "Weighted scoring balancing average rating and rating volume",
    icon: TrendingUp,
  },
];

export function RecommendationsPage() {
  const { user, ratingsCount } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const initialMethod = (searchParams.get("method") as MethodTab) || "hybrid";
  const [method, setMethod] = useState<MethodTab>(
    ["hybrid", "collaborative", "content_based", "popular"].includes(initialMethod)
      ? initialMethod
      : "hybrid"
  );

  // Interactive controls
  const [kaggleUsers, setKaggleUsers] = useState<AnalyticsOverview["sample_kaggle_users"]>([]);
  const [targetPersona, setTargetPersona] = useState<string>("me");
  const [minRatings, setMinRatings] = useState<number>(20);
  const [seedBookQuery, setSeedBookQuery] = useState<string>("");
  const [seedOptions, setSeedOptions] = useState<Book[]>([]);
  const [selectedSeedIsbn, setSelectedSeedIsbn] = useState<string>("");

  const [response, setResponse] = useState<RecommendationResponse | null>(null);
  const [feedbackMap, setFeedbackMap] = useState<Record<string, boolean>>({});
  const [loading, setLoading] = useState(true);
  const [feedbackNotice, setFeedbackNotice] = useState<string | null>(null);

  useEffect(() => {
    api
      .getAnalyticsOverview()
      .then((res) => setKaggleUsers(res.sample_kaggle_users || []))
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (seedBookQuery.trim().length < 2) {
      setSeedOptions([]);
      return;
    }
    const t = window.setTimeout(() => {
      api
        .searchBooks({ q: seedBookQuery.trim(), per_page: 5 })
        .then((res) => setSeedOptions(res.items))
        .catch(() => setSeedOptions([]));
    }, 200);
    return () => window.clearTimeout(t);
  }, [seedBookQuery]);

  useEffect(() => {
    let active = true;
    setLoading(true);

    const runFetch = async () => {
      if (method === "popular") {
        return api.getPopular(16, 0, minRatings);
      }
      if (method === "content_based") {
        if (selectedSeedIsbn) {
          return api.getContentBasedForBook(selectedSeedIsbn, 16);
        }
        if (targetPersona !== "me") {
          return api.getContentBasedForUser(targetPersona, 16);
        }
        return api.getForYou("content_based", 16);
      }
      if (method === "collaborative") {
        if (targetPersona !== "me") {
          return api.getCollaborative(targetPersona, 16);
        }
        return api.getForYou("collaborative", 16);
      }
      // hybrid
      if (targetPersona !== "me") {
        return api.getHybrid(targetPersona, 16);
      }
      return api.getForYou("hybrid", 16);
    };

    runFetch()
      .then((res) => {
        if (active) setResponse(res);
      })
      .catch(() => {
        if (active) setResponse(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [method, targetPersona, minRatings, selectedSeedIsbn, user, ratingsCount]);

  const handleSelectMethod = (m: MethodTab) => {
    setMethod(m);
    setSearchParams({ method: m });
  };

  const handleFeedback = async (isbn: string, isHelpful: boolean) => {
    setFeedbackMap((prev) => ({ ...prev, [isbn]: isHelpful }));
    if (!user) {
      setFeedbackNotice("Sign in to persist feedback across sessions.");
      return;
    }
    try {
      await api.sendFeedback(isbn, method, isHelpful);
      setFeedbackNotice(
        isHelpful
          ? "Marked helpful — reinforcing similar titles in your hybrid profile."
          : "Marked not helpful — filtering this pick out of future recommendations."
      );
    } catch (err) {
      setFeedbackNotice((err as Error).message);
    }
  };

  const activeUserObj = kaggleUsers.find((u) => String(u.user_id) === targetPersona);

  return (
    <div className="mx-auto max-w-7xl space-y-8 px-4 py-10 sm:px-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-indigo-700">
            Interactive Algorithm Workbench
          </p>
          <h1 className="mt-1 font-serif text-3xl font-bold text-ink-950 sm:text-4xl">
            Personalized Recommendations
          </h1>
          <p className="mt-1 text-sm text-ink-600">
            Switch recommendation strategies, inspect adaptive weights, or benchmark against real
            Kaggle readers.
          </p>
        </div>

        <Link
          to="/onboarding"
          className="inline-flex items-center gap-2 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-2 text-xs font-semibold text-indigo-800 hover:bg-indigo-100"
        >
          <Sparkles className="h-4 w-4 text-coral-500" />
          Update My Taste Profile
        </Link>
      </div>

      {/* Method Switcher */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {METHODS.map(({ id, label, subtitle, icon: Icon }) => {
          const active = method === id;
          return (
            <button
              key={id}
              type="button"
              onClick={() => handleSelectMethod(id)}
              className={`rounded-2xl border p-4 text-left transition-all ${
                active
                  ? "border-indigo-600 bg-indigo-700 text-white shadow-editorial"
                  : "border-paper-300 bg-white text-ink-950 hover:border-indigo-300"
              }`}
            >
              <div className="flex items-center justify-between">
                <Icon className={`h-5 w-5 ${active ? "text-amber-300" : "text-indigo-700"}`} />
                {active && (
                  <span className="rounded-full bg-white/20 px-2 py-0.5 text-[10px] font-semibold uppercase">
                    Active
                  </span>
                )}
              </div>
              <p className="mt-3 font-serif text-lg font-semibold">{label}</p>
              <p className={`mt-1 text-xs ${active ? "text-indigo-100" : "text-ink-500"}`}>
                {subtitle}
              </p>
            </button>
          );
        })}
      </div>

      {/* Parameter & Persona Controls */}
      <div className="rounded-2xl border border-paper-300 bg-white p-4 shadow-sm sm:p-5">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          {method !== "popular" && (
            <div className="flex-1 space-y-1">
              <label className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-ink-600">
                <SlidersHorizontal className="h-3.5 w-3.5 text-indigo-700" />
                Target Reader Profile
              </label>
              <select
                value={targetPersona}
                onChange={(e) => {
                  setTargetPersona(e.target.value);
                  setSelectedSeedIsbn("");
                }}
                className="w-full max-w-md rounded-xl border border-paper-300 bg-paper-50 px-3 py-2 text-sm text-ink-950"
              >
                <option value="me">
                  {user
                    ? `My Account (${user.name} · ${ratingsCount} ratings)`
                    : "Guest / Cold-Start Visitor"}
                </option>
                {kaggleUsers.map((ku) => (
                  <option key={ku.user_id} value={String(ku.user_id)}>
                    Kaggle User #{ku.user_id} — {ku.tier} ({ku.explicit_rating_count} ratings)
                  </option>
                ))}
              </select>
            </div>
          )}

          {method === "content_based" && (
            <div className="relative flex-1 space-y-1">
              <label className="block text-xs font-semibold uppercase tracking-wider text-ink-600">
                Or Find Books Similar To A Specific Title
              </label>
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" />
                <input
                  type="text"
                  value={seedBookQuery}
                  onChange={(e) => setSeedBookQuery(e.target.value)}
                  placeholder="Type a book title (e.g. The Hobbit)..."
                  className="w-full rounded-xl border border-paper-300 px-3 py-2 pl-9 text-sm"
                />
              </div>
              {seedOptions.length > 0 && (
                <div className="absolute left-0 right-0 z-20 mt-1 rounded-xl border border-paper-300 bg-white shadow-lg">
                  {seedOptions.map((opt) => (
                    <button
                      key={opt.isbn}
                      type="button"
                      onClick={() => {
                        setSelectedSeedIsbn(opt.isbn);
                        setSeedBookQuery(opt.title);
                        setSeedOptions([]);
                      }}
                      className="block w-full border-b border-paper-100 px-3 py-2 text-left text-xs hover:bg-paper-50 last:border-none"
                    >
                      <span className="font-semibold text-ink-950">{opt.title}</span>{" "}
                      <span className="text-ink-500">by {opt.author}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          {method === "popular" && (
            <div className="flex flex-1 flex-wrap items-center gap-4">
              <label className="text-xs font-semibold uppercase tracking-wider text-ink-600">
                Minimum Explicit Ratings Threshold (m):{" "}
                <span className="font-mono text-indigo-700">{minRatings}</span>
              </label>
              <input
                type="range"
                min={5}
                max={120}
                step={5}
                value={minRatings}
                onChange={(e) => setMinRatings(Number(e.target.value))}
                className="w-56 accent-indigo-700"
              />
              {response?.formula && (
                <span className="rounded-lg bg-paper-100 px-3 py-1 font-mono text-[11px] text-ink-700">
                  {response.formula}
                </span>
              )}
            </div>
          )}
        </div>

        {/* Kaggle User Context Pill */}
        {activeUserObj && method !== "popular" && (
          <div className="mt-3 rounded-xl bg-paper-100 px-3.5 py-2.5 text-xs text-ink-700">
            <span className="font-semibold text-indigo-800">
              Kaggle Reader #{activeUserObj.user_id} Sample History:
            </span>{" "}
            {activeUserObj.sample_liked_books.join(" · ")}
          </div>
        )}

        {/* Adaptive Hybrid Weights Bar */}
        {response?.weights && (
          <div className="mt-4 flex flex-wrap items-center gap-3 border-t border-paper-200 pt-3 text-xs">
            <span className="font-semibold text-ink-700">
              Active Hybrid Weights ({response.user_stage?.replace("_", " ")}):
            </span>
            <span className="rounded-full bg-amber-100 px-2.5 py-0.5 font-mono text-amber-900">
              Popularity {(response.weights.popularity * 100).toFixed(0)}%
            </span>
            <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 font-mono text-indigo-900">
              Content {(response.weights.content * 100).toFixed(0)}%
            </span>
            <span className="rounded-full bg-rose-100 px-2.5 py-0.5 font-mono text-rose-900">
              Collaborative {(response.weights.collaborative * 100).toFixed(0)}%
            </span>
          </div>
        )}

        {response?.cold_start && response.cold_start_reason && (
          <div className="mt-3 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900">
            <strong>Cold-Start Handling Active:</strong> {response.cold_start_reason}
          </div>
        )}

        {feedbackNotice && (
          <div className="mt-3 rounded-xl border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs text-indigo-900">
            {feedbackNotice}
          </div>
        )}
      </div>

      {/* Results Grid */}
      {loading ? (
        <BookGridSkeleton count={8} />
      ) : (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
          {(response?.items || []).map((book) => (
            <BookCard
              key={`${method}-${book.isbn}`}
              book={book}
              showExplanation
              onFeedback={handleFeedback}
              feedbackState={feedbackMap[book.isbn] ?? null}
            />
          ))}
        </div>
      )}
    </div>
  );
}
