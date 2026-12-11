import { useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import AppShell from "./components/AppShell";
import PondRipple from "./components/PondRipple";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { UI_CONFIG } from "./config/ui";
import { AuthProvider } from "./context/AuthContext";
import { InterviewMediaProvider } from "./context/InterviewMediaContext";
import CrsPage from "./pages/CrsPage";
import DashboardPage from "./pages/DashboardPage";
import InterviewPage from "./pages/InterviewPage";
import InterviewReportPage from "./pages/InterviewReportPage";
import JobsPage from "./pages/JobsPage";
import LandingPage from "./pages/LandingPage";
import LoginPage from "./pages/LoginPage";
import MentorPage from "./pages/MentorPage";
import OnboardingPage from "./pages/OnboardingPage";
import ProfilePage from "./pages/ProfilePage";
import PublicProfilePage from "./pages/PublicProfilePage";
import RegisterPage from "./pages/RegisterPage";
import ResumePage from "./pages/ResumePage";
import SkillGapPage from "./pages/SkillGapPage";
import StyleguidePage from "./pages/StyleguidePage";

export default function App() {
  const [rippleEnabled, setRippleEnabled] = useState(UI_CONFIG.enableRipple);
  const toggleRipple = () => setRippleEnabled((v) => !v);

  return (
    <AuthProvider>
      <BrowserRouter>
        <PondRipple enabled={rippleEnabled} />
        <Routes>
          <Route
            path="/"
            element={<LandingPage rippleEnabled={rippleEnabled} onToggleRipple={toggleRipple} />}
          />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/u/:username" element={<PublicProfilePage />} />
          {import.meta.env.DEV && <Route path="/dev/styleguide" element={<StyleguidePage />} />}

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
      </BrowserRouter>
    </AuthProvider>
  );
}
