export interface Book {
  isbn: string;
  title: string;
  author: string;
  year: number | null;
  publisher: string;
  image_url_s?: string;
  image_url_m?: string;
  image_url_l: string;
  fallback_cover_url: string;
  title_author_key?: string;
  explicit_count: number;
  implicit_count: number;
  total_interactions: number;
  avg_rating: number;
  weighted_rating: number;
  popularity_score: number;
  // Recommendation enrichments
  rank?: number;
  method?: string;
  recommendation_score?: number;
  predicted_rating?: number;
  explanation?: string;
  anchor_book?: {
    isbn: string;
    title: string;
    author: string;
  } | null;
  score_breakdown?: {
    popularity: number;
    content: number;
    collaborative: number;
  };
  // User library fields
  user_rating?: number;
  rated_at?: string | null;
  saved_at?: string | null;
  viewed_at?: string | null;
  notes?: string;
}

export interface RecommendationResponse {
  method: string;
  formula?: string;
  global_mean_C?: number;
  min_threshold_m?: number;
  cold_start?: boolean;
  cold_start_reason?: string;
  user_stage?: string;
  weights?: {
    popularity: number;
    content: number;
    collaborative: number;
  };
  source_book?: Book | null;
  rated_books_count?: number;
  rated_books_used?: number;
  items: Book[];
}

export interface SearchResponse {
  items: Book[];
  total: number;
  page: number;
  per_page: number;
  total_pages: number;
}

export interface UserProfile {
  id: number;
  name: string;
  email: string;
  favorite_authors: string[];
  interests: string[];
  onboarding_completed: boolean;
  created_at: string | null;
}

export interface ReadingList {
  id: number;
  name: string;
  description: string;
  created_at: string | null;
  items: Book[];
}

export interface UserLibrary {
  favorites: Book[];
  ratings: Book[];
  recently_viewed: Book[];
  reading_lists: ReadingList[];
}

export interface AnalyticsOverview {
  dataset_overview: {
    total_books: number;
    unique_authors: number;
    unique_publishers: number;
    total_users: number;
    total_interactions: number;
    explicit_ratings: number;
    implicit_interactions: number;
    global_explicit_mean: number;
    min_threshold_m: number;
    books_with_explicit_ratings: number;
    cf_active_books: number;
    cf_active_users: number;
  };
  cleaning_summary: {
    books: Record<string, number>;
    users: Record<string, number>;
    ratings: Record<string, number>;
  };
  rating_distribution: Array<{ rating: number; count: number }>;
  top_authors: Array<{
    author: string;
    book_count: number;
    total_explicit_ratings: number;
    total_interactions: number;
    avg_weighted_rating: number;
  }>;
  top_publishers: Array<{
    publisher: string;
    book_count: number;
    total_explicit_ratings: number;
    avg_weighted_rating: number;
  }>;
  top_books: Array<{
    isbn: string;
    title: string;
    author: string;
    explicit_count: number;
    avg_rating: number;
    weighted_rating: number;
  }>;
  publication_decades: Array<{ decade: string; count: number }>;
  user_activity_buckets: Array<{ bucket: string; users: number }>;
  top_countries: Array<{ country: string; users: number }>;
  sample_kaggle_users: Array<{
    user_id: number;
    tier: string;
    explicit_rating_count: number;
    avg_given_rating: number;
    sample_liked_books: string[];
  }>;
}

export interface EvaluationAlgorithmMetrics {
  precision_at_5: number;
  recall_at_5: number;
  ndcg_at_5: number;
  precision_at_10: number;
  recall_at_10: number;
  ndcg_at_10: number;
  hit_rate_at_10: number;
  catalog_coverage_at_10: number;
  unique_books_recommended: number;
}

export interface EvaluationReport {
  methodology: {
    split: string;
    candidate_pool_size: number;
    train_explicit_ratings: number;
    test_explicit_ratings: number;
    evaluated_ranking_users: number;
    relevance_threshold: string;
    evaluation_duration_sec: number;
  };
  rating_prediction: {
    evaluated_interactions: number;
    global_mean_baseline: { rmse: number; mae: number };
    popularity_baseline: { rmse: number; mae: number };
    collaborative_filtering: { rmse: number; mae: number };
    hybrid_engine: { rmse: number; mae: number };
  };
  ranking_metrics: {
    popularity: EvaluationAlgorithmMetrics;
    content_based: EvaluationAlgorithmMetrics;
    collaborative: EvaluationAlgorithmMetrics;
    hybrid: EvaluationAlgorithmMetrics;
  };
}
