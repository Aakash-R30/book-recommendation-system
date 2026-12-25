import { Link } from "react-router-dom";
import { motion } from "framer-motion";
import {
  GitCompare,
  Sparkles,
  Star,
  ThumbsDown,
  ThumbsUp,
  Check,
} from "lucide-react";
import type { Book } from "../types/book";
import { BookCover } from "./BookCover";
import { useCompare } from "../context/CompareContext";

interface BookCardProps {
  book: Book;
  showExplanation?: boolean;
  onFeedback?: (isbn: string, isHelpful: boolean) => void;
  feedbackState?: boolean | null;
  layout?: "grid" | "list";
}

export function BookCard({
  book,
  showExplanation = false,
  onFeedback,
  feedbackState = null,
  layout = "grid",
}: BookCardProps) {
  const { toggleCompare, isSelected } = useCompare();
  const inCompare = isSelected(book.isbn);
  const displayRating =
    book.weighted_rating > 0 ? book.weighted_rating : book.avg_rating;

  if (layout === "list") {
    return (
      <motion.article
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        className="group flex flex-col gap-4 rounded-2xl border border-paper-300/80 bg-white p-4 shadow-sm transition-shadow hover:shadow-editorial sm:flex-row sm:items-center"
      >
        <Link to={`/books/${book.isbn}`} className="w-24 shrink-0">
          <BookCover
            isbn={book.isbn}
            title={book.title}
            author={book.author}
            year={book.year}
            imageUrl={book.image_url_l || book.image_url_m}
            fallbackUrl={book.fallback_cover_url}
          />
        </Link>
        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <Link
                to={`/books/${book.isbn}`}
                className="font-serif text-lg font-semibold text-ink-950 transition-colors hover:text-indigo-700"
              >
                {book.title}
              </Link>
              <p className="text-sm text-ink-500">
                by <span className="font-medium text-ink-700">{book.author}</span>
                {book.year ? ` · ${book.year}` : ""} · {book.publisher}
              </p>
            </div>
            <div className="flex items-center gap-2">
              {displayRating > 0 && (
                <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-800 ring-1 ring-amber-200">
                  <Star className="h-3.5 w-3.5 fill-amber-500 text-amber-500" />
                  {displayRating.toFixed(2)}
                  <span className="font-normal text-amber-700">
                    ({book.explicit_count.toLocaleString()})
                  </span>
                </span>
              )}
              <button
                type="button"
                onClick={() => toggleCompare(book)}
                className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-medium transition-colors ${
                  inCompare
                    ? "bg-indigo-700 text-white"
                    : "bg-paper-100 text-ink-700 hover:bg-paper-200"
                }`}
              >
                {inCompare ? <Check className="h-3 w-3" /> : <GitCompare className="h-3 w-3" />}
                {inCompare ? "Compared" : "Compare"}
              </button>
            </div>
          </div>
          {showExplanation && book.explanation && (
            <p className="rounded-lg bg-indigo-50/70 px-3 py-1.5 text-xs text-indigo-950">
              <Sparkles className="mr-1.5 inline h-3.5 w-3.5 text-indigo-600" />
              {book.explanation}
            </p>
          )}
          <p className="font-mono text-[11px] text-ink-400">
            ISBN {book.isbn} · {book.total_interactions.toLocaleString()} total interactions
          </p>
        </div>
      </motion.article>
    );
  }

  return (
    <motion.article
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      whileHover={{ y: -4 }}
      transition={{ duration: 0.2 }}
      className="group flex flex-col justify-between rounded-2xl border border-paper-300/75 bg-white p-3.5 shadow-sm transition-shadow hover:border-indigo-300/70 hover:shadow-editorial"
    >
      <div>
        <div className="relative mb-3">
          <Link to={`/books/${book.isbn}`} className="block">
            <BookCover
              isbn={book.isbn}
              title={book.title}
              author={book.author}
              year={book.year}
              imageUrl={book.image_url_l || book.image_url_m}
              fallbackUrl={book.fallback_cover_url}
            />
          </Link>

          {book.rank && (
            <span className="absolute left-2 top-2 rounded-full bg-ink-950/85 px-2.5 py-0.5 font-mono text-[11px] font-semibold text-white backdrop-blur-sm">
              #{book.rank}
            </span>
          )}

          {book.predicted_rating !== undefined && book.predicted_rating !== null && (
            <span className="absolute right-2 top-2 rounded-full bg-indigo-700/90 px-2 py-0.5 text-[11px] font-semibold text-white shadow-sm backdrop-blur-sm">
              Est. {book.predicted_rating.toFixed(1)}/10
            </span>
          )}

          <button
            type="button"
            onClick={() => toggleCompare(book)}
            title={inCompare ? "Remove from comparison" : "Add to comparison"}
            className={`absolute bottom-2 right-2 inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-medium shadow-sm backdrop-blur-md transition-all ${
              inCompare
                ? "bg-indigo-700 text-white opacity-100"
                : "bg-white/90 text-ink-900 opacity-0 group-hover:opacity-100 focus:opacity-100"
            }`}
          >
            {inCompare ? <Check className="h-3 w-3" /> : <GitCompare className="h-3 w-3" />}
            {inCompare ? "Added" : "Compare"}
          </button>
        </div>

        <Link
          to={`/books/${book.isbn}`}
          className="line-clamp-2 font-serif text-[15px] font-semibold leading-snug text-ink-950 transition-colors hover:text-indigo-700"
        >
          {book.title}
        </Link>
        <p className="mt-1 line-clamp-1 text-xs font-medium text-ink-500">{book.author}</p>
      </div>

      <div className="mt-3 space-y-2 border-t border-paper-200 pt-2.5">
        <div className="flex items-center justify-between text-xs">
          {displayRating > 0 ? (
            <span className="inline-flex items-center gap-1 font-semibold text-ink-900">
              <Star className="h-3.5 w-3.5 fill-amber-500 text-amber-500" />
              {displayRating.toFixed(2)}
              <span className="font-normal text-ink-400">
                ({book.explicit_count.toLocaleString()})
              </span>
            </span>
          ) : (
            <span className="text-[11px] text-ink-400">Unrated in subset</span>
          )}
          <span className="font-mono text-[11px] text-ink-400">
            {book.year ?? "—"}
          </span>
        </div>

        {showExplanation && book.explanation && (
          <div className="rounded-xl bg-paper-100/90 p-2 text-[11px] leading-relaxed text-ink-700">
            <span className="font-semibold text-indigo-700">Why: </span>
            <span className="line-clamp-3">{book.explanation}</span>

            {book.score_breakdown && (
              <div className="mt-1.5 flex items-center gap-1.5 text-[10px] font-mono text-ink-500">
                {book.score_breakdown.popularity > 0 && (
                  <span className="rounded bg-amber-100/80 px-1.5 py-0.5 text-amber-900">
                    Pop {(book.score_breakdown.popularity * 100).toFixed(0)}%
                  </span>
                )}
                {book.score_breakdown.content > 0 && (
                  <span className="rounded bg-indigo-100/80 px-1.5 py-0.5 text-indigo-900">
                    Content {(book.score_breakdown.content * 100).toFixed(0)}%
                  </span>
                )}
                {book.score_breakdown.collaborative > 0 && (
                  <span className="rounded bg-rose-100/80 px-1.5 py-0.5 text-rose-900">
                    CF {(book.score_breakdown.collaborative * 100).toFixed(0)}%
                  </span>
                )}
              </div>
            )}
          </div>
        )}

        {onFeedback && (
          <div className="flex items-center justify-between pt-0.5">
            <span className="text-[11px] text-ink-400">Helpful pick?</span>
            <div className="flex items-center gap-1">
              <button
                type="button"
                aria-label="Mark helpful"
                onClick={() => onFeedback(book.isbn, true)}
                className={`rounded-lg p-1.5 transition-colors ${
                  feedbackState === true
                    ? "bg-emerald-100 text-emerald-700"
                    : "text-ink-400 hover:bg-paper-100 hover:text-emerald-700"
                }`}
              >
                <ThumbsUp className="h-3.5 w-3.5" />
              </button>
              <button
                type="button"
                aria-label="Mark not helpful"
                onClick={() => onFeedback(book.isbn, false)}
                className={`rounded-lg p-1.5 transition-colors ${
                  feedbackState === false
                    ? "bg-rose-100 text-rose-700"
                    : "text-ink-400 hover:bg-paper-100 hover:text-rose-700"
                }`}
              >
                <ThumbsDown className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        )}
      </div>
    </motion.article>
  );
}
