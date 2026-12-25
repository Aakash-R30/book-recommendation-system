import React, { createContext, useCallback, useContext, useState } from "react";
import type { Book } from "../types/book";

interface CompareContextValue {
  selectedBooks: Book[];
  toggleCompare: (book: Book) => void;
  removeCompare: (isbn: string) => void;
  clearCompare: () => void;
  isSelected: (isbn: string) => boolean;
}

const CompareContext = createContext<CompareContextValue | undefined>(undefined);

export function CompareProvider({ children }: { children: React.ReactNode }) {
  const [selectedBooks, setSelectedBooks] = useState<Book[]>([]);

  const toggleCompare = useCallback((book: Book) => {
    setSelectedBooks((prev) => {
      if (prev.some((b) => b.isbn === book.isbn)) {
        return prev.filter((b) => b.isbn !== book.isbn);
      }
      if (prev.length >= 4) {
        return [...prev.slice(1), book];
      }
      return [...prev, book];
    });
  }, []);

  const removeCompare = useCallback((isbn: string) => {
    setSelectedBooks((prev) => prev.filter((b) => b.isbn !== isbn));
  }, []);

  const clearCompare = useCallback(() => setSelectedBooks([]), []);

  const isSelected = useCallback(
    (isbn: string) => selectedBooks.some((b) => b.isbn === isbn),
    [selectedBooks]
  );

  return (
    <CompareContext.Provider
      value={{ selectedBooks, toggleCompare, removeCompare, clearCompare, isSelected }}
    >
      {children}
    </CompareContext.Provider>
  );
}

export function useCompare(): CompareContextValue {
  const ctx = useContext(CompareContext);
  if (!ctx) throw new Error("useCompare must be used inside CompareProvider");
  return ctx;
}
