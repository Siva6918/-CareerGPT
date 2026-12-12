import { Suspense, lazy, useEffect, useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import AppShell from "./components/AppShell";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { UI_CONFIG } from "./config/ui";
import { AuthProvider } from "./context/AuthContext";
import { InterviewMediaProvider } from "./context/InterviewMediaContext";
import LandingPage from "./pages/LandingPage";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";

const PondRipple = lazy(() => import("./components/PondRipple"));
const CrsPage = lazy(() => import("./pages/CrsPage"));
const DashboardPage = lazy(() => import("./pages/DashboardPage"));
const InterviewPage = lazy(() => import("./pages/InterviewPage"));
const InterviewReportPage = lazy(() => import("./pages/InterviewReportPage"));
const JobsPage = lazy(() => import("./pages/JobsPage"));
const MentorPage = lazy(() => import("./pages/MentorPage"));
const OnboardingPage = lazy(() => import("./pages/OnboardingPage"));
const ProfilePage = lazy(() => import("./pages/ProfilePage"));
const PublicProfilePage = lazy(() => import("./pages/PublicProfilePage"));
const ResumePage = lazy(() => import("./pages/ResumePage"));
const SkillGapPage = lazy(() => import("./pages/SkillGapPage"));
const SttLabPage = lazy(() => import("./pages/SttLabPage"));
const StyleguidePage = lazy(() => import("./pages/StyleguidePage"));

function PageFallback() {
  return <div className="py-12 text-center font-mono text-xs text-muted">Loading module...</div>;
}

export default function App() {
  const [rippleEnabled, setRippleEnabled] = useState(UI_CONFIG.enableRipple);
  const [rippleReady, setRippleReady] = useState(false);
  const toggleRipple = () => setRippleEnabled((v) => !v);

  useEffect(() => {
    const t = setTimeout(() => setRippleReady(true), 250);
    return () => clearTimeout(t);
  }, []);

  return (
    <AuthProvider>
      <BrowserRouter>
        {rippleReady && rippleEnabled && (
          <Suspense fallback={null}>
            <PondRipple enabled={rippleEnabled} />
          </Suspense>
        )}
        <Suspense fallback={<PageFallback />}>
          <Routes>
            <Route
              path="/"
              element={<LandingPage rippleEnabled={rippleEnabled} onToggleRipple={toggleRipple} />}
            />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/u/:username" element={<PublicProfilePage />} />
            {import.meta.env.DEV && <Route path="/dev/styleguide" element={<StyleguidePage />} />}
            {(import.meta.env.DEV || import.meta.env.VITE_ENABLE_DEV_TOOLS === "1") && (
              <Route path="/dev/stt-lab" element={<SttLabPage />} />
            )}

            <Route element={<ProtectedRoute requireOnboarding={false} />}>
              <Route path="/onboarding" element={<OnboardingPage />} />
            </Route>

            <Route element={<ProtectedRoute requireOnboarding />}>
              <Route
                path="/app"
                element={<AppShell rippleEnabled={rippleEnabled} onToggleRipple={toggleRipple} />}
              >
                <Route index element={<Navigate to="/app/dashboard" replace />} />
                <Route path="dashboard" element={<DashboardPage />} />
                <Route path="resume" element={<ResumePage />} />
                <Route
                  path="interview"
                  element={
                    <InterviewMediaProvider>
                      <InterviewPage />
                    </InterviewMediaProvider>
                  }
                />
                <Route
                  path="interview/report/:id"
                  element={
                    <InterviewMediaProvider>
                      <InterviewReportPage />
                    </InterviewMediaProvider>
                  }
                />
                <Route path="skillgap" element={<SkillGapPage />} />
                <Route path="jobs" element={<JobsPage />} />
                <Route path="crs" element={<CrsPage />} />
                <Route path="mentor" element={<MentorPage />} />
                <Route path="profile" element={<ProfilePage />} />
              </Route>
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Suspense>
      </BrowserRouter>
    </AuthProvider>
  );
}
