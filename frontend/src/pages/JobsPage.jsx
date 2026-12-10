import { useEffect, useState } from "react";
import { extractApiError } from "../api/client";
import { recommendJobs } from "../api/jobs";

export default function JobsPage() {
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    recommendJobs({ resume_id: "res_mock_001", k: 10 })
      .then((data) => setJobs(data.jobs || []))
      .catch((err) => setError(extractApiError(err)))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <div className="text-muted">Finding matched jobs...</div>;
  if (error) return <div className="text-danger">{error.message}</div>;
  if (!jobs.length) return <div className="text-muted">No job recommendations yet.</div>;

  return (
    <div className="space-y-4">
      <h2 className="text-xl text-text">Module 4 · Semantic Job Recommendations</h2>
      <div className="grid gap-4 md:grid-cols-2">
        {jobs.map((job) => (
          <div key={job.job_id} className="glass-card space-y-3 rounded-2xl p-6">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 className="text-lg text-text">{job.title}</h3>
                <p className="text-sm text-muted">
                  {job.company} · {job.location}
                </p>
              </div>
              <span className="rounded-xl border border-primary-bright/40 bg-primary-bright/10 px-3 py-1 font-mono text-sm text-primary-bright">
                {job.match_pct}%
              </span>
            </div>
            <p className="text-sm text-muted">{job.snippet}</p>
            <div className="flex flex-wrap gap-2">
              {job.key_skills.map((skill) => (
                <span key={skill} className="rounded-lg border border-[var(--border)] bg-bg/70 px-2.5 py-1 font-mono text-xs text-text">
                  {skill}
                </span>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
