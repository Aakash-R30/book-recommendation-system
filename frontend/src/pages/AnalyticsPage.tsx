import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Award, BookOpen, Database, Layers, Users } from "lucide-react";
import { api } from "../services/api";
import type { AnalyticsOverview, EvaluationReport } from "../types/book";

export function AnalyticsPage() {
  const [overview, setOverview] = useState<AnalyticsOverview | null>(null);
  const [evaluation, setEvaluation] = useState<EvaluationReport | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([api.getAnalyticsOverview(), api.getEvaluationReport()])
      .then(([ov, ev]) => {
        setOverview(ov);
        setEvaluation(ev);
      })
      .finally(() => setLoading(false));
  }, []);

  if (loading || !overview) {
    return (
      <div className="mx-auto max-w-7xl space-y-6 px-4 py-12 sm:px-6">
        <div className="h-32 animate-pulse rounded-3xl bg-paper-200" />
        <div className="grid gap-6 md:grid-cols-2">
          <div className="h-80 animate-pulse rounded-3xl bg-paper-200" />
          <div className="h-80 animate-pulse rounded-3xl bg-paper-200" />
        </div>
      </div>
    );
  }

  const ds = overview.dataset_overview;
  const rk = evaluation?.ranking_metrics;
  const rp = evaluation?.rating_prediction;

  const evalChartData = rk
    ? [
        {
          algorithm: "Popularity",
          "NDCG@10 (%)": Number((rk.popularity.ndcg_at_10 * 100).toFixed(2)),
          "HitRate@10 (%)": Number((rk.popularity.hit_rate_at_10 * 100).toFixed(2)),
          "Coverage@10 (%)": Number((rk.popularity.catalog_coverage_at_10 * 100).toFixed(2)),
        },
        {
          algorithm: "Content TF-IDF",
          "NDCG@10 (%)": Number((rk.content_based.ndcg_at_10 * 100).toFixed(2)),
          "HitRate@10 (%)": Number((rk.content_based.hit_rate_at_10 * 100).toFixed(2)),
          "Coverage@10 (%)": Number((rk.content_based.catalog_coverage_at_10 * 100).toFixed(2)),
        },
        {
          algorithm: "Collaborative",
          "NDCG@10 (%)": Number((rk.collaborative.ndcg_at_10 * 100).toFixed(2)),
          "HitRate@10 (%)": Number((rk.collaborative.hit_rate_at_10 * 100).toFixed(2)),
          "Coverage@10 (%)": Number((rk.collaborative.catalog_coverage_at_10 * 100).toFixed(2)),
        },
        {
          algorithm: "Hybrid Engine",
          "NDCG@10 (%)": Number((rk.hybrid.ndcg_at_10 * 100).toFixed(2)),
          "HitRate@10 (%)": Number((rk.hybrid.hit_rate_at_10 * 100).toFixed(2)),
          "Coverage@10 (%)": Number((rk.hybrid.catalog_coverage_at_10 * 100).toFixed(2)),
        },
      ]
    : [];

  return (
    <div className="mx-auto max-w-7xl space-y-10 px-4 py-10 sm:px-6">
      <div>
        <p className="text-xs font-semibold uppercase tracking-widest text-indigo-700">
          Verified Kaggle Statistics &amp; Leak-Free Evaluation
        </p>
        <h1 className="mt-1 font-serif text-3xl font-bold text-ink-950 sm:text-4xl">
          Dataset &amp; ML Analytics Dashboard
        </h1>
        <p className="mt-1 text-sm text-ink-600">
          Real counts computed from <span className="font-mono">arashnic/book-recommendation-dataset</span>{" "}
          alongside offline ranking and prediction benchmarks.
        </p>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[
          {
            icon: BookOpen,
            label: "Cleaned Books",
            value: ds.total_books.toLocaleString(),
            sub: `${ds.unique_authors.toLocaleString()} unique authors`,
          },
          {
            icon: Database,
            label: "Catalog Interactions",
            value: ds.total_interactions.toLocaleString(),
            sub: `${ds.explicit_ratings.toLocaleString()} explicit · ${ds.implicit_interactions.toLocaleString()} implicit`,
          },
          {
            icon: Users,
            label: "Total Registered Readers",
            value: ds.total_users.toLocaleString(),
            sub: `${ds.cf_active_users.toLocaleString()} in active CF subspace`,
          },
          {
            icon: Award,
            label: "Bayesian Prior (C / m)",
            value: `${ds.global_explicit_mean.toFixed(2)} / ${ds.min_threshold_m}`,
            sub: `${ds.cf_active_books.toLocaleString()} books in CF matrix`,
          },
        ].map(({ icon: Icon, label, value, sub }) => (
          <div
            key={label}
            className="rounded-2xl border border-paper-300 bg-white p-5 shadow-sm"
          >
            <div className="flex items-center justify-between text-indigo-700">
              <span className="text-xs font-semibold uppercase tracking-wider text-ink-500">
                {label}
              </span>
              <Icon className="h-4 w-4" />
            </div>
            <p className="mt-2 font-serif text-2xl font-bold text-ink-950 sm:text-3xl">{value}</p>
            <p className="mt-1 text-xs text-ink-500">{sub}</p>
          </div>
        ))}
      </div>

      {/* ML Evaluation Section */}
      {evaluation && rk && rp && (
        <section className="space-y-6 rounded-3xl border border-paper-300 bg-white p-6 shadow-editorial">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <div className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-indigo-700">
                <Layers className="h-4 w-4" />
                Model Comparison ({evaluation.methodology.evaluated_ranking_users.toLocaleString()} Held-Out Test Users)
              </div>
              <h2 className="mt-1 font-serif text-2xl font-bold text-ink-950">
                Offline Recommendation Quality &amp; Error Benchmarks
              </h2>
              <p className="mt-1 text-xs text-ink-500">
                {evaluation.methodology.split} · Candidate pool:{" "}
                {evaluation.methodology.candidate_pool_size.toLocaleString()} active books ·
                Relevance: {evaluation.methodology.relevance_threshold}
              </p>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <div className="h-72">
              <p className="mb-2 text-xs font-semibold text-ink-700">
                Top-10 Ranking Metrics (% NDCG@10, HitRate@10, Catalog Coverage@10)
              </p>
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={evalChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E5E0D5" />
                  <XAxis dataKey="algorithm" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="NDCG@10 (%)" fill="#4338CA" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="HitRate@10 (%)" fill="#E05A47" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="Coverage@10 (%)" fill="#0D9488" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="overflow-x-auto">
              <p className="mb-2 text-xs font-semibold text-ink-700">
                Detailed Ranking &amp; Rating Prediction Metrics
              </p>
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-paper-200 bg-paper-50 text-ink-600">
                    <th className="p-2.5">Algorithm</th>
                    <th className="p-2.5">P@5</th>
                    <th className="p-2.5">P@10</th>
                    <th className="p-2.5">Recall@10</th>
                    <th className="p-2.5">NDCG@10</th>
                    <th className="p-2.5">Coverage@10</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-paper-100 font-mono">
                  {(
                    [
                      ["Popularity", rk.popularity],
                      ["Content TF-IDF", rk.content_based],
                      ["Collaborative", rk.collaborative],
                      ["Hybrid Engine", rk.hybrid],
                    ] as const
                  ).map(([name, m]) => (
                    <tr key={name} className="hover:bg-paper-50">
                      <td className="p-2.5 font-sans font-semibold text-ink-950">{name}</td>
                      <td className="p-2.5">{m.precision_at_5.toFixed(4)}</td>
                      <td className="p-2.5">{m.precision_at_10.toFixed(4)}</td>
                      <td className="p-2.5">{m.recall_at_10.toFixed(4)}</td>
                      <td className="p-2.5">{m.ndcg_at_10.toFixed(4)}</td>
                      <td className="p-2.5">{(m.catalog_coverage_at_10 * 100).toFixed(2)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>

              <div className="mt-5 rounded-2xl border border-paper-200 bg-paper-50 p-4">
                <p className="text-xs font-semibold text-ink-800">
                  Explicit Rating Error ({rp.evaluated_interactions.toLocaleString()} Held-Out Ratings, 1–10 Scale)
                </p>
                <div className="mt-2 grid grid-cols-2 gap-2 text-xs font-mono sm:grid-cols-4">
                  {(
                    [
                      ["Global Mean", rp.global_mean_baseline],
                      ["Popularity", rp.popularity_baseline],
                      ["Collab Filter", rp.collaborative_filtering],
                      ["Hybrid", rp.hybrid_engine],
                    ] as const
                  ).map(([label, val]) => (
                    <div key={label} className="rounded-xl bg-white p-2.5 border border-paper-200">
                      <p className="font-sans text-[11px] font-semibold text-ink-600">{label}</p>
                      <p className="mt-0.5 text-ink-950">RMSE {val.rmse.toFixed(3)}</p>
                      <p className="text-ink-500">MAE {val.mae.toFixed(3)}</p>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </section>
      )}

      {/* Dataset Charts */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-3xl border border-paper-300 bg-white p-6 shadow-sm">
          <h2 className="font-serif text-xl font-bold text-ink-950">
            Rating Distribution (0 = Implicit Read vs 1–10 Explicit)
          </h2>
          <div className="mt-4 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={overview.rating_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E0D5" />
                <XAxis dataKey="rating" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                  {overview.rating_distribution.map((entry) => (
                    <Cell
                      key={entry.rating}
                      fill={entry.rating === 0 ? "#94A3B8" : "#4338CA"}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-3xl border border-paper-300 bg-white p-6 shadow-sm">
          <h2 className="font-serif text-xl font-bold text-ink-950">
            Top Authors by Explicit Rating Volume
          </h2>
          <div className="mt-4 h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={overview.top_authors.slice(0, 8)}
                layout="vertical"
                margin={{ left: 20 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E0D5" />
                <XAxis type="number" tick={{ fontSize: 11 }} />
                <YAxis
                  dataKey="author"
                  type="category"
                  width={120}
                  tick={{ fontSize: 11 }}
                />
                <Tooltip />
                <Bar dataKey="total_explicit_ratings" fill="#E05A47" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-3xl border border-paper-300 bg-white p-6 shadow-sm">
          <h2 className="font-serif text-xl font-bold text-ink-950">
            Publication Volume by Decade
          </h2>
          <div className="mt-4 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={overview.publication_decades}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E5E0D5" />
                <XAxis dataKey="decade" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#0F766E" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-3xl border border-paper-300 bg-white p-6 shadow-sm">
          <h2 className="font-serif text-xl font-bold text-ink-950">
            Data Cleaning &amp; Integrity Summary
          </h2>
          <div className="mt-4 grid gap-3 sm:grid-cols-2 text-xs">
            <div className="rounded-2xl bg-paper-50 p-4 border border-paper-200">
              <p className="font-semibold text-indigo-800">Books.csv Normalization</p>
              <ul className="mt-2 space-y-1 text-ink-700 font-mono">
                <li>Raw records: {overview.cleaning_summary.books.raw_books?.toLocaleString()}</li>
                <li>Shifted rows repaired: {overview.cleaning_summary.books.repaired_shifted_rows}</li>
                <li>Invalid years nullified: {overview.cleaning_summary.books.invalid_years_nullified?.toLocaleString()}</li>
                <li>Authors/Pubs filled: {(overview.cleaning_summary.books.missing_authors_filled || 0) + (overview.cleaning_summary.books.missing_publishers_filled || 0)}</li>
              </ul>
            </div>
            <div className="rounded-2xl bg-paper-50 p-4 border border-paper-200">
              <p className="font-semibold text-rose-800">Ratings.csv Alignment</p>
              <ul className="mt-2 space-y-1 text-ink-700 font-mono">
                <li>Raw ratings: {overview.cleaning_summary.ratings.raw_ratings?.toLocaleString()}</li>
                <li>Matched to ISBN catalog: {overview.cleaning_summary.ratings.cleaned_ratings_in_catalog?.toLocaleString()}</li>
                <li>Orphan ISBNs dropped: {overview.cleaning_summary.ratings.dropped_orphan_isbn_ratings?.toLocaleString()}</li>
                <li>Unique active users: {overview.cleaning_summary.ratings.unique_active_users?.toLocaleString()}</li>
              </ul>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
