import React, { useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import {
  BarChart3,
  BookMarked,
  Compass,
  GitCompare,
  Library,
  LogOut,
  Menu,
  Search,
  Sparkles,
  User,
  Wand2,
  X,
} from "lucide-react";
import { BrandLogo } from "./Logo";
import { useAuth } from "../context/AuthContext";
import { useCompare } from "../context/CompareContext";

const NAV_LINKS = [
  { to: "/discover", label: "Discover", icon: Compass },
  { to: "/explore", label: "Explore", icon: Search },
  { to: "/recommendations", label: "For You", icon: Sparkles },
  { to: "/library", label: "My Library", icon: BookMarked },
  { to: "/analytics", label: "Analytics", icon: BarChart3 },
];

export function AppLayout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const { selectedBooks, clearCompare } = useCompare();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [quickQuery, setQuickQuery] = useState("");
  const navigate = useNavigate();

  const handleQuickSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (!quickQuery.trim()) return;
    navigate(`/explore?q=${encodeURIComponent(quickQuery.trim())}`);
    setMobileOpen(false);
  };

  return (
    <div className="min-h-screen flex flex-col bg-paper-50 text-ink-950">
      <header className="glass-nav sticky top-0 z-40 border-b border-paper-300/80">
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6">
          <Link to="/" aria-label="BookVerse Home" className="shrink-0">
            <BrandLogo />
          </Link>

          <nav className="hidden items-center gap-1 lg:flex">
            {NAV_LINKS.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  `inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-indigo-700 text-white shadow-sm"
                      : "text-ink-700 hover:bg-paper-200/70 hover:text-ink-950"
                  }`
                }
              >
                <Icon className="h-4 w-4" />
                {label}
              </NavLink>
            ))}
          </nav>

          <form
            onSubmit={handleQuickSearch}
            className="hidden max-w-xs flex-1 items-center md:flex"
          >
            <div className="relative w-full">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" />
              <input
                type="search"
                value={quickQuery}
                onChange={(e) => setQuickQuery(e.target.value)}
                placeholder="Search title, author, ISBN..."
                className="w-full rounded-xl border border-paper-300 bg-white/90 py-1.5 pl-9 pr-3 text-sm text-ink-950 placeholder:text-ink-400 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
            </div>
          </form>

          <div className="hidden items-center gap-2 sm:flex">
            <Link
              to="/onboarding"
              className="inline-flex items-center gap-1.5 rounded-xl border border-paper-300 bg-white px-3 py-1.5 text-xs font-semibold text-ink-900 transition-colors hover:border-indigo-400 hover:text-indigo-700"
            >
              <Wand2 className="h-3.5 w-3.5 text-coral-500" />
              Taste Quiz
            </Link>
            {user ? (
              <div className="flex items-center gap-2">
                <Link
                  to="/library"
                  className="inline-flex items-center gap-1.5 rounded-xl bg-paper-200/80 px-3 py-1.5 text-xs font-semibold text-ink-950 hover:bg-paper-200"
                >
                  <User className="h-3.5 w-3.5 text-indigo-700" />
                  {user.name.split(" ")[0]}
                </Link>
                <button
                  type="button"
                  onClick={logout}
                  title="Sign out"
                  className="rounded-xl p-2 text-ink-500 transition-colors hover:bg-paper-200 hover:text-coral-600"
                >
                  <LogOut className="h-4 w-4" />
                </button>
              </div>
            ) : (
              <Link
                to="/auth"
                className="inline-flex items-center gap-1.5 rounded-xl bg-ink-950 px-3.5 py-2 text-xs font-semibold text-white transition-colors hover:bg-indigo-800"
              >
                Sign In
              </Link>
            )}
          </div>

          <button
            type="button"
            aria-label="Toggle Menu"
            onClick={() => setMobileOpen((v) => !v)}
            className="rounded-xl p-2 text-ink-800 hover:bg-paper-200 lg:hidden"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        {mobileOpen && (
          <div className="border-t border-paper-300 bg-paper-50 px-4 py-4 lg:hidden">
            <form onSubmit={handleQuickSearch} className="mb-3">
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" />
                <input
                  type="search"
                  value={quickQuery}
                  onChange={(e) => setQuickQuery(e.target.value)}
                  placeholder="Search 271K+ books..."
                  className="w-full rounded-xl border border-paper-300 bg-white py-2 pl-9 pr-3 text-sm"
                />
              </div>
            </form>
            <div className="grid grid-cols-2 gap-2">
              {NAV_LINKS.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-2 rounded-xl px-3 py-2.5 text-sm font-medium ${
                      isActive ? "bg-indigo-700 text-white" : "bg-white text-ink-800 border border-paper-200"
                    }`
                  }
                >
                  <Icon className="h-4 w-4" />
                  {label}
                </NavLink>
              ))}
              <Link
                to="/onboarding"
                onClick={() => setMobileOpen(false)}
                className="flex items-center gap-2 rounded-xl border border-paper-200 bg-white px-3 py-2.5 text-sm font-medium text-ink-800"
              >
                <Wand2 className="h-4 w-4 text-coral-500" />
                Taste Quiz
              </Link>
            </div>
            <div className="mt-3 flex items-center justify-between border-t border-paper-200 pt-3">
              {user ? (
                <>
                  <span className="text-xs font-semibold text-ink-700">Signed in as {user.name}</span>
                  <button
                    type="button"
                    onClick={() => {
                      logout();
                      setMobileOpen(false);
                    }}
                    className="text-xs font-semibold text-coral-600"
                  >
                    Sign Out
                  </button>
                </>
              ) : (
                <Link
                  to="/auth"
                  onClick={() => setMobileOpen(false)}
                  className="w-full rounded-xl bg-ink-950 py-2 text-center text-sm font-semibold text-white"
                >
                  Sign In / Register
                </Link>
              )}
            </div>
          </div>
        )}
      </header>

      <main className="flex-1">{children}</main>

      {/* Floating Comparison Bar */}
      {selectedBooks.length > 0 && (
        <div className="fixed bottom-4 left-1/2 z-50 flex w-[92%] max-w-2xl -translate-x-1/2 items-center justify-between gap-3 rounded-2xl border border-indigo-200 bg-ink-950/95 px-4 py-3 text-white shadow-2xl backdrop-blur-md">
          <div className="flex items-center gap-2.5 overflow-hidden">
            <GitCompare className="h-4 w-4 shrink-0 text-amber-300" />
            <div className="truncate text-xs sm:text-sm">
              <span className="font-semibold">{selectedBooks.length}</span>{" "}
              {selectedBooks.length === 1 ? "book" : "books"} queued for comparison
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <button
              type="button"
              onClick={clearCompare}
              className="rounded-lg px-2.5 py-1.5 text-xs text-paper-200 hover:bg-white/10"
            >
              Clear
            </button>
            <Link
              to="/compare"
              className="rounded-xl bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-500"
            >
              Compare Now
            </Link>
          </div>
        </div>
      )}

      <footer className="mt-16 border-t border-paper-300/80 bg-paper-100/70">
        <div className="mx-auto flex max-w-7xl flex-col gap-6 px-4 py-10 sm:px-6 md:flex-row md:items-center md:justify-between">
          <div className="space-y-2">
            <BrandLogo />
            <p className="max-w-md text-xs leading-relaxed text-ink-500">
              Editorial book discovery powered by Bayesian Popularity Filtering, TF-IDF Content
              Similarity, Item-Item &amp; SVD Collaborative Filtering, and Adaptive Hybrid Intelligence
              on the Kaggle Book-Crossing dataset.
            </p>
          </div>
          <div className="flex flex-wrap gap-4 text-xs font-medium text-ink-700">
            <Link to="/discover" className="hover:text-indigo-700">Discover</Link>
            <Link to="/explore" className="hover:text-indigo-700">Explore Catalog</Link>
            <Link to="/recommendations" className="hover:text-indigo-700">Hybrid Engine</Link>
            <Link to="/compare" className="hover:text-indigo-700">Compare Books</Link>
            <Link to="/analytics" className="hover:text-indigo-700">ML Analytics</Link>
            <Link to="/library" className="inline-flex items-center gap-1 hover:text-indigo-700">
              <Library className="h-3.5 w-3.5" /> My Library
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
