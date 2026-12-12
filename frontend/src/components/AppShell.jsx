import { useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import apiClient from "../api/client";
import AssistantChat from "./AssistantChat";
import LogoMark from "./LogoMark";

const NAV_ITEMS = [
  { to: "/app/dashboard", label: "Dashboard" },
  { to: "/app/resume", label: "Resume" },
  { to: "/app/interview", label: "Interview" },
  { to: "/app/skillgap", label: "Skill Gap" },
  { to: "/app/jobs", label: "Jobs" },
  { to: "/app/crs", label: "Readiness (CRS)" },
  { to: "/app/mentor", label: "Mentor" },
  { to: "/app/profile", label: "Profile" },
];

export default function AppShell({ rippleEnabled, onToggleRipple }) {
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const currentItem = NAV_ITEMS.find((item) => location.pathname.startsWith(item.to));
  const pageTitle = currentItem ? currentItem.label : "CareerGPT";

  const handleLogout = () => {
    logout();
    navigate("/", { replace: true });
  };

  return (
    <div className="flex min-h-screen bg-bg text-text">
      {/* Mobile drawer backdrop */}
      {drawerOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/60 lg:hidden"
          onClick={() => setDrawerOpen(false)}
        />
      )}

      {/* Left sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-[var(--border)] bg-surface/95 backdrop-blur-md transition-transform duration-200 lg:static lg:translate-x-0 ${
          drawerOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-16 items-center gap-3 border-b border-[var(--border)] px-5">
          <Link to="/" className="flex items-center gap-3">
            <LogoMark size={38} />
            <span className="text-lg tracking-wider text-text">CareerGPT</span>
          </Link>
        </div>

        <nav aria-label="App Navigation" className="flex-1 space-y-1 overflow-y-auto p-4">
          {NAV_ITEMS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              onClick={() => setDrawerOpen(false)}
              className={({ isActive }) =>
                `block rounded-xl px-4 py-2.5 text-sm tracking-wide transition ${
                  isActive
                    ? "bg-[var(--surface-2)] text-primary-bright border border-[var(--border)] shadow-[0_0_14px_rgba(34,197,255,0.18)]"
                    : "text-muted hover:bg-surface-2/60 hover:text-text"
                }`
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>

        <div className="border-t border-[var(--border)] p-4">
          <button
            type="button"
            onClick={onToggleRipple}
            className="w-full rounded-xl border border-[var(--border)] px-3 py-2 text-xs text-muted hover:border-primary-bright hover:text-text"
          >
            Ripple Effect: {rippleEnabled ? "ON" : "OFF"}
          </button>
        </div>
      </aside>

      {/* Main area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-[var(--border)] bg-bg/85 px-4 backdrop-blur-md sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              aria-label="Open menu"
              onClick={() => setDrawerOpen(true)}
              className="rounded-lg border border-[var(--border)] p-2 text-muted hover:text-text lg:hidden"
            >
              <svg className="h-5 w-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M4 6h16M4 12h16M4 18h16" />
              </svg>
            </button>
            <div className="lg:hidden">
              <LogoMark size={32} />
            </div>
            <h1 className="text-lg tracking-wide text-text sm:text-xl">{pageTitle}</h1>
          </div>

          <div className="relative">
            <button
              type="button"
              onClick={() => setMenuOpen((v) => !v)}
              className="flex items-center gap-2 rounded-xl border border-[var(--border)] bg-surface px-3 py-1.5 text-sm text-text hover:border-primary-bright"
            >
              <span className="max-w-[120px] truncate">{user?.name || "Student"}</span>
              <span className="text-xs text-primary-bright">▾</span>
            </button>

            {menuOpen && (
              <div className="absolute right-0 mt-2 w-44 rounded-xl border border-[var(--border)] bg-surface p-1.5 shadow-xl">
                <Link
                  to="/app/profile"
                  onClick={() => setMenuOpen(false)}
                  className="block rounded-lg px-3 py-2 text-sm text-muted hover:bg-surface-2 hover:text-text"
                >
                  Profile
                </Link>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="block w-full rounded-lg px-3 py-2 text-left text-sm text-danger hover:bg-surface-2"
                >
                  Logout
                </button>
              </div>
            )}
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6">
          <Outlet />
        </main>
      </div>
      <AssistantChat api={apiClient} />
    </div>
  );
}
