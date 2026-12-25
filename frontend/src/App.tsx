import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { MotionConfig } from "framer-motion";
import { AuthProvider } from "./context/AuthContext";
import { CompareProvider } from "./context/CompareContext";
import { AppLayout } from "./components/AppLayout";
import { LandingPage } from "./pages/LandingPage";
import { DiscoverPage } from "./pages/DiscoverPage";
import { ExplorePage } from "./pages/ExplorePage";
import { BookDetailPage } from "./pages/BookDetailPage";
import { RecommendationsPage } from "./pages/RecommendationsPage";
import { OnboardingPage } from "./pages/OnboardingPage";
import { LibraryPage } from "./pages/LibraryPage";
import { ComparePage } from "./pages/ComparePage";
import { AnalyticsPage } from "./pages/AnalyticsPage";
import { AuthPage } from "./pages/AuthPage";

export function App() {
  return (
    <MotionConfig reducedMotion="user">
      <AuthProvider>
        <CompareProvider>
          <BrowserRouter>
            <AppLayout>
              <Routes>
                <Route path="/" element={<LandingPage />} />
                <Route path="/discover" element={<DiscoverPage />} />
                <Route path="/explore" element={<ExplorePage />} />
                <Route path="/books/:isbn" element={<BookDetailPage />} />
                <Route path="/recommendations" element={<RecommendationsPage />} />
                <Route path="/onboarding" element={<OnboardingPage />} />
                <Route path="/library" element={<LibraryPage />} />
                <Route path="/compare" element={<ComparePage />} />
                <Route path="/analytics" element={<AnalyticsPage />} />
                <Route path="/auth" element={<AuthPage />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </AppLayout>
          </BrowserRouter>
        </CompareProvider>
      </AuthProvider>
    </MotionConfig>
  );
}

export default App;
