export function BookCardSkeleton() {
  return (
    <div className="animate-pulse rounded-2xl border border-paper-200 bg-white p-3.5">
      <div className="mb-3 aspect-[2/3] w-full rounded-xl bg-paper-200" />
      <div className="h-4 w-5/6 rounded bg-paper-200" />
      <div className="mt-2 h-3 w-2/3 rounded bg-paper-100" />
      <div className="mt-4 flex justify-between border-t border-paper-100 pt-2.5">
        <div className="h-3 w-16 rounded bg-paper-200" />
        <div className="h-3 w-10 rounded bg-paper-100" />
      </div>
    </div>
  );
}

export function BookGridSkeleton({ count = 8 }: { count?: number }) {
  return (
    <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
      {Array.from({ length: count }).map((_, i) => (
        <BookCardSkeleton key={i} />
      ))}
    </div>
  );
}
