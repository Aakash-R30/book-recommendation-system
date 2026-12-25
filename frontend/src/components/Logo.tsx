export function BrandLogo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      <div className="relative flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-700 via-indigo-600 to-coral-500 text-white shadow-sm ring-1 ring-indigo-900/10">
        <svg
          viewBox="0 0 32 32"
          fill="none"
          className="h-5 w-5"
          aria-hidden="true"
        >
          <path
            d="M5.5 8.5C5.5 7.4 6.4 6.5 7.5 6.5H13.5C14.88 6.5 16 7.62 16 9V25C15.1 24.1 13.85 23.5 12.5 23.5H7.5C6.4 23.5 5.5 22.6 5.5 21.5V8.5Z"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinejoin="round"
          />
          <path
            d="M26.5 8.5C26.5 7.4 25.6 6.5 24.5 6.5H18.5C17.12 6.5 16 7.62 16 9V25C16.9 24.1 18.15 23.5 19.5 23.5H24.5C25.6 23.5 26.5 22.6 26.5 21.5V8.5Z"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinejoin="round"
          />
          <circle cx="22.5" cy="11.5" r="1.4" fill="#FCD34D" />
        </svg>
      </div>
      {!compact && (
        <div className="leading-none">
          <span className="font-serif text-xl font-bold tracking-tight text-ink-950">
            Book<span className="text-indigo-700">Verse</span>
          </span>
          <span className="block text-[10px] font-medium uppercase tracking-[0.18em] text-ink-500">
            Hybrid Discovery
          </span>
        </div>
      )}
    </div>
  );
}
