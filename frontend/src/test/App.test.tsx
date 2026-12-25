import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import App from "../App";

const mockOverview = {
  dataset_overview: {
    total_books: 271360,
    unique_authors: 102022,
    unique_publishers: 16807,
    total_users: 278858,
    total_interactions: 1031136,
    explicit_ratings: 383842,
    implicit_interactions: 647294,
    global_explicit_mean: 7.6267,
    min_threshold_m: 20,
    books_with_explicit_ratings: 149836,
    cf_active_books: 13787,
    cf_active_users: 20194,
  },
  cleaning_summary: { books: {}, users: {}, ratings: {} },
  rating_distribution: [],
  top_authors: [],
  top_publishers: [],
  top_books: [],
  publication_decades: [],
  user_activity_buckets: [],
  top_countries: [],
  sample_kaggle_users: [],
};

const mockPopular = {
  method: "popularity",
  items: [
    {
      isbn: "0439064864",
      title: "Harry Potter and the Chamber of Secrets (Book 2)",
      author: "J. K. Rowling",
      year: 1999,
      publisher: "Scholastic",
      image_url_l: "",
      fallback_cover_url: "",
      explicit_count: 170,
      implicit_count: 100,
      total_interactions: 270,
      avg_rating: 9.0,
      weighted_rating: 8.85,
      popularity_score: 9.5,
      explanation: "Bayesian score 8.85/10 across 170 explicit ratings",
      score_breakdown: { popularity: 1.0, content: 0, collaborative: 0 },
    },
  ],
};

describe("BookVerse App", () => {
  beforeEach(() => {
    vi.stubGlobal(
      "fetch",
      vi.fn((input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/api/analytics/overview")) {
          return Promise.resolve(
            new Response(JSON.stringify(mockOverview), { status: 200 })
          );
        }
        if (url.includes("/api/recommendations/popular")) {
          return Promise.resolve(
            new Response(JSON.stringify(mockPopular), { status: 200 })
          );
        }
        return Promise.resolve(new Response(JSON.stringify({}), { status: 200 }));
      })
    );
  });

  it("renders landing hero, navigation, and popular recommendations", async () => {
    render(<App />);
    expect(screen.getByText(/Discover books you will/i)).toBeInTheDocument();
    const matches = await screen.findAllByText(/Harry Potter and the Chamber of Secrets/i);
    expect(matches.length).toBeGreaterThan(0);
    expect(await screen.findByText(/2,?71,?360/)).toBeInTheDocument();
  });
});
