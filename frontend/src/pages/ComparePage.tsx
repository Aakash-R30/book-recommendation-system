import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { GitCompare, Trash2 } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useCompare } from "../context/CompareContext";
import { api } from "../services/api";
import type { Book } from "../types/book";
import { BookCover } from "../components/BookCover";

export function ComparePage() {
  const { selectedBooks, removeCompare, clearCompare } = useCompare();
  const [hydrated, setHydrated] = useState<Book[]>([]);

  useEffect(() => {
    if (selectedBooks.length >= 2) {
      api
        .compareBooks(selectedBooks.map((b) => b.isbn))
        .then((res) => setHydrated(res.books))
        .catch(() => setHydrated(selectedBooks));
    } else {
      setHydrated(selectedBooks);
    }
  }, [selectedBooks]);

  const books = hydrated.length > 0 ? hydrated : selectedBooks;

  if (books.length === 0) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-20 text-center">
        <GitCompare className="mx-auto h-12 w-12 text-indigo-700" />
        <h1 className="mt-4 font-serif text-3xl font-bold text-ink-950">Book Comparison Studio</h1>
        <p className="mt-2 text-sm text-ink-600">
          Select 2 to 4 books anywhere across Explore, Discover, or For You using the
          &ldquo;Compare&rdquo; button to inspect side-by-side rating metrics and metadata.
        </p>
        <Link
          to="/explore"
          className="mt-6 inline-block rounded-xl bg-indigo-700 px-5 py-2.5 text-sm font-semibold text-white"
        >
          Browse Books to Compare
        </Link>
      </div>
    );
  }

  const chartData = books.map((b) => ({
    name: b.title.length > 18 ? `${b.title.slice(0, 18)}…` : b.title,
    "Bayesian Score": Number(b.weighted_rating.toFixed(2)),
    "Avg Rating": Number(b.avg_rating.toFixed(2)),
  }));

  return (
    <div className="mx-auto max-w-7xl space-y-8 px-4 py-10 sm:px-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-indigo-700">
            Side-by-Side Analysis
          </p>
          <h1 className="mt-1 font-serif text-3xl font-bold text-ink-950">
            Compare Selected Books ({books.length})
          </h1>
        </div>
        <button
          type="button"
          onClick={clearCompare}
          className="rounded-xl border border-paper-300 bg-white px-4 py-2 text-xs font-semibold text-ink-700 hover:border-rose-300 hover:text-rose-700"
        >
          Clear Comparison
        </button>
      </div>

      {/* Comparison Matrix */}
      <div className="overflow-x-auto rounded-3xl border border-paper-300 bg-white shadow-editorial">
        <table className="w-full min-w-[680px] text-left text-sm">
          <thead>
            <tr className="border-b border-paper-200 bg-paper-50">
              <th className="w-44 p-4 text-xs font-semibold uppercase tracking-wider text-ink-500">
                Attribute
              </th>
              {books.map((b) => (
                <th key={b.isbn} className="p-4 align-top">
                  <div className="flex items-start justify-between gap-2">
                    <Link to={`/books/${b.isbn}`} className="w-20 shrink-0">
                      <BookCover
                        isbn={b.isbn}
                        title={b.title}
                        author={b.author}
                        year={b.year}
                        imageUrl={b.image_url_l}
                        fallbackUrl={b.fallback_cover_url}
                      />
                    </Link>
                    <button
                      type="button"
                      onClick={() => removeCompare(b.isbn)}
                      title="Remove"
                      className="rounded-lg p-1 text-ink-400 hover:bg-rose-50 hover:text-rose-600"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                  <Link
                    to={`/books/${b.isbn}`}
                    className="mt-3 block font-serif text-base font-bold text-ink-950 hover:text-indigo-700"
                  >
                    {b.title}
                  </Link>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-paper-200 text-xs sm:text-sm">
            {[
              { label: "Author", render: (b: Book) => b.author },
              { label: "Publication Year", render: (b: Book) => b.year ?? "Unknown" },
              { label: "Publisher", render: (b: Book) => b.publisher },
              {
                label: "Bayesian Weighted Score",
                render: (b: Book) => (
                  <span className="font-mono font-bold text-indigo-700">
                    {b.weighted_rating > 0 ? `${b.weighted_rating.toFixed(3)} / 10` : "—"}
                  </span>
                ),
              },
              {
                label: "Raw Average Rating",
                render: (b: Book) =>
                  b.avg_rating > 0 ? `${b.avg_rating.toFixed(2)} / 10` : "Unrated",
              },
              {
                label: "Explicit Ratings (1–10)",
                render: (b: Book) => b.explicit_count.toLocaleString(),
              },
              {
                label: "Implicit Interactions (0)",
                render: (b: Book) => b.implicit_count.toLocaleString(),
              },
              {
                label: "Total Interactions",
                render: (b: Book) => b.total_interactions.toLocaleString(),
              },
              { label: "ISBN", render: (b: Book) => <span className="font-mono">{b.isbn}</span> },
            ].map((row) => (
              <tr key={row.label} className="hover:bg-paper-50/70">
                <td className="p-4 font-semibold text-ink-700">{row.label}</td>
                {books.map((b) => (
                  <td key={`${row.label}-${b.isbn}`} className="p-4 text-ink-900">
                    {row.render(b)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Rating Comparison Chart */}
      <div className="rounded-3xl border border-paper-300 bg-white p-6 shadow-sm">
        <h2 className="font-serif text-xl font-bold text-ink-950">
          Bayesian Score vs. Raw Average Rating
        </h2>
        <div className="mt-4 h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E5E0D5" />
              <XAxis dataKey="name" tick={{ fontSize: 12 }} />
              <YAxis domain={[0, 10]} tick={{ fontSize: 12 }} />
              <Tooltip />
              <Bar dataKey="Bayesian Score" fill="#4338CA" radius={[6, 6, 0, 0]} />
              <Bar dataKey="Avg Rating" fill="#E05A47" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
