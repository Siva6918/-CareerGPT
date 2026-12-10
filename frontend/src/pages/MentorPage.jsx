import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { extractApiError } from "../api/client";
import { fetchMentorNext } from "../api/mentor";

const ACTION_ROUTE = {
  practice_interview: "/app/interview",
  update_roadmap: "/app/skillgap",
  fix_resume: "/app/resume",
};

export default function MentorPage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchMentorNext()
      .then(setData)
      .catch((err) => setError(extractApiError(err)))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="text-muted">Asking Mentor Agent...</div>;
  if (error) return <div className="text-danger">{error.message}</div>;
  if (!data) return null;

  const targetPath = ACTION_ROUTE[data.action?.type] || "/app/dashboard";

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="glass-card space-y-4 rounded-2xl p-6">
        <span className="font-mono text-xs uppercase tracking-widest text-gold">
          Mentor Agent · Next Best Action
        </span>
        <div className="rounded-2xl border border-primary-bright/40 bg-surface-2/70 p-5 font-hand text-2xl text-text">
          “{data.message}”
        </div>
        <div className="rounded-xl border border-[var(--border)] bg-bg/70 p-4 text-sm text-muted">
          <p>
            Weakest dimension:{" "}
            <span className="font-mono text-primary-bright">{data.weakest_dimension}</span>
          </p>
          <p className="mt-1">{data.reason}</p>
        </div>
        <Link to={targetPath} className="btn-primary inline-block rounded-xl px-6 py-2.5 text-sm">
          Take Recommended Action
        </Link>
      </div>
    </div>
  );
}
