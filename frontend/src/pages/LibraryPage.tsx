import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  BookMarked,
  Clock,
  FolderPlus,
  Heart,
  Sliders,
  Star,
  Trash2,
} from "lucide-react";
import { api } from "../services/api";
import type { UserLibrary } from "../types/book";
import { BookCard } from "../components/BookCard";
import { BookCover } from "../components/BookCover";
import { useAuth } from "../context/AuthContext";

type LibraryTab = "favorites" | "ratings" | "lists" | "recent" | "preferences";

export function LibraryPage() {
  const { user, loading: authLoading, refreshUser } = useAuth();
  const [tab, setTab] = useState<LibraryTab>("favorites");
  const [library, setLibrary] = useState<UserLibrary | null>(null);
  const [loading, setLoading] = useState(false);
  const [listName, setListName] = useState("");
  const [listDesc, setListDesc] = useState("");
  const [favAuthorsInput, setFavAuthorsInput] = useState("");
  const [interestsInput, setInterestsInput] = useState("");
  const [notice, setNotice] = useState<string | null>(null);

  const loadLibrary = async () => {
    if (!user) return;
    setLoading(true);
    try {
      const data = await api.getLibrary();
      setLibrary(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user) {
      void loadLibrary();
      setFavAuthorsInput((user.favorite_authors || []).join(", "));
      setInterestsInput((user.interests || []).join(", "));
    }
  }, [user]);

  const handleCreateList = async (e: React.FormEvent) => {
    e.preventDefault();
    if (listName.trim().length < 2) return;
    try {
      await api.createReadingList(listName.trim(), listDesc.trim());
      setListName("");
      setListDesc("");
      setNotice("Reading list created.");
      await loadLibrary();
    } catch (err) {
      setNotice((err as Error).message);
    }
  };

  const handleDeleteList = async (id: number) => {
    await api.deleteReadingList(id);
    await loadLibrary();
  };

  const handleRemoveFromList = async (listId: number, isbn: string) => {
    await api.removeBookFromList(listId, isbn);
    await loadLibrary();
  };

  const handleRemoveRating = async (isbn: string) => {
    await api.deleteRating(isbn);
    await refreshUser();
    await loadLibrary();
  };

  const handleSavePrefs = async (e: React.FormEvent) => {
    e.preventDefault();
    const favorite_authors = favAuthorsInput
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    const interests = interestsInput
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    await api.updatePreferences({ favorite_authors, interests });
    await refreshUser();
    setNotice("Reading preferences updated.");
  };

  if (authLoading) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-12">
        <div className="h-64 animate-pulse rounded-3xl bg-paper-200" />
      </div>
    );
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-20 text-center">
        <BookMarked className="mx-auto h-12 w-12 text-indigo-700" />
        <h1 className="mt-4 font-serif text-3xl font-bold text-ink-950">
          Your Personal Reading Library
        </h1>
        <p className="mt-2 text-sm text-ink-600">
          Sign in or register to save favorites, rate books on a 1–10 scale, create custom reading
          lists, and unlock personalized Collaborative &amp; Hybrid recommendations.
        </p>
        <div className="mt-6 flex justify-center gap-3">
          <Link
            to="/auth?next=/library"
            className="rounded-xl bg-indigo-700 px-6 py-3 text-sm font-semibold text-white hover:bg-indigo-800"
          >
            Sign In / Create Account
          </Link>
          <Link
            to="/explore"
            className="rounded-xl border border-paper-300 bg-white px-6 py-3 text-sm font-semibold text-ink-900"
          >
            Browse Catalog
          </Link>
        </div>
      </div>
    );
  }

  const tabs: Array<{ id: LibraryTab; label: string; icon: typeof Heart; count?: number }> = [
    { id: "favorites", label: "Favorites", icon: Heart, count: library?.favorites.length },
    { id: "ratings", label: "Rated Books", icon: Star, count: library?.ratings.length },
    { id: "lists", label: "Reading Lists", icon: BookMarked, count: library?.reading_lists.length },
    { id: "recent", label: "Recently Viewed", icon: Clock, count: library?.recently_viewed.length },
    { id: "preferences", label: "Preferences", icon: Sliders },
  ];

  return (
    <div className="mx-auto max-w-7xl space-y-8 px-4 py-10 sm:px-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-indigo-700">
            Personal Collection
          </p>
          <h1 className="mt-1 font-serif text-3xl font-bold text-ink-950 sm:text-4xl">
            {user.name}&rsquo;s Library
          </h1>
        </div>
        <Link
          to="/onboarding"
          className="rounded-xl border border-paper-300 bg-white px-4 py-2 text-xs font-semibold text-ink-900 hover:border-indigo-400"
        >
          Re-run Taste Quiz
        </Link>
      </div>

      {/* Tab Bar */}
      <div className="flex flex-wrap gap-2 border-b border-paper-300 pb-3">
        {tabs.map(({ id, label, icon: Icon, count }) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold transition-colors ${
              tab === id
                ? "bg-indigo-700 text-white shadow-sm"
                : "bg-white text-ink-700 border border-paper-300 hover:bg-paper-100"
            }`}
          >
            <Icon className="h-3.5 w-3.5" />
            {label}
            {count !== undefined && (
              <span
                className={`rounded-full px-1.5 py-0.5 font-mono text-[10px] ${
                  tab === id ? "bg-white/20 text-white" : "bg-paper-100 text-ink-600"
                }`}
              >
                {count}
              </span>
            )}
          </button>
        ))}
      </div>

      {notice && (
        <div className="rounded-2xl border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-xs font-medium text-indigo-900">
          {notice}
        </div>
      )}

      {loading && !library ? (
        <div className="h-64 animate-pulse rounded-3xl bg-paper-200" />
      ) : (
        <>
          {tab === "favorites" && (
            <div>
              {library && library.favorites.length > 0 ? (
                <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
                  {library.favorites.map((b) => (
                    <BookCard key={`fav-${b.isbn}`} book={b} />
                  ))}
                </div>
              ) : (
                <div className="rounded-3xl border border-paper-300 bg-white p-10 text-center">
                  <p className="font-serif text-xl font-semibold text-ink-950">
                    No favorites saved yet
                  </p>
                  <p className="mt-1 text-sm text-ink-500">
                    Open any book page to bookmark titles you love.
                  </p>
                  <Link
                    to="/explore"
                    className="mt-4 inline-block rounded-xl bg-indigo-700 px-4 py-2 text-xs font-semibold text-white"
                  >
                    Explore Books
                  </Link>
                </div>
              )}
            </div>
          )}

          {tab === "ratings" && (
            <div className="space-y-3">
              {library && library.ratings.length > 0 ? (
                library.ratings.map((b) => (
                  <div
                    key={`rate-${b.isbn}`}
                    className="flex items-center justify-between gap-4 rounded-2xl border border-paper-300 bg-white p-4"
                  >
                    <div className="flex items-center gap-4 min-w-0">
                      <Link to={`/books/${b.isbn}`} className="w-14 shrink-0">
                        <BookCover
                          isbn={b.isbn}
                          title={b.title}
                          author={b.author}
                          year={b.year}
                          imageUrl={b.image_url_l}
                          fallbackUrl={b.fallback_cover_url}
                        />
                      </Link>
                      <div className="min-w-0">
                        <Link
                          to={`/books/${b.isbn}`}
                          className="truncate font-serif text-base font-semibold text-ink-950 hover:text-indigo-700 block"
                        >
                          {b.title}
                        </Link>
                        <p className="text-xs text-ink-500">{b.author}</p>
                      </div>
                    </div>
                    <div className="flex shrink-0 items-center gap-3">
                      <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-3 py-1 font-mono text-xs font-bold text-indigo-800">
                        <Star className="h-3.5 w-3.5 fill-amber-500 text-amber-500" />
                        {b.user_rating}/10
                      </span>
                      <button
                        type="button"
                        onClick={() => handleRemoveRating(b.isbn)}
                        title="Delete rating"
                        className="rounded-lg p-2 text-ink-400 hover:bg-rose-50 hover:text-rose-600"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                ))
              ) : (
                <div className="rounded-3xl border border-paper-300 bg-white p-10 text-center">
                  <p className="font-serif text-xl font-semibold text-ink-950">
                    You have not rated any books yet
                  </p>
                  <Link
                    to="/onboarding"
                    className="mt-4 inline-block rounded-xl bg-indigo-700 px-4 py-2 text-xs font-semibold text-white"
                  >
                    Rate Books in Onboarding
                  </Link>
                </div>
              )}
            </div>
          )}

          {tab === "lists" && (
            <div className="space-y-6">
              <form
                onSubmit={handleCreateList}
                className="flex flex-col gap-3 rounded-2xl border border-paper-300 bg-white p-4 sm:flex-row sm:items-end"
              >
                <div className="flex-1">
                  <label className="mb-1 block text-xs font-semibold text-ink-700">
                    New Reading List Name
                  </label>
                  <input
                    type="text"
                    required
                    value={listName}
                    onChange={(e) => setListName(e.target.value)}
                    placeholder="e.g. Weekend Sci-Fi Queue"
                    className="w-full rounded-xl border border-paper-300 px-3 py-2 text-sm"
                  />
                </div>
                <div className="flex-1">
                  <label className="mb-1 block text-xs font-semibold text-ink-700">
                    Description (optional)
                  </label>
                  <input
                    type="text"
                    value={listDesc}
                    onChange={(e) => setListDesc(e.target.value)}
                    placeholder="Notes about this collection..."
                    className="w-full rounded-xl border border-paper-300 px-3 py-2 text-sm"
                  />
                </div>
                <button
                  type="submit"
                  className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-indigo-700 px-4 py-2.5 text-xs font-semibold text-white hover:bg-indigo-800"
                >
                  <FolderPlus className="h-4 w-4" /> Create List
                </button>
              </form>

              <div className="space-y-4">
                {(library?.reading_lists || []).map((lst) => (
                  <div
                    key={lst.id}
                    className="rounded-2xl border border-paper-300 bg-white p-5 shadow-sm"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <h3 className="font-serif text-xl font-bold text-ink-950">{lst.name}</h3>
                        {lst.description && (
                          <p className="mt-0.5 text-xs text-ink-500">{lst.description}</p>
                        )}
                      </div>
                      <button
                        type="button"
                        onClick={() => handleDeleteList(lst.id)}
                        className="rounded-lg p-1.5 text-ink-400 hover:bg-rose-50 hover:text-rose-600"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                    {lst.items.length === 0 ? (
                      <p className="mt-3 text-xs text-ink-400">
                        Empty list — open any book detail page to add titles here.
                      </p>
                    ) : (
                      <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                        {lst.items.map((item) => (
                          <div
                            key={`${lst.id}-${item.isbn}`}
                            className="flex items-center justify-between gap-3 rounded-xl border border-paper-200 bg-paper-50 p-3"
                          >
                            <Link
                              to={`/books/${item.isbn}`}
                              className="min-w-0 flex-1 text-xs font-semibold text-ink-950 hover:text-indigo-700"
                            >
                              <p className="truncate font-serif text-sm">{item.title}</p>
                              <p className="truncate font-normal text-ink-500">{item.author}</p>
                            </Link>
                            <button
                              type="button"
                              onClick={() => handleRemoveFromList(lst.id, item.isbn)}
                              className="text-xs text-ink-400 hover:text-rose-600"
                            >
                              Remove
                            </button>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {tab === "recent" && (
            <div>
              {library && library.recently_viewed.length > 0 ? (
                <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
                  {library.recently_viewed.map((b) => (
                    <BookCard key={`rec-${b.isbn}`} book={b} />
                  ))}
                </div>
              ) : (
                <div className="rounded-3xl border border-paper-300 bg-white p-10 text-center text-sm text-ink-500">
                  Your recently viewed books will appear here as you explore the catalog.
                </div>
              )}
            </div>
          )}

          {tab === "preferences" && (
            <form
              onSubmit={handleSavePrefs}
              className="max-w-2xl space-y-4 rounded-3xl border border-paper-300 bg-white p-6 shadow-sm"
            >
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-ink-600">
                  Favorite Authors (comma-separated)
                </label>
                <input
                  type="text"
                  value={favAuthorsInput}
                  onChange={(e) => setFavAuthorsInput(e.target.value)}
                  placeholder="Stephen King, Agatha Christie, J.R.R. Tolkien"
                  className="w-full rounded-xl border border-paper-300 px-3 py-2.5 text-sm"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs font-semibold uppercase tracking-wider text-ink-600">
                  Reading Interests / Topics (comma-separated)
                </label>
                <input
                  type="text"
                  value={interestsInput}
                  onChange={(e) => setInterestsInput(e.target.value)}
                  placeholder="Mystery, Science Fiction, Classic Literature"
                  className="w-full rounded-xl border border-paper-300 px-3 py-2.5 text-sm"
                />
              </div>
              <button
                type="submit"
                className="rounded-xl bg-indigo-700 px-5 py-2.5 text-xs font-semibold text-white hover:bg-indigo-800"
              >
                Save Preferences
              </button>
            </form>
          )}
        </>
      )}
    </div>
  );
}
