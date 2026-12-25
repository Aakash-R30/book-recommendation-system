import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  BookMarked,
  Check,
  GitCompare,
  Heart,
  Layers,
  Plus,
  Sparkles,
  Star,
} from "lucide-react";
import { api } from "../services/api";
import type { Book, ReadingList } from "../types/book";
import { BookCover } from "../components/BookCover";
import { BookCard } from "../components/BookCard";
import { BookGridSkeleton } from "../components/Skeletons";
import { useAuth } from "../context/AuthContext";
import { useCompare } from "../context/CompareContext";
import { pushGuestRecentIsbn } from "./DiscoverPage";

export function BookDetailPage() {
  const { isbn = "" } = useParams<{ isbn: string }>();
  const navigate = useNavigate();
  const { user, refreshUser } = useAuth();
  const { toggleCompare, isSelected } = useCompare();

  const [book, setBook] = useState<Book | null>(null);
  const [userRating, setUserRating] = useState<number | null>(null);
  const [isFavorite, setIsFavorite] = useState(false);
  const [readingLists, setReadingLists] = useState<ReadingList[]>([]);
  const [selectedListId, setSelectedListId] = useState<string>("");
  const [similarTab, setSimilarTab] = useState<"similar" | "content">("similar");
  const [similarBooks, setSimilarBooks] = useState<Book[]>([]);
  const [contentBooks, setContentBooks] = useState<Book[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    setStatusMessage(null);

    Promise.all([
      api.getBookDetail(isbn),
      api.getSimilarBooks(isbn, 8),
      api.getContentBasedForBook(isbn, 8),
    ])
      .then(([detail, simRes, contentRes]) => {
        if (!active) return;
        setBook(detail.book);
        setUserRating(detail.user_state.user_rating);
        setIsFavorite(detail.user_state.is_favorite);
        setSimilarBooks(simRes.items);
        setContentBooks(contentRes.items);
        pushGuestRecentIsbn(detail.book.isbn);
        if (user) {
          api.recordRecentlyViewed(detail.book.isbn).catch(() => {});
          api
            .getLibrary()
            .then((lib) => {
              if (active) setReadingLists(lib.reading_lists);
            })
            .catch(() => {});
        }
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
  }, [isbn, user]);

  const handleRate = async (score: number) => {
    if (!user) {
      navigate(`/auth?next=/books/${isbn}`);
      return;
    }
    try {
      await api.rateBook(isbn, score);
      setUserRating(score);
      setStatusMessage(`Saved your rating (${score}/10). Your personalized feed will adapt immediately.`);
      void refreshUser();
    } catch (err) {
      setStatusMessage((err as Error).message);
    }
  };

  const handleToggleFavorite = async () => {
    if (!user) {
      navigate(`/auth?next=/books/${isbn}`);
      return;
    }
    try {
      if (isFavorite) {
        await api.removeFavorite(isbn);
        setIsFavorite(false);
        setStatusMessage("Removed from Favorites.");
      } else {
        await api.addFavorite(isbn);
        setIsFavorite(true);
        setStatusMessage("Added to Favorites.");
      }
    } catch (err) {
      setStatusMessage((err as Error).message);
    }
  };

  const handleAddToList = async () => {
    if (!user || !selectedListId) return;
    try {
      await api.addBookToList(Number(selectedListId), isbn);
      setStatusMessage("Book added to your reading list.");
      setSelectedListId("");
    } catch (err) {
      setStatusMessage((err as Error).message);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6">
        <div className="mb-8 h-64 animate-pulse rounded-3xl bg-paper-200" />
        <BookGridSkeleton count={4} />
      </div>
    );
  }

  if (error || !book) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16 text-center">
        <h1 className="font-serif text-3xl font-bold text-ink-950">Book not found</h1>
        <p className="mt-2 text-sm text-ink-600">{error || "Unable to locate this ISBN."}</p>
        <Link
          to="/explore"
          className="mt-6 inline-flex items-center gap-2 rounded-xl bg-indigo-700 px-5 py-2.5 text-sm font-semibold text-white"
        >
          <ArrowLeft className="h-4 w-4" /> Back to Explore
        </Link>
      </div>
    );
  }

  const inCompare = isSelected(book.isbn);
  const activeRecommendations = similarTab === "similar" ? similarBooks : contentBooks;

  return (
    <div className="mx-auto max-w-7xl space-y-12 px-4 py-10 sm:px-6">
      <Link
        to="/explore"
        className="inline-flex items-center gap-1.5 text-xs font-semibold text-ink-600 hover:text-indigo-700"
      >
        <ArrowLeft className="h-4 w-4" /> Back to Catalog
      </Link>

      {/* Main Book Detail Hero */}
      <div className="grid gap-8 rounded-3xl border border-paper-300 bg-white p-6 shadow-editorial md:grid-cols-[240px_1fr] md:p-8 lg:grid-cols-[280px_1fr]">
        <div className="mx-auto w-56 md:w-full">
          <BookCover
            isbn={book.isbn}
            title={book.title}
            author={book.author}
            year={book.year}
            imageUrl={book.image_url_l || book.image_url_m}
            fallbackUrl={book.fallback_cover_url}
          />
        </div>

        <div className="space-y-5">
          <div>
            <div className="flex flex-wrap items-center gap-2 text-xs text-ink-500">
              <span className="rounded-full bg-paper-100 px-2.5 py-0.5 font-mono">
                ISBN {book.isbn}
              </span>
              {book.year && (
                <span className="rounded-full bg-paper-100 px-2.5 py-0.5">
                  Published {book.year}
                </span>
              )}
              <span className="rounded-full bg-paper-100 px-2.5 py-0.5">
                {book.publisher}
              </span>
            </div>

            <h1 className="mt-3 font-serif text-3xl font-bold leading-tight text-ink-950 sm:text-4xl">
              {book.title}
            </h1>
            <p className="mt-2 text-base text-ink-700">
              by{" "}
              <Link
                to={`/explore?author=${encodeURIComponent(book.author)}`}
                className="font-semibold text-indigo-700 hover:underline"
              >
                {book.author}
              </Link>
            </p>
          </div>

          {/* Rating Metrics Cards */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-2xl border border-amber-200 bg-amber-50/70 p-3">
              <p className="text-[11px] font-semibold uppercase text-amber-800">
                Bayesian Score
              </p>
              <p className="mt-1 flex items-center gap-1 font-serif text-2xl font-bold text-ink-950">
                <Star className="h-5 w-5 fill-amber-500 text-amber-500" />
                {book.weighted_rating > 0 ? book.weighted_rating.toFixed(2) : "—"}
              </p>
            </div>
            <div className="rounded-2xl border border-paper-300 bg-paper-50 p-3">
              <p className="text-[11px] font-semibold uppercase text-ink-500">Raw Avg Rating</p>
              <p className="mt-1 font-serif text-2xl font-bold text-ink-950">
                {book.avg_rating > 0 ? `${book.avg_rating.toFixed(2)}/10` : "Unrated"}
              </p>
            </div>
            <div className="rounded-2xl border border-paper-300 bg-paper-50 p-3">
              <p className="text-[11px] font-semibold uppercase text-ink-500">Explicit Votes</p>
              <p className="mt-1 font-serif text-2xl font-bold text-ink-950">
                {book.explicit_count.toLocaleString()}
              </p>
            </div>
            <div className="rounded-2xl border border-paper-300 bg-paper-50 p-3">
              <p className="text-[11px] font-semibold uppercase text-ink-500">
                Total Interactions
              </p>
              <p className="mt-1 font-serif text-2xl font-bold text-ink-950">
                {book.total_interactions.toLocaleString()}
              </p>
            </div>
          </div>

          {/* Interactive Rating & Actions */}
          <div className="space-y-4 rounded-2xl border border-paper-200 bg-paper-50/70 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold uppercase tracking-wider text-ink-700">
                Your Rating (1–10 Scale)
              </span>
              {userRating && (
                <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-semibold text-indigo-800">
                  Rated {userRating}/10
                </span>
              )}
            </div>
            <div className="flex flex-wrap gap-1.5">
              {[1, 2, 3, 4, 5, 6, 7, 8, 9, 10].map((num) => (
                <button
                  key={num}
                  type="button"
                  onClick={() => handleRate(num)}
                  className={`h-9 w-9 rounded-xl font-mono text-xs font-semibold transition-all ${
                    userRating === num
                      ? "bg-indigo-700 text-white shadow-sm ring-2 ring-indigo-300"
                      : "border border-paper-300 bg-white text-ink-800 hover:border-indigo-400 hover:bg-indigo-50"
                  }`}
                >
                  {num}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <button
                type="button"
                onClick={handleToggleFavorite}
                className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold transition-colors ${
                  isFavorite
                    ? "bg-rose-600 text-white"
                    : "border border-paper-300 bg-white text-ink-900 hover:border-rose-300 hover:text-rose-700"
                }`}
              >
                <Heart className={`h-4 w-4 ${isFavorite ? "fill-white" : ""}`} />
                {isFavorite ? "Saved in Favorites" : "Add to Favorites"}
              </button>

              <button
                type="button"
                onClick={() => toggleCompare(book)}
                className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold transition-colors ${
                  inCompare
                    ? "bg-indigo-700 text-white"
                    : "border border-paper-300 bg-white text-ink-900 hover:border-indigo-400"
                }`}
              >
                {inCompare ? <Check className="h-4 w-4" /> : <GitCompare className="h-4 w-4" />}
                {inCompare ? "Queued for Compare" : "Add to Compare"}
              </button>

              {user && readingLists.length > 0 && (
                <div className="flex items-center gap-2">
                  <select
                    value={selectedListId}
                    onChange={(e) => setSelectedListId(e.target.value)}
                    aria-label="Select reading list"
                    className="rounded-xl border border-paper-300 bg-white px-3 py-2 text-xs text-ink-800"
                  >
                    <option value="">Add to Reading List...</option>
                    {readingLists.map((lst) => (
                      <option key={lst.id} value={lst.id}>
                        {lst.name}
                      </option>
                    ))}
                  </select>
                  {selectedListId && (
                    <button
                      type="button"
                      onClick={handleAddToList}
                      className="inline-flex items-center gap-1 rounded-xl bg-ink-950 px-3 py-2 text-xs font-semibold text-white"
                    >
                      <Plus className="h-3.5 w-3.5" /> Add
                    </button>
                  )}
                </div>
              )}

              {user && readingLists.length === 0 && (
                <Link
                  to="/library"
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-700 hover:underline"
                >
                  <BookMarked className="h-3.5 w-3.5" /> Create a reading list
                </Link>
              )}
            </div>

            {statusMessage && (
              <p className="rounded-xl bg-indigo-50 px-3 py-2 text-xs font-medium text-indigo-900">
                {statusMessage}
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Similar & Content-Based Recommendations */}
      <section>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-indigo-700">
              Explainable Book Similarity
            </p>
            <h2 className="mt-1 font-serif text-2xl font-bold text-ink-950">
              Similar Books to &ldquo;{book.title}&rdquo;
            </h2>
          </div>

          <div className="inline-flex rounded-xl border border-paper-300 bg-white p-1">
            <button
              type="button"
              onClick={() => setSimilarTab("similar")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                similarTab === "similar"
                  ? "bg-indigo-700 text-white"
                  : "text-ink-700 hover:bg-paper-100"
              }`}
            >
              <Layers className="h-3.5 w-3.5" />
              Hybrid Similar (TF-IDF + CF)
            </button>
            <button
              type="button"
              onClick={() => setSimilarTab("content")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                similarTab === "content"
                  ? "bg-indigo-700 text-white"
                  : "text-ink-700 hover:bg-paper-100"
              }`}
            >
              <Sparkles className="h-3.5 w-3.5" />
              Pure Content TF-IDF
            </button>
          </div>
        </div>

        <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
          {activeRecommendations.map((rec) => (
            <BookCard key={`${similarTab}-${rec.isbn}`} book={rec} showExplanation />
          ))}
        </div>
      </section>
    </div>
  );
}
