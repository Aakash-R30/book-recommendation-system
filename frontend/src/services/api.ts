import type {
  AnalyticsOverview,
  Book,
  EvaluationReport,
  ReadingList,
  RecommendationResponse,
  SearchResponse,
  UserLibrary,
  UserProfile,
} from "../types/book";

const RAW_API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || "";
export const API_BASE = RAW_API_BASE.replace(/\/+$/, "");

const TOKEN_STORAGE_KEY = "bookverse_jwt_token";

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) {
      localStorage.setItem(TOKEN_STORAGE_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage errors in restricted environments
  }
}

async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  const payload = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg = (payload && (payload.error || payload.message)) || `Request failed (${res.status})`;
    throw new Error(msg);
  }
  return payload as T;
}

export const api = {
  health: () =>
    apiFetch<{
      status: string;
      catalog_books: number;
      cf_active_books: number;
      cf_active_users: number;
      ml_models_ready: boolean;
    }>("/api/health"),

  // Catalog & Search
  searchBooks: (params: Record<string, string | number | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== "" && v !== null) {
        qs.set(k, String(v));
      }
    });
    return apiFetch<SearchResponse>(`/api/search?${qs.toString()}`);
  },

  getBookDetail: (isbn: string) =>
    apiFetch<{
      book: Book;
      user_state: { user_rating: number | null; is_favorite: boolean };
    }>(`/api/books/${encodeURIComponent(isbn)}`),

  compareBooks: (isbns: string[]) =>
    apiFetch<{ books: Book[]; count: number }>(
      `/api/books/compare?isbns=${encodeURIComponent(isbns.join(","))}`
    ),

  getFacets: () =>
    apiFetch<{
      top_authors: string[];
      top_publishers: string[];
      min_year: number;
      max_year: number;
    }>("/api/books/facets"),

  getOnboardingSeeds: () =>
    apiFetch<{
      books: Book[];
      top_authors: string[];
      interest_topics: string[];
    }>("/api/onboarding/seeds"),

  // Recommendations
  getPopular: (limit = 16, offset = 0, minRatings?: number) => {
    const qs = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    if (minRatings) qs.set("min_ratings", String(minRatings));
    return apiFetch<RecommendationResponse>(`/api/recommendations/popular?${qs.toString()}`);
  },

  getContentBasedForBook: (isbn: string, limit = 12) =>
    apiFetch<RecommendationResponse>(
      `/api/recommendations/content-based/${encodeURIComponent(isbn)}?limit=${limit}`
    ),

  getSimilarBooks: (isbn: string, limit = 12) =>
    apiFetch<RecommendationResponse>(
      `/api/recommendations/similar/${encodeURIComponent(isbn)}?limit=${limit}`
    ),

  getCollaborative: (userId: string | number, limit = 16) =>
    apiFetch<RecommendationResponse>(
      `/api/recommendations/collaborative/${encodeURIComponent(String(userId))}?limit=${limit}`
    ),

  getHybrid: (userId: string | number, limit = 16) =>
    apiFetch<RecommendationResponse>(
      `/api/recommendations/hybrid/${encodeURIComponent(String(userId))}?limit=${limit}`
    ),

  getContentBasedForUser: (userId: string | number, limit = 16) =>
    apiFetch<RecommendationResponse>(
      `/api/recommendations/content-based/user/${encodeURIComponent(String(userId))}?limit=${limit}`
    ),

  getForYou: (method = "hybrid", limit = 16) =>
    apiFetch<RecommendationResponse>(
      `/api/recommendations/for-you?method=${encodeURIComponent(method)}&limit=${limit}`
    ),

  sendFeedback: (isbn: string, algorithm: string, is_helpful: boolean) =>
    apiFetch<{ message: string }>("/api/recommendations/feedback", {
      method: "POST",
      body: JSON.stringify({ isbn, algorithm, is_helpful }),
    }),

  // Auth & User Preferences
  register: (name: string, email: string, password: string) =>
    apiFetch<{ token: string; user: UserProfile }>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({ name, email, password }),
    }),

  login: (email: string, password: string) =>
    apiFetch<{ token: string; user: UserProfile }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  getMe: () =>
    apiFetch<{
      user: UserProfile;
      stats: { ratings_count: number; helpful_feedback_count: number };
    }>("/api/users/me"),

  updatePreferences: (data: {
    name?: string;
    favorite_authors?: string[];
    interests?: string[];
  }) =>
    apiFetch<{ user: UserProfile }>("/api/users/me/preferences", {
      method: "PUT",
      body: JSON.stringify(data),
    }),

  submitOnboarding: (data: {
    favorite_authors: string[];
    interests: string[];
    ratings: Array<{ isbn: string; rating: number }>;
  }) =>
    apiFetch<{ user: UserProfile; saved_ratings: number; message: string }>(
      "/api/users/me/onboarding",
      {
        method: "POST",
        body: JSON.stringify(data),
      }
    ),

  // Library, Ratings, Favorites & Lists
  getLibrary: () => apiFetch<UserLibrary>("/api/users/me/library"),

  rateBook: (isbn: string, rating: number) =>
    apiFetch<{ isbn: string; rating: number; book: Book }>("/api/ratings", {
      method: "POST",
      body: JSON.stringify({ isbn, rating }),
    }),

  deleteRating: (isbn: string) =>
    apiFetch<{ deleted: string }>(`/api/ratings/${encodeURIComponent(isbn)}`, {
      method: "DELETE",
    }),

  addFavorite: (isbn: string) =>
    apiFetch<{ isbn: string }>("/api/users/me/favorites", {
      method: "POST",
      body: JSON.stringify({ isbn }),
    }),

  removeFavorite: (isbn: string) =>
    apiFetch<{ removed: string }>(
      `/api/users/me/favorites/${encodeURIComponent(isbn)}`,
      { method: "DELETE" }
    ),

  recordRecentlyViewed: (isbn: string) =>
    apiFetch<{ recorded: string }>("/api/users/me/recently-viewed", {
      method: "POST",
      body: JSON.stringify({ isbn }),
    }),

  createReadingList: (name: string, description = "") =>
    apiFetch<{ list: ReadingList }>("/api/users/me/lists", {
      method: "POST",
      body: JSON.stringify({ name, description }),
    }),

  deleteReadingList: (listId: number) =>
    apiFetch<{ deleted_list_id: number }>(`/api/users/me/lists/${listId}`, {
      method: "DELETE",
    }),

  addBookToList: (listId: number, isbn: string, notes = "") =>
    apiFetch<{ list_id: number; isbn: string }>(
      `/api/users/me/lists/${listId}/items`,
      {
        method: "POST",
        body: JSON.stringify({ isbn, notes }),
      }
    ),

  removeBookFromList: (listId: number, isbn: string) =>
    apiFetch<{ removed: string }>(
      `/api/users/me/lists/${listId}/items/${encodeURIComponent(isbn)}`,
      { method: "DELETE" }
    ),

  // Analytics & Evaluation
  getAnalyticsOverview: () => apiFetch<AnalyticsOverview>("/api/analytics/overview"),
  getEvaluationReport: () => apiFetch<EvaluationReport>("/api/analytics/evaluation"),
};
