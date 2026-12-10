import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { extractApiError } from "../api/client";
import { fetchPublicPortfolio } from "../api/profile";
import LogoMark from "../components/LogoMark";
import PortfolioView from "../components/PortfolioView";

export default function PublicProfilePage() {
  const { username } = useParams();
  const [portfolio, setPortfolio] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchPublicPortfolio(username)
      .then(setPortfolio)
      .catch((err) => setError(extractApiError(err)))
      .finally(() => setLoading(false));
  }, [username]);

  return (
    <div className="min-h-screen bg-bg text-text">
      <header className="border-b border-[var(--border)] bg-bg/90">
        <div className="mx-auto flex h-16 max-w-[1380px] items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link to="/" className="flex items-center gap-3">
            <LogoMark size={36} />
            <span className="text-lg text-text">CareerGPT</span>
          </Link>
          <span className="font-mono text-xs text-primary-bright">/u/{username}</span>
        </div>
      </header>

      <main className="mx-auto max-w-[1380px] px-4 py-8 sm:px-6 lg:px-8">
        {loading && <p className="text-muted">Loading public portfolio...</p>}
        {error && (
          <div className="surface-card p-8 text-center">
            <h1 className="text-xl text-text">Portfolio Unavailable</h1>
            <p className="mt-2 text-sm text-muted">{error.message}</p>
            <Link to="/" className="btn-primary mt-4 inline-block px-5 py-2 text-sm">
              Go Home
            </Link>
          </div>
        )}
        {portfolio && (
          <PortfolioView
            portfolio={portfolio}
            codingStats={portfolio.coding_stats || {}}
            editable={false}
          />
        )}
      </main>
    </div>
  );
}
