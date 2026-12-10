import { useEffect, useState } from "react";
import { extractApiError } from "../api/client";
import { analyzeSkillGap } from "../api/skillgap";
import { useAuth } from "../context/AuthContext";

export default function SkillGapPage() {
  const { profile } = useAuth();
  const [weeks, setWeeks] = useState(4);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadGap = (w) => {
    setLoading(true);
    setError(null);
    analyzeSkillGap({
      resume_id: "res_mock_001",
      target_role_soc: profile?.target_role_soc || "15-1252.00",
      weeks: w,
    })
      .then(setData)
      .catch((err) => setError(extractApiError(err)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadGap(weeks);
  }, []);

  return (
    <div className="space-y-6">
      <div className="glass-card flex flex-wrap items-center justify-between gap-4 rounded-2xl p-6">
        <div>
          <h2 className="text-xl text-text">Module 3 · O*NET Skill Gap & Roadmap</h2>
          <p className="text-sm text-muted">
            Target Role: {profile?.target_role_title || "Software Developers"}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <select
            aria-label="Roadmap weeks"
            value={weeks}
            onChange={(e) => {
              const next = Number(e.target.value);
              setWeeks(next);
              loadGap(next);
            }}
            className="rounded-xl border border-[var(--border)] bg-bg px-3 py-2 font-mono text-sm text-text"
          >
            {[2, 4, 6, 8].map((w) => (
              <option key={w} value={w}>
                {w} Weeks
              </option>
            ))}
          </select>
        </div>
      </div>

      {loading && <p className="text-muted">Computing skill gap...</p>}
      {error && <p className="text-danger">{error.message}</p>}

      {data && !loading && (
        <div className="space-y-6">
          <div className="grid gap-6 md:grid-cols-2">
            <div className="glass-card rounded-2xl p-6">
              <h3 className="mb-3 text-base text-success">Covered Skills</h3>
              <div className="flex flex-wrap gap-2">
                {data.covered_skills.map((s) => (
                  <span key={s} className="rounded-lg border border-success/40 bg-success/10 px-3 py-1 font-mono text-xs text-success">
                    {s}
                  </span>
                ))}
              </div>
            </div>
            <div className="glass-card rounded-2xl p-6">
              <div className="mb-3 flex items-center justify-between">
                <h3 className="text-base text-warn">Missing Skills</h3>
                <span className="font-mono text-xs text-gold">
                  Gap Ratio: {Math.round(data.gap_ratio * 100)}%
                </span>
              </div>
              <ul className="space-y-2 text-sm">
                {data.missing_skills.map((s) => (
                  <li key={s.name} className="flex justify-between text-muted">
                    <span>{s.name}</span>
                    <span className="font-mono text-warn">imp {s.importance}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            {data.roadmap.map((wk) => (
              <div key={wk.week} className="glass-card rounded-2xl p-5">
                <span className="font-mono text-xs text-primary-bright">Week {wk.week}</span>
                <h4 className="mt-1 text-lg text-text">{wk.focus}</h4>
                <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-muted">
                  {wk.tasks.map((t) => (
                    <li key={t}>{t}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
