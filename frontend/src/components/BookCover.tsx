import { useState } from "react";
import { BookOpen } from "lucide-react";

const COVER_PALETTES = [
  "from-indigo-950 via-indigo-900 to-slate-900 text-amber-100 border-indigo-700/40",
  "from-rose-950 via-rose-900 to-stone-900 text-rose-50 border-rose-700/40",
  "from-emerald-950 via-teal-900 to-slate-900 text-emerald-50 border-emerald-700/40",
  "from-amber-950 via-stone-800 to-neutral-950 text-amber-50 border-amber-700/40",
  "from-violet-950 via-purple-900 to-slate-900 text-violet-50 border-violet-700/40",
  "from-slate-900 via-zinc-800 to-stone-900 text-stone-100 border-stone-600/40",
];

function pickPalette(seed: string): string {
  let hash = 0;
  for (let i = 0; i < seed.length; i += 1) {
    hash = (hash * 31 + seed.charCodeAt(i)) >>> 0;
  }
  return COVER_PALETTES[hash % COVER_PALETTES.length];
}

interface BookCoverProps {
  title: string;
  author: string;
  year?: number | null;
  imageUrl?: string;
  fallbackUrl?: string;
  isbn: string;
  className?: string;
}

export function BookCover({
  title,
  author,
  year,
  imageUrl,
  fallbackUrl,
  isbn,
  className = "aspect-[2/3] w-full",
}: BookCoverProps) {
  const [stage, setStage] = useState<"primary" | "fallback" | "typographic">(
    imageUrl ? "primary" : fallbackUrl ? "fallback" : "typographic"
  );

  const src = stage === "primary" ? imageUrl : stage === "fallback" ? fallbackUrl : "";
  const palette = pickPalette(isbn || title);

  const handleAdvanceFallback = () => {
    setStage((prev) => {
      if (prev === "primary" && fallbackUrl) return "fallback";
      return "typographic";
    });
  };

  return (
    <div
      className={`relative overflow-hidden rounded-xl bg-paper-200 shadow-book ring-1 ring-ink-950/10 ${className}`}
    >
      {stage !== "typographic" && src ? (
        <img
          src={src}
          alt={`Cover of ${title}`}
          loading="lazy"
          onError={handleAdvanceFallback}
          onLoad={(e) => {
            const img = e.currentTarget;
            // Amazon returns a 1x1 transparent GIF for unavailable covers
            if (img.naturalWidth <= 2 || img.naturalHeight <= 2) {
              handleAdvanceFallback();
            }
          }}
          className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-[1.03]"
        />
      ) : (
        <div
          className={`flex h-full w-full flex-col justify-between bg-gradient-to-br p-3.5 ${palette}`}
        >
          {/* Editorial spine highlight */}
          <div className="pointer-events-none absolute inset-y-0 left-0 w-2.5 bg-gradient-to-r from-black/35 via-white/10 to-transparent" />
          <div className="flex items-center justify-between text-[10px] uppercase tracking-widest opacity-70">
            <span className="font-mono">{year ?? "EDITION"}</span>
            <BookOpen className="h-3.5 w-3.5" />
          </div>
          <div className="my-auto pl-1.5">
            <p className="line-clamp-4 font-serif text-sm font-semibold leading-snug tracking-tight">
              {title}
            </p>
          </div>
          <div className="border-t border-white/15 pl-1.5 pt-2">
            <p className="line-clamp-1 text-[11px] font-medium opacity-85">{author}</p>
          </div>
        </div>
      )}
    </div>
  );
}
